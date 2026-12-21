"""Per-user Windows installation. No elevation, inbound firewall rule or scheduled process."""
import os
import json
import shutil
import tempfile
from pathlib import Path
from urllib.request import urlopen
import sys
import collection

HERE = Path(__file__).resolve().parent
TARGET = Path(os.environ["LOCALAPPDATA"]) / "SecurityStudyDesk"
MARK = ".study-desk-v1"


def install():
    if TARGET.exists() and not (TARGET / MARK).is_file():
        raise RuntimeError("Existing directory is not a study installation.")
    index = json.loads((HERE / "index.json").read_bytes())
    with tempfile.TemporaryDirectory(dir=TARGET.parent) as temp:
        folder = Path(temp)
        dest = folder / "11-Collection"
        dest.mkdir()
        for name,limit in [("catalog.json", 100000), ("materials.zip", 30000000)]:
            if "--local" in sys.argv:
                content = (HERE / name).read_bytes()
            else:
                with urlopen(collection.RAW+"11-Collection/"+name, timeout=60) as r:
                    content = r.read(limit+1)
            if not 0 < len(content) <= limit:
                raise ValueError(name)
            (dest/name).write_bytes(content)
        files = collection.validate(json.loads((dest/"catalog.json").read_bytes()),
                                    (dest/"materials.zip").read_bytes())
        if collection.digest(files["master"]) != index["master"] or len(index["pages"]) != 433:
            raise RuntimeError("Please download the new installer for the current master.")
        for name in ["collection.py","reader.html","index.json","Start.cmd","README.md"]:
            shutil.copyfile(HERE / name,folder / name)
        (folder/MARK).touch()
        target = TARGET / "current"
        TARGET.mkdir(exist_ok=True)
        (TARGET / MARK).touch()
        backup = TARGET / "previous"
        if backup.exists():
            if not (backup / MARK).is_file():
                raise RuntimeError("Unrecognized backup directory")
            shutil.rmtree(backup)
        if target.exists():
            if not (target / MARK).is_file():
                raise RuntimeError("Unrecognized current directory")
            target.rename(backup)
        try:
            folder.rename(target)
        except Exception:
            if backup.exists() and not target.exists():
                backup.rename(target)
            raise
    print("Installed:", target)
    print("Run Start.cmd and open http://127.0.0.1:8765/")


if __name__ == "__main__":
    install()
