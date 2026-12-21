import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

import collection as c


class CollectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        cls.catalog = c.build(dest=cls.out)
        cls.server = c.make_server(dest=cls.out)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.tmp.cleanup()

    def get(self, path, **opts):
        return urlopen(Request(self.base + path, **opts), timeout=8)

    def test_all_16_files(self):
        with self.get("/health") as response:
            self.assertEqual(json.load(response)["count"], 16)
        with self.get("/catalog.json") as response:
            self.assertEqual(json.load(response), self.catalog)
        for item in self.catalog["items"]:
            with self.get("/files/" + item["id"]) as response:
                self.assertEqual(response.read(), (c.ROOT / item["path"]).read_bytes())

    def test_download_and_cache(self):
        with self.get("/materials.zip") as response:
            tag = response.headers["ETag"]
            data = response.read()
            self.assertEqual(c.digest(data), self.catalog["package"]["sha256"])
            self.assertEqual(len(c.validate(self.catalog, data)), 16)
        with self.get("/files/weekly", method="HEAD") as response:
            self.assertEqual(response.read(), b"")
            self.assertEqual(response.headers["Content-Type"], "application/pdf")
        with self.assertRaises(HTTPError) as ex:
            self.get("/materials.zip", headers={"If-None-Match": tag})
        self.assertEqual(ex.exception.code, 304)

    def test_search(self):
        with self.get("/catalog.json?q=" + quote("법령")) as resp:
            self.assertIn("laws", {row["id"] for row in json.load(resp)})

    def test_reject_changes_and_unknown_files(self):
        for path, verb, status in [("/files/unknown", "GET", 404),
                                   ("/files/weekly", "POST", 501)]:
            with self.assertRaises(HTTPError) as ex:
                self.get(path, method=verb)
            self.assertEqual(ex.exception.code, status)

    def test_integrity_and_personal_forms(self):
        archive = (self.out / "materials.zip").read_bytes()
        with self.assertRaises(ValueError):
            c.validate(self.catalog, archive[:-20])
        data = c.validate(self.catalog, archive)
        with self.assertRaises(ValueError):
            c.verify_forms(dict(data, mistakes=data["mistakes"] + b"private-note\n"))
        with self.assertRaises(ValueError):
            c.verify_forms(dict(data, progress=data["progress"].replace(b",,,,", b",notes,,,", 1)))
