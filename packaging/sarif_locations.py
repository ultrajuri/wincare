"""Give SBOM-based SARIF results a file location so GitHub Code Scanning accepts them.

Grype findings from an SBOM have no source location. Each result is attributed
to the file that pins the affected component: the bundled CPython runtime to
the CI workflow (BUILD_PYTHON), Python packages to the build lock file.

Usage: python packaging/sarif_locations.py RESULTS.sarif
"""

import json
import sys
from pathlib import Path

RUNTIME_FILE = ".github/workflows/ci.yml"
PACKAGES_FILE = "packaging/build-requirements.txt"


def location(uri: str) -> dict:
    return {"physicalLocation": {
        "artifactLocation": {"uri": uri},
        "region": {"startLine": 1},
    }}


def main() -> None:
    path = Path(sys.argv[1])
    sarif = json.loads(path.read_text(encoding="utf-8"))
    for run in sarif.get("runs", []):
        for result in run.get("results", []):
            if any(
                item.get("physicalLocation", {}).get("artifactLocation", {}).get("uri")
                for item in result.get("locations", [])
            ):
                continue
            # Grype message: "... vulnerability in <type> package: <name>, version ..."
            runtime = "package: python," in json.dumps(result).casefold()
            result["locations"] = [location(RUNTIME_FILE if runtime else PACKAGES_FILE)]
    path.write_text(json.dumps(sarif), encoding="utf-8")


if __name__ == "__main__":
    main()
