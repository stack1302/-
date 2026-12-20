"""Build a dated, searchable Korean study packet from the verified master PDF."""
import argparse
import csv
from datetime import date, datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
from zoneinfo import ZoneInfo
import pymupdf as pdf

import laws

ROOT = laws.ROOT
WEEK = ROOT / "07-Weekly"
MASTER = ROOT / "01-Textbook/master-2027-2029.pdf"
MASTER_SHA = "5e72dc789fd8aac1d8fd06bbb7d4951ade2c88f8f631953162e64b9c4d87cd2b"
START = date(2026, 12, 21)
# Each group pairs supplementary units with the subject's practical item IDs.
PLAN = [
    ([1, 2, 3], "1.1.1 1.1.3 1.1.4 2.1.2"),
    ([4, 5, 6], "1.1.5 2.1.1 2.1.6 2.4.1"),
    ([7, 8, 9, 10, 11], "1.2.1 1.2.3 1.4.2 1.4.5"),
    ([12, 13], "1.2.4 2.3.2 2.3.3 2.3.5"),
    ([14, 15, 16], "1.3.1 1.3.2 1.3.5 2.2.4"),
    ([15, 17, 18], "1.3.3 1.3.4 2.2.5 2.2.7"),
    ([19, 22], "1.1.3 1.3.7"),
    ([20, 21, 22], "1.3.7 2.2.7"),
    ([23, 24], "4.1.1 4.2.3 4.3.1 4.4.1"),
    ([25, 26, 27], "3.2.5 4.1.4 4.1.5"),
    ([27, 28], "3.2.2 3.2.5 4.1.4"),
    ([29], "2.1.5 2.2.3 2.3.6 2.4.5"),
    ([30, 31, 32], "3.1.1 3.2.1 3.2.4"),
    ([23, 33], "4.1.1 4.2.1 4.3.2 4.4.2"),
    ([34, 35, 36], "5.1.1 5.1.2"),
    ([], "1.1.4 2.3.2 3.2.4 4.4.1 5.1.2"),
    ([2, 8, 9, 10, 22], "A"),
    ([23, 29, 30, 31, 32, 33, 34, 35], "B"),
]
EXTRA = {3: [356], 8: [357], 10: [359, 360, 361, 362], 11: [359, 362],
         13: [358, 363], 14: [364]}
NAVY, TEAL, GRAY = (0.05, 0.16, 0.26), (0, 0.39, 0.39), (0.28, 0.36, 0.43)
PALE, WHITE = (0.92, 0.97, 0.96), (1, 1, 1)
KOREAN = pdf.Font("korea")


def table(file):
    with file.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.reader(stream))[1:]


