"""License metadata evidence, not a legal approval or vulnerability assessment."""

import argparse
import importlib.metadata
import json
from pathlib import Path


def inventory(kind):
    if kind == "python":
        result = []
        for dist in importlib.metadata.distributions():
            metadata = dist.metadata
            license_value = metadata.get("License-Expression") or metadata.get("License")
            classifiers = metadata.get_all("Classifier") or []
            result.append(
                {
                    "name": metadata["Name"],
                    "version": dist.version,
                    "license_metadata": license_value,
                    "license_classifiers": [c for c in classifiers if c.startswith("License ::")],
                }
            )
        return sorted(result, key=lambda item: item["name"].lower())
    lock = json.loads(
        (Path(__file__).resolve().parents[1] / "frontend/package-lock.json").read_text()
    )
    return [
        {
            "path": path,
            "version": value.get("version"),
            "license_metadata": value.get("license"),
        }
        for path, value in sorted(lock["packages"].items())
        if path
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=["python", "npm"])
    print(json.dumps(inventory(parser.parse_args().kind), ensure_ascii=False, indent=2))
