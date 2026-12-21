"""Build the public teaching bundle and optionally serve a validated snapshot on localhost."""
import argparse
import csv
from datetime import date
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import tempfile
from urllib.parse import urlsplit, parse_qs
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
INSTALL = Path(__file__).resolve().parent
DEST = (INSTALL if (INSTALL / ".study-desk-v1").exists() else ROOT) / "11-Collection"
RAW = "https://raw.githubusercontent.com/stack1302/-/main/security-master-2027-2029/"
FILES = {
    "master": ("01-Textbook/master-2027-2029.pdf", "필기·실기 통합 개념서"),
    "weekly": ("07-Weekly/weekly.pdf", "이번 주 교재"),
    "plan": ("07-Weekly/latest.md", "요일별 학습 계획"),
    "laws": ("04-Laws/latest.md", "법령 시행본 확인표"),
    "questions": ("05-Questions/index.csv", "필기·실기 251문항 색인"),
    "theory": ("02-Theory/README.md", "필기 이론과 심화 단원"),
    "practice": ("03-Practical/README.md", "실기 75문항 색인"),
    "mock": ("06-Mock-Exam/README.md", "실기 모의고사 안내"),
    "review": ("04-Laws/README.md", "법령 검토 방법"),
    "versions": ("04-Laws/current.json", "법령별 공포·시행 정보"),
    "changes": ("04-Laws/changes.json", "법령 변경 이력"),
    "schedule": ("07-Weekly/README.md", "18주 학습표"),
    "progress": ("07-Weekly/progress.csv", "주간 진도표 양식"),
    "mistakes": ("08-Wrong-Answers/review.csv", "오답노트 양식"),
    "sources": ("09-Sources/README.md", "출제기준과 근거 자료"),
    "editions": ("10-Archive/CHANGELOG.md", "원판 변경 이력"),
}
TYPES = {".html": "text/html; charset=utf-8", ".pdf": "application/pdf", ".csv": "text/csv; charset=utf-8",
         ".md": "text/plain; charset=utf-8", ".json": "application/json; charset=utf-8",
         ".zip": "application/zip"}


def digest(data):
    return sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read_file(root, path):
    file = root / path
    check(file.resolve(strict=True) == root.resolve() / path and file.is_file(),
          f"Expected a regular study file: {path}")
    data = file.read_bytes()
    check(0 < len(data) < 50_000_000, "Invalid length: " + path)
    return data


def verify_forms(data):
    def rows(key):
        return list(csv.reader(io.StringIO(data[key].decode("utf-8-sig"))))
    progress = rows("progress")
    check(len(progress) == 19 and all(len(row) == 9 and not any(row[5:])
                                      for row in progress[1:]), "Use a blank progress form")
    check(len(rows("mistakes")) == 1, "Use a blank personal review form")
    questions = rows("questions")[1:]
    check(len(questions) == len({r[0] for r in questions}) == 251, "Check question IDs")
    check(all(len(r) == 5 and all(1 <= int(v) <= 433 for v in r[3:]) for r in questions),
          "Check question pages")