def schedule(day):
    weeks = max(0, (day - START).days // 7)
    return START + timedelta(weeks=weeks), weeks % len(PLAN) + 1


def sections(n):
    data = table(WEEK / "progress.csv")[n-1]
    start, end = map(int, data[2].rstrip("쪽").split("~"))
    units, focus = PLAN[n-1]
    practice, answers = set(), set()
    for key, _, code, question, answer in table(ROOT / "05-Questions/index.csv"):
        if ((key.startswith("P-") and code in focus.split()) or key.startswith(focus + "-")
                or (n == 16 and key.startswith(("F-", "E-")))):
            practice.add(int(question))
            answers.add(int(answer))
    if not practice or not answers:
        raise ValueError("Empty problem selection")
    groups = [("기본 개념", list(range(start, 198 if n == 16 else end+1))),
              ("보강 단원", [319+i for i in units] + EXTRA.get(n, [])),
              ("문제 풀이", sorted(practice)), ("해설과 채점", sorted(answers))]
    return data[1], focus, [(title, pages) for title, pages in groups if pages]


def put(page, x, y, text, size=11, color=NAVY, width=505, bold=False):
    font = pdf.Font("hebo") if bold else KOREAN
    size = min(size, width / max(0.01, font.text_length(text, fontsize=1)))
    if size < 8:
        raise ValueError("Text too wide: " + text)
    if not bold:
        page.insert_font(fontname="KR", fontbuffer=font.buffer)
    page.insert_text((x, y), text, fontsize=size, color=color,
                     fontname="hebo" if bold else "KR")


def cover(doc, src, monday, n, topic, focus, groups):
    p = doc.new_page(width=595, height=842)
    p.draw_rect((0, 0, 595, 230), color=None, fill=NAVY)
    put(p, 42, 46, "SECURITY   /   WEEKLY                                      2027 - 2029", 12, WHITE, bold=True)
    put(p, 42, 104, f"WEEK  {n:02}   /   18", 29, (0.4, 0.88, 0.8), bold=True)
    put(p, 42, 155, topic, 26, WHITE)
    put(p, 42, 196, f"정보보안기사    |    {monday}  ~  {monday+timedelta(days=6)}", 12, WHITE)
    goal = src[groups[0][1][0]-1].get_text().splitlines()[4].removeprefix("학습 목표 ")
    put(p, 42, 278, "이번 주 목표", 15, TEAL)
    put(p, 42, 309, goal, 13)
    put(p, 42, 360, "학습 순서", 15, TEAL)
    put(p, 380, 360, "주간 PDF의 쪽수", 10, GRAY)
    toc = [[1, f"{n}주차  {topic}", 1], [1, "법령 시행본 확인표", 2]]
    pos = 3
    for i, (title, pages) in enumerate(groups):
        y = 394 + i * 43
        p.draw_line((42, y+13), (550, y+13), color=(0.8, 0.86, 0.86), width=0.7)
        put(p, 44, y, f"0{i+1}", 12, TEAL, bold=True)
        put(p, 90, y, title, 12)
        put(p, 380, y, f"{pos} ~ {pos+len(pages)-1}쪽", 12)
        toc.append([1, title, pos])
        pos += len(pages)
    p.draw_rect((42, 565, 552, 700), color=None, fill=PALE)
    put(p, 57, 594, "실기 집중 연습", 14, TEAL)
    hint = f"모의고사 {focus}형 20문항  |  180분" if n >= 17 else "우선 풀 항목    " + focus.replace(" ", "   /   ")
    put(p, 57, 626, hint, 12, width=475)
    put(p, 57, 655, "먼저 해설을 가리고 판단 근거와 조치를 적으세요.", 11)
    put(p, 57, 677, "금요일에는 빠뜨린 조건을 표시하고 같은 문항에 다시 답해 보세요.", 11)
    put(p, 42, 751, "2쪽에서 법령 확인 상태를 먼저 살펴보세요. 책갈피로 각 장에 이동할 수 있습니다.", 10, GRAY)
    put(p, 42, 777, "본문 인쇄 쪽수는 통합판 기준입니다. 실기 집중 문항과 같은 쪽의 다른 문제도 실렸습니다.", 10, GRAY)
    return toc


def law_page(doc, records, failed, history, monday):
    p = doc.new_page(width=595, height=842)
    put(p, 38, 48, "OFFICIAL SOURCES     /     02", 12, TEAL, bold=True)
    put(p, 38, 92, "법령 시행본 확인표", 22)
    dates = [entry["verified"] for entry in records.values()]
    put(p, 38, 122, f"자료 기준일 {max(dates)}   |   재확인 필요 {len(failed)}건   |   법령명을 누르면 공식 원문이 열립니다.", 10, GRAY)
    for i, (name, entry) in enumerate(records.items()):
        y = 158 + i*43
        if i % 2 == 0:
            p.draw_rect((34, y-15, 561, y+27), fill=PALE, color=None)
        v = entry["version"]
        recent = any(e["name"] == name and
                     e["seen"] >= (monday-timedelta(days=7)).isoformat() for e in history)
        status = "미확인" if name in failed else ("변경" if recent else "확인")
        put(p, 43, y, name, 11, NAVY, 409)
        put(p, 460, y, status, 10, TEAL if status == "확인" else (0.65, 0.2, 0.08))
        put(p, 43, y+17, f"제{v['number']}호   |   시행 {v['effective']}   |   최종 확인 {entry['verified']}   |   교재 {entry['pages']}쪽", 9.6, GRAY)
        p.insert_link(dict(kind=pdf.LINK_URI, uri=laws.url(name, entry),
                           **{"from": pdf.Rect(40, y-14, 454, y+3)}))
    put(p, 38, 739, "학습 시 유의점", 12, TEAL)
    put(p, 38, 764, "변경은 지난 월요일부터 감지한 이력입니다. 미확인 항목은 이전 확인값을 표시합니다.", 10)
    put(p, 38, 787, "본문은 원판입니다. 적용일과 조문별 예외는 국가법령정보센터의 원문과 부칙을 대조하세요.", 10)


def reading_plan(groups, n):
    """Return five assignments using packet page numbers, not master page numbers."""
    start = 3
    spans = {}
    for title, group in groups:
        spans[title] = (start, start+len(group)-1)
        start += len(group)
    first, last = spans["기본 개념"]
    q, end = spans["문제 풀이"]
    answer = spans["해설과 채점"]
    if n == 16:
        # 100 recall items, 36 applied items, then the practical selection.
        return [(first, q+6, "개념 식별 1~56번을 풀고 헷갈린 용어 표시"),
                (q+7, q+12, "개념 식별 57~100번을 풀고 소요 시간 기록"),
                (q+13, q+18, "응용 36문항에서 정답을 고른 근거 작성"),
                (q+19, end, "실기 집중 항목을 해설 없이 서술"),
                (*answer, "세 유형을 채점하고 틀린 문제의 근거 확인")]
    mid = (first+last)//2
    return [(first, mid, "이번 주 목표를 읽고 핵심 개념 세 가지 정리"),
            (mid+1, last, "비슷한 개념 두 가지의 차이를 한 문장으로 설명"),
            (*spans["보강 단원"], "심화 단원에서 배운 내용을 사례에 적용"),
            (q, end, "180분 동안 실기 모의고사 풀기" if n >= 17 else "실기 집중 항목을 해설 없이 서술"),
            (*answer, "해설과 대조한 뒤 빠뜨린 조건을 보완하고 다시 풀기")]


def build(monday, n, records, failed, history, dest=WEEK):
    topic, focus, groups = sections(n)
    if sha256(MASTER.read_bytes()).hexdigest() != MASTER_SHA:
        raise ValueError("Master changed. Review the page map and update MASTER_SHA.")
    with pdf.open(MASTER) as src, pdf.open() as doc:
        toc = cover(doc, src, monday, n, topic, focus, groups)
        law_page(doc, records, failed, history, monday)
        pages = [p for _, group in groups for p in group]
        for i, p in enumerate(pages):
            doc.insert_pdf(src, from_page=p-1, to_page=p-1, final=int(i == len(pages)-1))
        doc.set_toc(toc)
        doc.set_metadata({"title": f"정보보안기사 {n}주차 · {topic} · {monday}"})
        doc.subset_fonts()
        content = doc.tobytes(garbage=4, deflate=True, no_new_id=True)
        with pdf.open(stream=content, filetype="pdf") as check:
            if (len(check) != len(pages)+2 or len(check[1].get_links()) != len(records)
                    or topic not in check[0].get_text() or not check.get_toc()):
                raise ValueError("PDF integrity error")
            for i, page in enumerate(pages, 2):
                if check[i].get_text().strip() != src[page-1].get_text().strip():
                    raise ValueError(f"Page mismatch at {page}")
    (dest / "weekly.pdf").write_bytes(content)
    info = [f"# {monday} 주간 교재 · {n}주차", "", f"## {topic}", "",
            f"[주간 PDF 열기](weekly.pdf) · 총 {len(pages)+2}쪽 · [법령 확인표](../04-Laws/latest.md)", "",
            "주간 교재의 1쪽은 차례, 2쪽은 발행 시점의 시행본 확인표입니다. PDF 본문에 인쇄된 쪽수는 통합판 기준입니다.", "",
            "| 내용 | 주간 교재 시작 쪽 | 통합판 쪽 |", "|---|---|---|"]
    for (_, title, pos), (_, group) in zip(toc[2:], groups):
        info.append(f"| {title} | {pos} | {', '.join(map(str, group))} |")
    info.extend(["", "## 월요일부터 금요일까지", "",
                 "아래 쪽수는 주간 PDF 기준입니다. 시작 전에 2쪽의 법령 확인표를 살펴보세요.", "",
                 "| 날짜 | 읽을 쪽 | 할 일 |", "|---|---|---|"])
    for i, (a, b, goal) in enumerate(reading_plan(groups, n)):
        day = monday + timedelta(days=i)
        span = f"{a}~{b}" if b != a else str(a)
        info.append(f"| {day:%m.%d} ({'월화수목금'[i]}) | {span}쪽 | {goal} |")
    info.extend(["", f"실기 집중 항목 · {focus}", "", "[18주 전체 학습표](README.md)"])
    (dest / "latest.md").write_text("\n".join(info) + "\n", encoding="utf-8")
    return len(pages)+2


def run(today, offline=False, force=False):
    records = json.loads((laws.LAW / "current.json").read_text(encoding="utf-8"))
    history = json.loads((laws.LAW / "changes.json").read_text(encoding="utf-8"))
    if offline:
        changes, failed = [], [k for k, v in records.items() if v["verified"] != today.isoformat()]
    else:
        changes, failed = laws.apply(records, laws.collect(records, today), today)
    history.extend(changes)
    laws.report(records, history, failed, today, laws.LAW)
    monday, n = schedule(today)
    state_path = WEEK / "edition.json"
    state = {"week_of": monday.isoformat(), "week": n, "failed": failed,
             "versions": {k: v["version"] for k, v in records.items()}}
    if (force or not state_path.exists() or not (WEEK / "weekly.pdf").exists()
            or not (WEEK / "latest.md").exists() or json.loads(state_path.read_text(encoding="utf-8")) != state):
        count = build(monday, n, records, failed, history)
        laws.save_json(state_path, state)
        print(f"{monday} · {n}주차 교재 생성 · {count}쪽")
    print(f"법령 {len(records)}건 중 변경 {len(changes)}건 · 미확인 {len(failed)}건")
    for name in failed:
        print("::warning::공식 원문 재확인 필요 · " + name)
    if failed and not offline:
        Path("law-incomplete.flag").touch()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--offline", action="store_true")
    cli.add_argument("--force", action="store_true")
    args = cli.parse_args()
    run(datetime.now(ZoneInfo("Asia/Seoul")).date(), args.offline, args.force)
