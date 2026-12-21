from pathlib import Path
import json, hashlib, re
import pymupdf
from zipfile import ZipFile, ZIP_DEFLATED

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
pdf = ROOT / "01-Textbook/master-2027-2029.pdf"
with pymupdf.open(pdf) as doc:
    assert len(doc) == 433
    titles = {n: re.sub(r"^\d+\.?(?=\s)\s+","",title) for _,title,n in doc.get_toc()}
    pages = []
    for n,p in enumerate(doc,1):
        text = p.get_text().strip()
        kind = ("법규" if 122<=n<=148 or 359<=n<=362 or 427<=n<=429 else
                "문제·해설" if 196<=n<=260 or 376<=n<=426 else
                "실기" if 149<=n<=183 or 286<=n<=318 or 363<=n<=364 else
                "필기" if 5<=n<=195 or 320<=n<=355 else "부록")
        pages.append(dict(n=n,title=titles.get(n, text.splitlines()[1] if len(text.splitlines())>1 else f"교재 {n}쪽"),
                          text=text,kind=kind))
assert all(row["text"] for row in pages)
payload = dict(master=hashlib.sha256(pdf.read_bytes()).hexdigest(), pages=pages)
out = ROOT / "11-Collection/windows-server.zip"
with ZipFile(out, "w", compression=ZIP_DEFLATED) as z:
    z.writestr("index.json",json.dumps(payload,ensure_ascii=False).encode("utf-8"))
    z.write(ROOT / "automation/collection.py", "collection.py")
    for file in ["reader.html","install.py","Install.cmd","Start.cmd","README.md"]:
        z.write(BASE / file,file)
print("Windows setup package",out.stat().st_size,hashlib.sha256(out.read_bytes()).hexdigest())
