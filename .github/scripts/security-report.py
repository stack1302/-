"""Summarize Trivy reports and block publication on missing evidence or findings."""
import html
import json
import os
import sys
import zipfile
from pathlib import Path


def verify_standalone_jar(path):
    """Trivy omits application-only archives. Check their exact contents independently."""
    classes = {f"com/example/bank/{name}.class" for name in
               ("Main", "Account", "Transaction", "TransactionType", "CsvIo")}
    metadata = {"META-INF/MANIFEST.MF", "META-INF/maven/com.example/bankcalc/pom.xml",
                "META-INF/maven/com.example/bankcalc/pom.properties"}
    with zipfile.ZipFile(path) as archive:
        files = [item.filename for item in archive.infolist() if not item.is_dir()]
        if len(files) != len(set(files)) or set(files) != classes | metadata or archive.testzip():
            raise ValueError("unexpected JAR contents or damaged archive")
        for name in classes:
            if archive.read(name) != (Path("target/classes") / name).read_bytes():
                raise ValueError("packaged bytecode differs from build output")


def check(path, summary):
    data = json.loads(path.read_text())
    results = data.get("Results")
    if path.stem == "jar" and data.get("ArtifactName") == "jar-scan" and data.get("ArtifactType") == "filesystem" and data.get("SchemaVersion") == 2 and results in (None, []):
        verify_standalone_jar(Path("target/bankcalc.jar"))
        print("### JAR — verified application classes only, no bundled dependencies", file=summary)
        print("::notice::JAR verified against compiled classes, no bundled dependencies")
        return True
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
            except (zipfile.BadZipFile, OSError, ValueError, KeyError, TypeError) as error:
                print(f"::error::{name} scan incomplete - {error}")
                print(f"### {name} scan incomplete", file=summary)
                passed = False
    sys.exit(0 if passed else 1)
