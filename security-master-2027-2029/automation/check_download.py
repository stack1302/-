"""Confirm that the just-published GitHub revision serves the exact ZIP and JSON."""
import re
import sys
import time
from urllib.request import urlopen
from collection import DEST, RAW, digest


def verify(revision):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Expected Git commit ID")
    base = RAW.replace("/main/", f"/{revision}/") + "11-Collection/"
    for name in ("catalog.json", "materials.zip"):
        expected = (DEST / name).read_bytes()
        for delay in (1, 4, 10, 20):
            time.sleep(delay)
            try:
                with urlopen(base + name, timeout=20) as response:
                    data = response.read(len(expected) + 1)
                if expected == data:
                    print("Download verified", name, len(data), digest(data))
                    break
            except OSError as error:
                print("Download pending", name, str(error))
        else:
            raise RuntimeError("Could not confirm the public file " + name)


if __name__ == "__main__":
    verify(sys.argv[1])
