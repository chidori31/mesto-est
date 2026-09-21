"""Create a local source snapshot with per-file hashes, excluding Git-ignored files.

No commit, push, upload or final submission freeze is performed.
"""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "docs/submission/SOURCE_MANIFEST.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--milestone", choices=("M13", "M14"), default="M13")
    milestone = parser.parse_args().milestone
    names = (
        subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT
        )
        .decode()
        .split("\0")
    )
    names = sorted({name for name in names if name and name != MANIFEST})
    payloads = {}
    for name in names:
        source = ROOT / name
        path = source.resolve()
        if not path.is_relative_to(ROOT) or source.is_symlink() or not path.is_file():
            raise ValueError("Unexpected source path")
        if path.name == ".env" or (path.name.startswith(".env.") and path.name != ".env.example"):
            raise ValueError("Private environment file must not be packaged")
        payloads[name] = path.read_bytes()
    manifest = {
        "snapshot": f"{milestone} local verification snapshot; live verification outstanding",
        "git_commit": None,
        "note": "Unborn repository. Manifest excludes itself; archive checksum stored beside ZIP.",
        "files": [
            {"path": name, "sha256": hashlib.sha256(data).hexdigest()}
            for name, data in payloads.items()
        ],
    }
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode()
    (ROOT / MANIFEST).write_bytes(manifest_bytes)
    payloads[MANIFEST] = manifest_bytes
    archive = ROOT.parent / f"mesto-est-{milestone}-source.zip"
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as output:
        for name, data in sorted(payloads.items()):
            item = ZipInfo("mesto-est/" + name, date_time=(2026, 9, 16, 0, 0, 0))
            item.compress_type = ZIP_DEFLATED
            output.writestr(item, data)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    with ZipFile(archive) as check:
        assert check.testzip() is None
        for name, data in payloads.items():
            assert check.read("mesto-est/" + name) == data
    print(f"PASS: {len(payloads)} files; ZIP readback; SHA256 {digest}")


if __name__ == "__main__":
    main()
