"""Summarize Trivy reports and block publication on missing evidence or findings."""
import html
import json
import os
import sys
from pathlib import Path


def check(path, summary):
    data = json.loads(path.read_text())
    results = data.get("Results")
    if not data.get("ArtifactName") or not isinstance(results, list) or not results:
        raise ValueError("no scan targets")
    inventory = [pkg for result in results for pkg in result.get("Packages", [])]
    if not inventory:
        raise ValueError("no package inventory")
    if path.stem == "dependencies" and not any("junit-jupiter" in p["Name"] for p in inventory):
        raise ValueError("test dependency inventory missing")
    if path.stem.startswith("image-") and not any(r.get("Class") == "os-pkgs" for r in results):
        raise ValueError("OS inventory missing")
    issues = [v for r in results for v in r.get("Vulnerabilities", [])]
    print(f"### {path.stem} — {len(inventory)} packages, {len(issues)} findings\n", file=summary)
    if issues:
        print("| ID | Severity | Package | Installed | Fixed |", file=summary)
        print("|---|---|---|---|---|", file=summary)
    for v in issues:
        values = [v.get(k) or "—" for k in (
            "VulnerabilityID", "Severity", "PkgName", "InstalledVersion", "FixedVersion")]
        row = " | ".join(html.escape(str(x)).replace("|", "&#124;").replace("\n", " ") for x in values)
        print(f"| {row} |", file=summary)
        print("::error::" + path.stem + " " + row.replace("%", "%25").replace("\r", "%0D"))
    print(file=summary)
    print(f"::notice::{path.stem} packages={len(inventory)} findings={len(issues)}")
    return not issues


if __name__ == "__main__":
    passed = True
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        for name in ("dependencies", "jar", "image-amd64", "image-arm64"):
            try:
                passed &= check(Path(f"reports/{name}.json"), summary)
            except (OSError, ValueError, KeyError, TypeError) as error:
                print(f"::error::{name} scan incomplete - {error}")
                print(f"### {name} scan incomplete", file=summary)
                passed = False
    sys.exit(0 if passed else 1)
