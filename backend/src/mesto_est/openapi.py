"""Documentation metadata for existing handlers; does not change request execution.

Manual authentication and dict responses are otherwise invisible to FastAPI's schema.
Keep this mapping checked against live HTTP responses and the checked-in export.
"""

from copy import deepcopy

from fastapi.openapi.utils import get_openapi


def obj(**properties):
    return {"type": "object", "properties": properties, "required": list(properties)}


def ref(name):
    return {"$ref": f"#/components/schemas/{name}"}


def enum(*values):
    return {"type": "string", "enum": list(values)}


def nullable(schema):
    return {"anyOf": [schema, {"type": "null"}]}


def page(name, *, paginated=True):
    result = obj(items={"type": "array", "items": ref(name)})
    if paginated:
        result["properties"]["has_more"] = {"type": "boolean"}
        result["required"].append("has_more")
    return result


def schemas():
    text, boolean = {"type": "string"}, {"type": "boolean"}
    uuid = {"type": "string", "format": "uuid"}
    date = {"type": "string", "format": "date-time"}
    count = {"type": "integer", "minimum": 0}
    session_status = enum("DRAFT", "OPEN", "FULL", "CANCELLED", "COMPLETED")
    booking = obj(
        id=uuid,
        title=text,
        status=enum("CONFIRMED", "CANCELLED", "EXPIRED"),
        starts_at=date,
        ends_at=date,
        timezone=text,
        venue=text,
        address=text,
        instructions=text,
        is_demo=boolean,
    )
    context = obj(
        id=uuid,
        title=text,
        starts_at=date,
        ends_at=date,
        timezone=text,
        venue=text,
        is_demo=boolean,
        status=session_status,
    )
    summary = obj(
        **context["properties"],
        capacity={"type": "integer", "minimum": 1},
        address=text,
        instructions=text,
        waitlist_enabled=boolean,
        confirmed=count,
        waitlisted=count,
        active_offers=count,
        offers_accepted=count,
        offers_expired=count,
        checked_in=count,
    )
    error = obj(code=text, message=text)
    error["required"] = ["code"]  # Infrastructure errors intentionally omit message.
    result = {
        "ApiError": obj(error=error, request_id=uuid),
        "Health": obj(status=enum("ok")),
        "Ready": obj(status=enum("ready")),
        "WebhookAccepted": obj(ok={"type": "boolean", "const": True}),
        "BookingView": booking,
        "MyBookings": obj(
            **page("BookingView")["properties"],
            auth_mode=enum("max", "dev"),
            start_param=nullable(text),
            bot_url=nullable(text),
        ),
        "PassView": obj(
            booking_id=uuid,
            status=enum("NOT_ISSUED", "VALID", "CLOSED", "REVOKED", "USED"),
            booking=ref("BookingView"),
            token=nullable({"type": "string", "pattern": "^[0-9a-f]{32}$"}),
            short_code=nullable({"type": "string", "pattern": "^[0-9A-HJKMNP-TV-Z]{10}$"}),
            check_in=nullable(obj(checked_at=date)),
        ),
        "PassIssued": obj(booking_id=uuid),
        "SessionContext": context,
        "SessionSummary": summary,
        "SessionState": obj(id=uuid, status=session_status),
        "CheckInResult": obj(
            status=enum("CHECKED_IN", "ALREADY_CHECKED_IN"),
            message=text,
            check_in=obj(id=uuid, checked_at=date),
            booking_id=uuid,
            session_id=uuid,
            booking_status=enum("CONFIRMED", "CANCELLED"),
            session_status=session_status,
        ),
        "OrganizationView": obj(id=uuid, name=text, is_demo=boolean),
        "VenueView": obj(id=uuid, name=text, address=text, timezone=text),
        "ParticipantView": obj(
            id=uuid,
            kind=enum("booking", "waitlist"),
            booking_status=nullable(enum("CONFIRMED", "CANCELLED")),
            waitlist_status=nullable(enum("WAITING", "OFFERED")),
            checked_at=nullable(date),
            created_at=date,
        ),
        "Organizations": page("OrganizationView", paginated=False),
        "Venues": page("VenueView", paginated=False),
        "Sessions": page("SessionSummary"),
        "Participants": page("ParticipantView"),
    }
    return result


# method/path -> success schema; paths originate in actual router decorators.
RESPONSES = {
    ("get", "/health"): "Health",
    ("get", "/ready"): "Ready",
    ("post", "/integrations/max/webhook"): "WebhookAccepted",
    ("get", "/api/me/bookings"): "MyBookings",
    ("get", "/api/me/bookings/{booking_id}"): "BookingView",
    ("get", "/api/me/bookings/{booking_id}/pass"): "PassView",
    ("post", "/api/me/bookings/{booking_id}/pass"): "PassIssued",
    ("get", "/api/check-in/sessions/{session_id}"): "SessionContext",
    ("post", "/api/check-in/sessions/{session_id}"): "CheckInResult",
    ("get", "/api/admin/organizations"): "Organizations",
    ("get", "/api/admin/organizations/{organization_id}/venues"): "Venues",
    ("get", "/api/admin/organizations/{organization_id}/sessions"): "Sessions",
    ("post", "/api/admin/organizations/{organization_id}/sessions"): "SessionState",
    ("get", "/api/admin/sessions/{session_id}"): "SessionSummary",
    ("post", "/api/admin/sessions/{session_id}/publish"): "SessionState",
    ("get", "/api/admin/sessions/{session_id}/participants"): "Participants",
}
CREATED = {
    "/api/sessions/{session_id}/bookings",
    "/api/sessions/{session_id}/waitlist",
    "/api/check-in/sessions/{session_id}",
    "/api/admin/organizations/{organization_id}/sessions",
}


