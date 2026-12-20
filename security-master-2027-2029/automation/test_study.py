from datetime import date, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import laws
import weekly

TODAY = date(2026, 12, 20)


class LawTest(unittest.TestCase):
    def setUp(self):
        self.records = json.loads((laws.LAW / "current.json").read_text(encoding="utf-8"))

    def test_headings(self):
        self.assertEqual(len(self.records), 13)
        for name, record in self.records.items():
            v = record["version"]
            kind = "개인정보보호위원회고시" if record["kind"] == "행정규칙" else (
                "대통령령" if name.endswith("시행령") else "법률")
            day = lambda s: date.fromisoformat(s).strftime("%Y. %m. %d.")
            text = (f"{name} [시행 {day(v['effective'])}] [{kind} 제{v['number']}호, "
                    f"{day(v['published'])}, {v['revision']}]")
            self.assertEqual(laws.extract(text, name, date.max), v)

    def test_wrong_or_future(self):
        for text in ("접속 불가", "다른 법률 [시행 2025.1.1.] [법률 제10호, 2025.1.1., 일부개정]",
                     "개인정보 보호법 [시행 2027.1.1.] [법률 제11호, 2026.1.1., 일부개정]"):
            with self.assertRaises(ValueError):
                laws.extract(text, "개인정보 보호법", TODAY)
        self.assertFalse(laws.safe("https://law.go.kr.example.org/"))
        self.assertFalse(laws.safe("http://www.law.go.kr/"))

    def test_change_and_failure(self):
        name, other = list(self.records)[:2]
        before = self.records[other].copy()
        new = dict(effective="2099-01-01", published="2098-10-01", number="99999", revision="일부개정")
        changes, failed = laws.apply(self.records, {name:new}, date(2099,1,1))
        self.assertEqual(len(changes), 1)
        self.assertEqual(self.records[other], before)
        self.assertIn(other, failed)
        self.assertEqual(laws.apply(self.records, {name:new}, date(2099,1,1))[0], [])
        self.assertIn(name, laws.apply(self.records, {name:changes[0]["before"]}, date(2099,1,2))[1])
        self.assertEqual(self.records[name]["version"], new)

    def test_failure_keeps_state_and_recovery(self):
        with TemporaryDirectory() as folder, patch.object(laws, "LAW", Path(folder)), \
                patch.object(weekly, "WEEK", Path(folder)), patch.object(weekly, "build") as build, \
                patch.object(laws, "collect", return_value={}), patch.object(Path, "touch") as flag, patch("builtins.print"):
            laws.report(self.records, [], [], TODAY, Path(folder))
            weekly.run(TODAY)
            flag.assert_called_once()
            self.assertEqual(json.loads((Path(folder) / "current.json").read_text()), self.records)
            self.assertEqual(len(build.call_args.args[3]), 13)


class BookTest(unittest.TestCase):
    def test_cycle(self):
        start = weekly.START
        self.assertEqual(weekly.schedule(start - timedelta(days=1)), (start, 1))
        self.assertEqual(weekly.schedule(start + timedelta(days=6)), (start, 1))
        self.assertEqual(weekly.schedule(start + timedelta(days=7))[1], 2)
        self.assertEqual(weekly.schedule(start + timedelta(weeks=18))[1], 1)

    def test_entire_plan(self):
        for n in range(1,19):
            _, focus, groups = weekly.sections(n)
            pages = [p for _, group in groups for p in group]
            self.assertEqual(len(set(pages)), len(pages))
            self.assertEqual(groups[-1][0], "해설과 채점")
            self.assertTrue(all(1 <= p <= 433 for p in pages))
            if n == 16:
                self.assertTrue(set(range(198,216)).issubset(pages))
            if n in (17,18):
                self.assertEqual(len(groups[-2][1]), 5)
                self.assertEqual(len(groups[-1][1]), 4)

    def test_five_day_coverage(self):
        for n in range(1, 19):
            _, _, groups = weekly.sections(n)
            plan = weekly.reading_plan(groups, n)
            self.assertEqual(len(plan), 5)
            self.assertTrue(all(a <= b for a, b, _ in plan))
            self.assertEqual([i for a, b, _ in plan for i in range(a, b+1)],
                             list(range(3, 3+sum(len(g) for _, g in groups))))

    def test_real_pdf(self):
        records = json.loads((laws.LAW / "current.json").read_text(encoding="utf-8"))
        with TemporaryDirectory() as folder:
            self.assertEqual(weekly.build(weekly.START, 1, records, [], [], Path(folder)), 20)


if __name__ == "__main__":
    unittest.main()
