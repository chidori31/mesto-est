from fastapi.testclient import TestClient

from tests.test_http import make_app


def test_openapi_describes_real_auth_and_safe_errors():
    schema = make_app().openapi()
    operation = schema["paths"]["/api/me/bookings"]["get"]
    assert operation["security"] == [{"MaxInitData": []}]
    assert schema["components"]["securitySchemes"]["MaxInitData"]["name"] == "X-Max-Init-Data"
    assert operation["responses"]["401"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ApiError"
    }
    assert operation["responses"]["422"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ApiError"
    }


def test_openapi_documents_success_payloads_and_creation_codes():
    schema = make_app().openapi()
    for path, methods in schema["paths"].items():
        for operation in methods.values():
            for code, response in operation["responses"].items():
                if code.startswith("2"):
                    payload = response["content"]["application/json"]["schema"]
                    assert payload.get("$ref") or payload.get("properties"), (path, code)
    assert "201" in schema["paths"]["/api/check-in/sessions/{session_id}"]["post"]["responses"]
    assert (
        "201"
        in schema["paths"]["/api/admin/organizations/{organization_id}/sessions"]["post"][
            "responses"
        ]
    )


def test_runtime_contract_matches_export_and_actual_error_shape():
    from pathlib import Path

    app = make_app()
    with TestClient(app) as client:
        contract = client.get("/openapi.json").json()
        unauthorized = client.get("/api/me/bookings")
        health = client.get("/health")
    assert unauthorized.status_code == 401
    assert set(unauthorized.json()) == {"error", "request_id"}
    assert health.json() == {"status": "ok"}
    assert contract["components"]["schemas"]["ApiError"]["required"] == ["error", "request_id"]
    export = Path(__file__).resolve().parents[2] / "openapi.json"
    if export.exists():
        import json

        assert contract == json.loads(export.read_text(encoding="utf-8"))


def test_submission_accepts_solution_name_without_team_identifier():
    import runpy
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    verifier = runpy.run_path(str(root / "scripts/verify_submission.py"))
    blockers = verifier["verify"](root)
    # PDF p10 requires the solution name OR team identifier, not both.
    assert not any("TEAM IDENTIFIER" in value for value in blockers)


def test_submission_uses_confirmed_organizer_schema():
    import runpy
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    verifier = runpy.run_path(str(root / "scripts/verify_submission.py"))
    # The organizer supplied schema 1.0; its absence must no longer be a blocker.
    assert verifier["verify"](root) == []
