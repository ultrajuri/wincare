"""Complete the CycloneDX SBOM with what pip metadata cannot see.

cyclonedx-py lists the Python packages of the build environment. The portable
app additionally bundles the CPython runtime; adding it with a CPE lets the
vulnerability scan match interpreter advisories as well.

Usage: python packaging/finalize_sbom.py SBOM_PATH BUILD_VERSION
"""

import json
import platform
import sys
from pathlib import Path


def main() -> None:
    path, build_version = Path(sys.argv[1]), sys.argv[2]
    bom = json.loads(path.read_text(encoding="utf-8"))
    # pip only installs the build environment and is never bundled into the app.
    components = bom.get("components", [])
    dropped = {item.get("bom-ref") for item in components if item.get("name") == "pip"}
    bom["components"] = [item for item in components if item.get("bom-ref") not in dropped]
    bom["dependencies"] = [
        dep for dep in bom.get("dependencies", []) if dep.get("ref") not in dropped
    ]
    python_version = platform.python_version()
    bom.setdefault("components", []).append({
        "type": "application",
        "bom-ref": f"cpython@{python_version}",
        "name": "python",
        "version": python_version,
        "description": "CPython runtime bundled into WinCare.exe by PyInstaller",
        "cpe": f"cpe:2.3:a:python:python:{python_version}:*:*:*:*:*:*:*",
        "purl": f"pkg:generic/python@{python_version}",
    })
    component = bom.setdefault("metadata", {}).setdefault("component", {})
    component.update({"type": "application", "name": "wincare", "version": build_version})
    path.write_text(json.dumps(bom, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"SBOM: {len(bom['components'])} components, runtime python {python_version}")


if __name__ == "__main__":
    main()