def install_contract(app):
    def build():
        if app.openapi_schema is not None:
            return app.openapi_schema
        document = get_openapi(title=app.title, version=app.version, routes=app.routes)
        components = document.setdefault("components", {})
        components.setdefault("schemas", {}).update(schemas())
        admission = components["schemas"]["AdmissionInput"]
        admission["oneOf"] = [
            {
                "required": ["token"],
                "properties": {
                    "token": {"type": "string", "pattern": "^[0-9a-f]{32}$"},
                    "short_code": {"type": "null"},
                },
            },
            {
                "required": ["short_code"],
                "properties": {
                    "token": {"type": "null"},
                    "short_code": {
                        "type": "string",
                        "pattern": "^[0-9A-HJKMNP-TV-Za-hjkmnp-tv-z]{5}"
                        "-?[0-9A-HJKMNP-TV-Za-hjkmnp-tv-z]{5}$",
                    },
                },
            },
        ]
        components["securitySchemes"] = {
            "MaxInitData": {
                "type": "apiKey",
                "in": "header",
                "name": "X-Max-Init-Data",
                "description": "Raw signed window.WebApp.initData; server validates HMAC and "
                "auth_date (1 hour, 30 second future tolerance). No arbitrary user_id or JWT. "
                "Reopen mini-app to refresh. Never publish or store this credential in YAML.",
            },
            "MaxWebhookSecret": {
                "type": "apiKey",
                "in": "header",
                "name": "X-Max-Bot-Api-Secret",
                "description": "MAX subscription secret; MAX server only.",
            },
        }
        for path, methods in document["paths"].items():
            for method, operation in methods.items():
                responses = operation["responses"]
                name = RESPONSES.get((method, path))
                if name:
                    responses["200"] = {
                        "description": "Current state (or an idempotent repeat).",
                        "content": {"application/json": {"schema": ref(name)}},
                    }
                if method == "post" and path in CREATED:
                    responses["201"] = deepcopy(responses["200"])
                    responses["201"]["description"] = "Created in this request."
                errors = {500: "Safe internal error", 503: "Temporary unavailability"}
                if path.startswith("/api/"):
                    operation["security"] = [{"MaxInitData": []}]
                    errors.update(
                        {
                            401: "Missing, invalid or expired authentication",
                            422: "Invalid input (custom error envelope)",
                        }
                    )
                    if "{" in path:
                        errors[404] = "Resource not found or not owned"
                    if path.startswith(("/api/admin/", "/api/check-in/")) and path != (
                        "/api/admin/organizations"
                    ):
                        errors[403] = "Active coordinator membership required for this organization"
                    if path == "/api/admin/organizations":
                        operation["description"] = (
                            "Discover own active coordinator memberships. "
                            "An ordinary authenticated user receives 200 with items: []."
                        )
                    if method != "get":
                        errors[409] = "Domain state or idempotency conflict"
                elif path == "/integrations/max/webhook":
                    operation["security"] = [{"MaxWebhookSecret": []}]
                    operation["requestBody"] = {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["update_type"],
                                    "properties": {"update_type": {"type": "string"}},
                                    "description": "MAX Update, <=65536 bytes. Recognized: "
                                    "bot_started, bot_stopped, message_created, message_callback. "
                                    "Timestamp, user and interaction are validated. "
                                    "Unknown types are ignored. See official MAX Update docs.",
                                }
                            }
                        },
                    }
                    errors.update(
                        {
                            400: "Malformed MAX update",
                            403: "Invalid webhook secret",
                            408: "Body read timeout",
                            413: "Update too large",
                        }
                    )
                else:
                    operation["security"] = []
                if method == "post" and path == "/api/check-in/sessions/{session_id}":
                    errors[429] = "Too many check-in attempts"
                    operation["description"] = (
                        "Exactly one nonempty token or short_code. "
                        "Server checks organization permission; repeats return existing check-in."
                    )
                for status, description in errors.items():
                    responses[str(status)] = {
                        "description": description,
                        "content": {"application/json": {"schema": ref("ApiError")}},
                    }
                for response in responses.values():
                    response.setdefault("headers", {})["X-Request-ID"] = {
                        "description": "Server-generated correlation ID",
                        "schema": {
                            "type": "string",
                            "format": "uuid",
                        },
                    }
        app.openapi_schema = document
        return document

    app.openapi = build
