import hashlib
import json
import sys
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

repo = Path(sys.argv[1]).resolve()
archive = repo.parent / "mesto-est-M14-source.zip"
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
assert archive.with_suffix(".zip.sha256").read_text().split()[0] == digest
with ZipFile(archive) as source:
    assert source.testzip() is None
    names = source.namelist()
    assert len(names) == len(set(names))
    for name in names:
        parts = PurePosixPath(name).parts
        assert parts[0] == "mesto-est" and ".." not in parts
        assert not PurePosixPath(name).is_absolute()
        assert not any(
            part in {".git", ".venv", "node_modules", "dist", "work", "reports", "__pycache__"}
            for part in parts
        )
        assert not any(
            part == ".env" or (part.startswith(".env.") and part != ".env.example")
            for part in parts
        )
    manifest = json.loads(source.read("mesto-est/docs/submission/SOURCE_MANIFEST.json"))
    expected = {"mesto-est/" + row["path"] for row in manifest["files"]}
    expected.add("mesto-est/docs/submission/SOURCE_MANIFEST.json")
    assert set(names) == expected
    for row in manifest["files"]:
        data = source.read("mesto-est/" + row["path"])
        assert hashlib.sha256(data).hexdigest() == row["sha256"]
        assert (repo / row["path"]).read_bytes() == data
    assert (repo / "docs/submission/SOURCE_MANIFEST.json").read_bytes() == source.read(
        "mesto-est/docs/submission/SOURCE_MANIFEST.json"
    )
    if len(sys.argv) == 3:
        destination = Path(sys.argv[2]).resolve()
        assert not destination.exists(), "Use a fresh extraction directory"
        destination.mkdir(parents=True)
        source.extractall(destination)
print(
    json.dumps(
        {
            "status": "PASS",
            "files": len(names),
            "sha256": digest,
            "archive_bytes": archive.stat().st_size,
            "manifest_and_current_source_equal": True,
            "private_env_or_generated_dependency_dirs": False,
        }
    )
)
