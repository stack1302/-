import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("security-report.py").resolve()


class ReportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.reports = self.root / "reports"
        self.reports.mkdir()
        for name in ("jar", "dependencies", "image-amd64", "image-arm64"):
            self.write(name, {"Class": "os-pkgs" if name.startswith("image") else "lang-pkgs",
                              "Packages": [{"Name": "junit-jupiter"}]})

    def write(self, name, result):
        (self.reports / (name + ".json")).write_text(json.dumps({
            "ArtifactName": name, "Results": [result]
        }))

    def run_report(self):
        return subprocess.run([sys.executable, SCRIPT], cwd=self.root, capture_output=True,
                              text=True, env=dict(os.environ, GITHUB_STEP_SUMMARY="summary"))

    def test_clean(self):
        self.assertEqual(self.run_report().returncode, 0)

    def test_unknown_unfixed_blocks_release(self):
        self.write("jar", {"Packages": [{"Name": "demo"}], "Vulnerabilities": [
            {"Severity": "UNKNOWN", "VulnerabilityID": "TEST-1", "PkgName": "demo"}
        ]})
        run = self.run_report()
        self.assertEqual(run.returncode, 1)
        self.assertIn("TEST-1", run.stdout)

    def test_incomplete(self):
        for content in ("", "{}", '{"ArtifactName":"x","Results":[{}]}'):
            with self.subTest(content=content):
                (self.reports / "image-arm64.json").write_text(content)
                self.assertIn("scan incomplete", self.run_report().stdout)
        (self.reports / "image-arm64.json").unlink()
        self.assertEqual(self.run_report().returncode, 1)

    def test_missing_test_inventory(self):
        self.write("dependencies", {"Packages": [{"Name": "bankcalc"}]})
        self.assertEqual(self.run_report().returncode, 1)