def make_bundle(data):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as z:
        for key, (path, _) in FILES.items():
            entry = ZipInfo(path, date_time=(2026, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, data[key], compress_type=ZIP_DEFLATED, compresslevel=6)
    return buffer.getvalue()


def validate(catalog, bundle):
    check(catalog["package"]["sha256"] == digest(bundle), "Wrong bundle checksum")
    check(catalog["package"]["bytes"] == len(bundle), "Wrong bundle size")
    entries = catalog["items"]
    check([r["id"] for r in entries] == list(FILES), "Unexpected IDs")
    data = {}
    with ZipFile(io.BytesIO(bundle)) as z:
        check(z.namelist() == [p for p, _ in FILES.values()], "Unexpected member list")
        for item in entries:
            key = item["id"]
            path, _ = FILES[key]
            check(item["path"] == path and z.getinfo(path).file_size == item["bytes"] < 50_000_000,
                  "Invalid entry " + key)
            data[key] = z.read(path)
            check(digest(data[key]) == item["sha256"], "Checksum error: " + key)
    verify_forms(data)
    return data


def build(root=ROOT, dest=DEST):
    import pymupdf as pdf
    data = {key: read_file(root, path) for key, (path, _) in FILES.items()}
    verify_forms(data)
    edition = json.loads(read_file(root, "07-Weekly/edition.json"))
    week = edition["week"]
    monday = date.fromisoformat(edition["week_of"])
    plan = data["plan"].decode()
    check(1 <= week <= 18 and monday.weekday() == 0 and
          plan.startswith(f"# {monday} 주간 교재 · {week}주차"), "Wrong weekly plan")
    versions = json.loads(data["versions"])
    check(len(versions) == 13 and {k: v["version"] for k, v in versions.items()} == edition["versions"],
          "Law list and weekly edition differ")
    report = data["laws"].decode().splitlines()[2]
    date.fromisoformat(report[:10])
    check(f"미확인 {len(edition['failed'])}건" in report, "Law check count differs")
    pages = {}
    for key in ("master", "weekly"):
        with pdf.open(stream=data[key], filetype="pdf") as doc:
            check(not doc.needs_pass and not doc.is_repaired, "Check PDF: " + key)
            pages[key] = len(doc)
            if key == "master":
                check(len(doc) == 433 and "정보보안기사" in doc[0].get_text(), "Check master")
            else:
                check(str(monday) in doc[0].get_text() and len(doc) >= 3 and
                      f"총 {len(doc)}쪽" in plan, "Wrong weekly PDF")
    bundle = make_bundle(data)
    catalog = {"schema": 1, "week_of": str(monday), "week": week,
               "law_check": report, "law_unconfirmed": edition["failed"],
               "package": {"url": RAW + "11-Collection/materials.zip", "bytes": len(bundle),
                           "sha256": digest(bundle)}, "items": []}
    lines = ["# 정보보안기사 교재 자료실", "",
             f"**{monday} 시작 · {week}주차**  |  통합판 {pages['master']}쪽  |  주간 교재 {pages['weekly']}쪽", "",
             f"[전체 {len(data)}개 자료 ZIP 다운로드]({catalog['package']['url']}) · "
             "[이번 주 PDF](../07-Weekly/weekly.pdf) · [요일별 계획](../07-Weekly/latest.md)", "",
             "법령 확인 결과  " + report, "",
             "아래 자료명을 누르면 GitHub에서 열립니다. ZIP에는 학습용 파일만 담았습니다.", "",
             "| 자료 | 형식 | 크기 |", "|---|---|---:|"]
    for key, (path, title) in FILES.items():
        item = dict(id=key, title=title, path=path, url=RAW+path, bytes=len(data[key]),
                    sha256=digest(data[key]))
        if key in pages:
            item["pages"] = pages[key]
        catalog["items"].append(item)
        lines.append(f"| [{title}](../{path}) | {Path(path).suffix[1:].upper()} | {len(data[key]):,} B |")
    lines.extend(["", "[목록 JSON](catalog.json) · [취합과 조회 서버 사용법](../automation/SERVER.md)",
                  "", "ZIP SHA-256", "", "`" + digest(bundle) + "`"])
    validate(catalog, bundle)
    dest.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest) as staging:
        folder = Path(staging)
        (folder / "catalog.json").write_bytes(encode(catalog))
        (folder / "materials.zip").write_bytes(bundle)
        (folder / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        for file in folder.iterdir():
            os.replace(file, dest / file.name)
    print(f"Verified {len(data)} study files, {len(bundle)} bytes, {digest(bundle)}")
    return catalog


def make_server(port=0, dest=DEST):
    raw = (dest / "catalog.json").read_bytes()
    catalog = json.loads(raw)
    bundle = (dest / "materials.zip").read_bytes()
    data = validate(catalog, bundle)
    health = encode({"status": "ok", "count": len(data), "week_of": catalog["week_of"],
                     "law_unconfirmed": catalog["law_unconfirmed"]})
    assets = {"/": (raw, "catalog.json"), "/catalog.json": (raw, "catalog.json"),
              "/health": (health, "health.json"), "/materials.zip": (bundle, "materials.zip")}
    for k, (path, _) in FILES.items():
        assets["/files/" + k] = (data[k], k + Path(path).suffix)

    index = []
    if (INSTALL / ".study-desk-v1").is_file():
        db = json.loads((INSTALL / "index.json").read_bytes())
        check(db["master"] == digest(data["master"]), "Search index mismatch")
        index = db["pages"]
        assets["/"] = ((INSTALL / "reader.html").read_bytes(), "reader.html")
        assets["/search"] = (b"[]", "search.json")

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(15)

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            try:
                request = urlsplit(self.path)
                args = parse_qs(request.query, max_num_fields=4)
            except ValueError:
                return self.send_error(400)
            if request.path not in assets:
                return self.send_error(404)
            body, filename = assets[request.path]
            if request.path == "/catalog.json" and "q" in args:
                term = args["q"][0].strip().casefold()
                body = encode([r for r in catalog["items"] if term in
                               (r["id"]+" "+r["title"]+" "+r["path"]).casefold()])
            if request.path == "/search":
                term = args.get("q", [""])[0].casefold().strip()[:80]
                kind = args.get("kind", [""])[0]
                rows = [row for row in index if (not kind or row["kind"] == kind)
                        and all(word in (row["title"] + " " + row["text"]).casefold()
                                for word in term.split())]
                rows.sort(key=lambda row: term not in row["title"].casefold())
                body = encode(rows)
            tag = '"' + digest(body) + '"'
            if self.headers.get("If-None-Match") == tag:
                self.send_response(304)
                self.send_header("ETag", tag)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", TYPES[Path(filename).suffix])
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("ETag", tag)
            if filename.endswith((".zip", ".csv")):
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("command", choices=("build", "serve"))
    cli.add_argument("--port", type=int, default=8765)
    args = cli.parse_args()
    if args.command == "build":
        build()
    else:
        with make_server(args.port) as server:
            print(f"http://127.0.0.1:{server.server_port}/catalog.json", flush=True)
            server.serve_forever()
