"""Run with the installed backend Python; no DB or secrets needed."""

import json
from pathlib import Path

from mesto_est.main import create_app
from mesto_est.settings import Settings

root = Path(__file__).resolve().parents[1]
app = create_app(Settings(database_url="postgresql://schema@localhost/schema_test", _env_file=None))
(root / "openapi.json").write_text(
    json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
print("Exported openapi.json from actual app routes; no connection performed.")
