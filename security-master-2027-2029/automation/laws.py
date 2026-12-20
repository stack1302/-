"""Collect only named, in-force editions from the Korean Law Information Center."""
from datetime import date
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

ROOT = Path(__file__).resolve().parents[1]
LAW = ROOT / "04-Laws"
HOSTS = {"www.law.go.kr", "law.go.kr"}


def url(name, record):
    return "https://www.law.go.kr/" + quote(record["kind"] + "/" + name.replace(" ", ""))


def safe(link):
    parts = urlsplit(link)
    return parts.scheme == "https" and parts.netloc in HOSTS


class Redirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not safe(newurl):
            raise ValueError("unexpected source")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.frames, self.skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self.skip += 1
        if tag in ("iframe", "frame"):
            self.frames.append(dict(attrs).get("src") or "")

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


DAY = r"(\d{4})\.(\d{1,2})\.(\d{1,2})\.?"


def extract(text, name, today):
    compact = re.sub(r"\s+", "", text)
    kind = "개인정보보호위원회고시" if name.endswith("기준") else (
        "대통령령" if name.endswith("시행령") else "법률")
    pattern = (re.escape(name.replace(" ", "")) + r"\[시행" + DAY +
               r"\]\[" + kind + r"제(\d{1,8}(?:-\d{1,6})?)호," + DAY + r",([가-힣]{2,16})\]")
    m = re.search(pattern, compact)
    if not m:
        raise ValueError("no matching official heading")
    effective = date(*map(int, m.groups()[:3]))
    published = date(*map(int, m.groups()[4:7]))
    if not published <= effective <= today:
        raise ValueError("date out of range")
    return dict(effective=effective.isoformat(), number=m[4],
                published=published.isoformat(), revision=m[8])


def fetch(link, name, today):
    queue, seen = [link], set()
    while queue and len(seen) < 3:
        target = queue.pop(0)
        if not safe(target) or target in seen:
            continue
        seen.add(target)
        req = Request(target, headers={"User-Agent": "SecurityStudy-LawIndex/1.0"})
        with build_opener(Redirect).open(req, timeout=10) as result:
            html = result.read(6_000_000)
            charset = result.headers.get_content_charset() or "utf-8"
            parser = VisibleText()
            parser.feed(html.decode(charset, errors="replace"))
            queue.extend(urljoin(result.geturl(), f) for f in parser.frames if f)
        try:
            return extract(" ".join(parser.parts), name, today)
        except ValueError:
            pass
    raise ValueError("no verified heading")


def browser_retry(missing, records, today, found):
    # Some editions are populated only after a frame or script has loaded.
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        with pw.chromium.launch(channel="chrome", chromium_sandbox=True) as browser:
            page = browser.new_page()
            page.route("**/*", lambda r: r.continue_() if safe(r.request.url) else r.abort())
            for name in missing:
                try:
                    page.goto(url(name, records[name]), wait_until="domcontentloaded", timeout=18000)
                    for _ in range(6):
                        page.wait_for_timeout(900)
                        for frame in page.frames:
                            if not safe(frame.url):
                                continue
                            try:
                                found[name] = extract(frame.locator("body").inner_text(timeout=1500),
                                                      name, today)
                                break
                            except ValueError:
                                continue
                        if name in found:
                            break
                except Exception as exc:
                    print(name, type(exc).__name__)


def collect(records, today):
    found = {}
    for name, record in records.items():
        try:
            found[name] = fetch(url(name, record), name, today)
        except Exception as exc:
            print(name, "HTML", type(exc).__name__)
        time.sleep(0.6)
    missing = [name for name in records if name not in found]
    if missing:
        try:
            browser_retry(missing, records, today, found)
        except Exception as exc:
            print("Browser fallback", type(exc).__name__)
    return found


def label(version):
    return f"제{version['number']}호 · {version['effective']} 시행"


def apply(records, found, today):
    changes, failed = [], []
    for name, record in records.items():
        old = record["version"]
        new = found.get(name)
        if not new or new["effective"] < old["effective"] or (
                new["effective"] == old["effective"] and new["published"] < old["published"]):
            failed.append(name)
            continue
        if old != new:
            changes.append(dict(seen=today.isoformat(), name=name, before=old, after=new))
            record["version"] = new
        record["verified"] = today.isoformat()
    return changes, failed


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def report(records, history, failed, today, dest=LAW):
    rows = ["# 법령 시행본 확인표", "",
            f"{today} 기준 · {len(records)-len(failed)}건 확인 · 미확인 {len(failed)}건", "",
            "국가법령정보센터의 현행본 표제를 대조한 결과입니다. 미확인 행은 마지막 확인값을 유지합니다. "
            "시행 예정 개정, 조문별 시행 특례 및 시험 적용일은 원문과 부칙을 따로 확인하세요.", "",
            "| 원문 | 공포·발령 번호 | 공포·발령일 | 시행일 | 구분 | 마지막 확인 | 교재 쪽 |",
            "|---|---|---|---|---|---|---|"]
    for name, item in records.items():
        v = item["version"]
        state = ("재확인 필요 " if name in failed else "") + item["verified"]
        rows.append(f"| [{name}]({url(name, item)}) | 제{v['number']}호 | {v['published']} | "
                    f"{v['effective']} | {v['revision']} | {state} | {item['pages']} |")
    rows.extend(["", "## 변경 이력과 검토할 쪽", ""])
    if not history:
        rows.append("최초 기준표를 작성한 이후 기록된 변경이 없습니다.")
    for event in reversed(history):
        name = event["name"]
        rows.append(f"- {event['seen']} · {name} · {label(event['before'])} → "
                    f"{label(event['after'])} · {records[name]['pages']}쪽 검토")
    rows.extend(["", "[법령 검토 방법](README.md) · [전체 변경 데이터](changes.json)"])
    save_json(dest / "current.json", records)
    save_json(dest / "changes.json", history)
    (dest / "latest.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
