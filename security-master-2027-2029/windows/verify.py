from pathlib import Path
from zipfile import ZipFile
import hashlib
import json

root = Path(__file__).resolve().parents[1]
z = root / "11-Collection/windows-server.zip"
assert hashlib.sha256(z.read_bytes()).hexdigest() == (root / "windows/SHA256.txt").read_text().strip()
with ZipFile(z) as archive:
    for file in ("install.py", "reader.html", "Start.cmd", "Install.cmd", "README.md", "collection.py"):
        folder = "automation" if file == "collection.py" else "windows"
        assert archive.read(file).replace(b"\r\n",b"\n") == (root/folder/file).read_bytes().replace(b"\r\n",b"\n")
    index = json.loads(archive.read("index.json"))
    assert len(index["pages"]) == 433
    assert hashlib.sha256((root / "01-Textbook/master-2027-2029.pdf").read_bytes()).hexdigest() == index["master"]
print("Archive and master match")
