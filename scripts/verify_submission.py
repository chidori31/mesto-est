"""Validate DATA-API 1.0, OpenAPI parity and public submission artifacts (offline)."""

import argparse
import hashlib
import json
import re
import runpy
from pathlib import Path

import yaml
from fastapi.routing import APIRoute
from jsonschema import Draft202012Validator, FormatChecker
from openapi_spec_validator import validate

from mesto_est.main import create_app
from mesto_est.settings import Settings


def verify_data_api(root, config, document):
    reference = root / "docs/submission/data-api-reference"
    provenance = json.loads((reference / "PROVENANCE.json").read_text(encoding="utf-8"))
    for name, digest in provenance["files"].items():
        assert hashlib.sha256((reference / name).read_bytes()).hexdigest() == digest, name
    schema = json.loads((reference / "DATA-API.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(config)
    upstream = runpy.run_path(str(reference / "validate_data_api.py"))
    errors, warnings = upstream["semantic_checks"](config)
    openapi_errors, openapi_warnings = upstream["cross_check_openapi"](
        config, root / "DATA-API.yaml", root / "openapi.json"
    )
    assert not errors + openapi_errors, errors + openapi_errors
    seen = set()
    steps = [*config["checks"], *config.get("cleanup", [])]
    schemes = document["components"]["securitySchemes"]
    for check in steps:
        assert check["id"] not in seen, check["id"]
        assert set(check.get("dependsOn", [])) <= seen, check["id"]
        seen.add(check["id"])
        path, method = check["path"], check["method"].lower()
        operation = document["paths"][path][method]
        request, expected = check["request"], check["expected"]
        assert set(re.findall(r"\{([^}]+)\}", path)) == set(request.get("path", {})), check["id"]
        headers = {**config["api"].get("defaultHeaders", {}), **request.get("headers", {})}
        assert check["role"] in {"public", "user_a", "user_b", "coordinator"}, check["id"]
        for alternative in operation.get("security", []):
            for scheme_name in alternative:
                scheme = schemes[scheme_name]
                assert scheme["type"] == "apiKey" and scheme["in"] == "header"
                credential = headers.get(scheme["name"], "")
                assert re.fullmatch(r"\$\{[A-Za-z_][A-Za-z0-9_.-]*\}", credential), check["id"]
                assert check["role"] != "public", check["id"]
        for parameter in operation.get("parameters", []):
            if parameter.get("required"):
                source = {"header": "headers", "path": "path", "query": "query"}[parameter["in"]]
                values = headers if source == "headers" else request.get(source, {})
                assert parameter["name"] in values, check["id"]
        body_schema = expected.get("bodySchema", {})
        Draft202012Validator.check_schema(body_schema)
        for status in expected["statusCodes"]:
            assert str(status) in operation["responses"], check["id"]
            response = operation["responses"][str(status)]["content"][expected["contentType"]]
            definition = response["schema"]
            if "$ref" in definition:
                definition = document["components"]["schemas"][definition["$ref"].split("/")[-1]]
            required = set(expected.get("requiredFields", [])) | set(
                body_schema.get("required", [])
            )
            assert required <= set(definition.get("required", [])), check["id"]
            properties = body_schema.get("properties", {})
            assert set(properties) <= set(definition.get("properties", {})), check["id"]
            for name, rule in properties.items():
                if "const" in rule:
                    Draft202012Validator(
                        {**definition["properties"][name], "components": document["components"]},
                        format_checker=FormatChecker(),
                    ).validate(rule["const"])
    print("PASS: organizer DATA-API 1.0 schema, semantics and OpenAPI references (offline)")
    print(f"Reference validator warnings: {len(warnings + openapi_warnings)} (see standalone run)")
    return len(config["checks"]), len(config.get("cleanup", []))


def verify(root):
    document = json.loads((root / "openapi.json").read_text(encoding="utf-8"))
    validate(document)
    app = create_app(
        Settings(database_url="postgresql://schema@localhost/schema_test", _env_file=None)
    )
    assert document == app.openapi(), "OpenAPI export drift: rerun export_openapi.py"
    # FastAPI 0.141 keeps included routers lazy; top-level routes are not APIRoutes.
    effective = []
    for route in app.routes:
        if isinstance(route, APIRoute):
            effective.append(route)
        elif hasattr(route, "effective_route_contexts"):
            effective.extend(route.effective_route_contexts())
    actual = {(r.path, m.lower()) for r in effective if r.include_in_schema for m in r.methods}
    described = {(p, m) for p, methods in document["paths"].items() for m in methods}
    assert actual == described, "Actual route map differs from OpenAPI"
    config = yaml.safe_load((root / "DATA-API.yaml").read_text(encoding="utf-8"))
    checks, cleanup = verify_data_api(root, config, document)
    for name in (
        "README.md",
        "ARCHITECTURE.md",
        "PRODUCT.md",
        "DEMO.md",
        "PITCH.md",
        "SUBMISSION_CHECKLIST.md",
        "docs/submission/test-data.json",
        "docs/submission/PRIVATE_HANDOFF_TEMPLATE.md",
        "docs/submission/DATA_API_RUNBOOK.md",
        "docs/submission/PITCH.pdf",
    ):
        assert (root / name).is_file(), f"Missing {name}"
    assert (
        len(re.findall(r"^## \d+\.", (root / "PITCH.md").read_text(encoding="utf-8"), re.M)) == 11
    )
    blockers = []
    identifiers = (config["solution"].get("name"), config["solution"].get("teamId"))
    if not any(
        isinstance(value, str) and value.strip() not in {"", "NOT PROVIDED"}
        for value in identifiers
    ):
        blockers.append("SOLUTION NAME OR TEAM IDENTIFIER NOT PROVIDED")
    print(f"PASS: OpenAPI parity; {len(actual)} operations; {checks} checks + {cleanup} cleanup")
    print("PASS: required files and 11-slide source; DATA-API YAML parsed")
    print("Live authenticated DATA-API execution: NOT VERIFIED by this offline command")
    for item in blockers:
        print(item)
    return blockers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="Fail on external submission gaps")
    args = parser.parse_args()
    blockers = verify(Path(__file__).resolve().parents[1])
    return 2 if args.strict and blockers else 0


if __name__ == "__main__":
    raise SystemExit(main())
