import http.client
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import windrop  # noqa: E402


class HelpersTest(unittest.TestCase):
    def test_safe_name_strips_folders_and_bad_chars(self):
        self.assertEqual(windrop.safe_name("../../evil.txt"), "evil.txt")
        self.assertEqual(windrop.safe_name("..\..\win.ini"), "win.ini")
        self.assertEqual(windrop.safe_name('a<b>:c?.jpg'), "a_b__c_.jpg")
        self.assertEqual(windrop.safe_name(""), "file")
        self.assertEqual(windrop.safe_name("..."), "file")

    def test_unique_path(self):
        d = tempfile.mkdtemp()
        try:
            self.assertEqual(windrop.unique_path(d, "IMG.JPG"), os.path.join(d, "IMG.JPG"))
            open(os.path.join(d, "IMG.JPG"), "w").close()
            self.assertEqual(windrop.unique_path(d, "IMG.JPG"), os.path.join(d, "IMG (1).JPG"))
        finally:
            shutil.rmtree(d)

    def test_qr_svg(self):
        self.assertIn(b"<svg", windrop.qr_svg("http://192.168.1.2:8080/?k=x"))

    def test_human(self):
        self.assertEqual(windrop.human(500), "500 B")
        self.assertEqual(windrop.human(5 * 1024 * 1024), "5.0 MB")


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        windrop.DEST = cls.dir
        cls.httpd = windrop.make_server(0)
        cls.httpd.url = "http://test/?k=" + windrop.TOKEN
        cls.httpd.qr = windrop.qr_svg(cls.httpd.url)
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        shutil.rmtree(cls.dir)

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data

    def put(self, name, data, key=None):
        return self.req("PUT", "/upload?name=" + name + "&t=1700000000000", data,
                        {"X-Key": windrop.TOKEN if key is None else key})[0]

    def test_pages(self):
        self.assertEqual(self.req("GET", "/")[0], 200)
        status, body = self.req("GET", "/pc")
        self.assertEqual(status, 200)
        self.assertIn(b"<svg", body)
        self.assertEqual(self.req("GET", "/nope")[0], 404)

    def test_upload_roundtrip(self):
        data = os.urandom(3 * 1024 * 1024 + 7)
        self.assertEqual(self.put("roundtrip.bin", data), 200)
        path = os.path.join(self.dir, "roundtrip.bin")
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), data)
        self.assertAlmostEqual(os.path.getmtime(path), 1700000000, delta=2)

    def test_duplicate_names_get_suffix(self):
        self.assertEqual(self.put("dup.jpg", b"a"), 200)
        self.assertEqual(self.put("dup.jpg", b"b"), 200)
        self.assertTrue(os.path.exists(os.path.join(self.dir, "dup (1).jpg")))

    def test_wrong_key_rejected(self):
        self.assertEqual(self.put("nokey.txt", b"x" * 100000, key="wrong"), 403)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "nokey.txt")))

    def test_path_traversal_blocked(self):
        self.assertEqual(self.put("..%2F..%2Fescape.txt", b"x"), 200)
        self.assertTrue(os.path.exists(os.path.join(self.dir, "escape.txt")))
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.dir), "escape.txt")))

    def test_received_list(self):
        self.put("listed.png", b"x")
        data = json.loads(self.req("GET", "/api/files")[1])
        self.assertIn("listed.png", [f["n"] for f in data["files"]])
        self.assertEqual(data["active"], 0)

    def test_vendor_files_served(self):
        status, body = self.req("GET", "/vendor/anime.min.js")
        self.assertEqual(status, 200)
        self.assertIn(b"anime", body[:200])
        status, body = self.req("GET", "/vendor/geist.woff2")
        self.assertEqual(status, 200)
        self.assertEqual(body[:4], b"wOF2")
        self.assertEqual(self.req("GET", "/vendor/../windrop.py")[0], 404)

    def test_pages_have_no_emoji(self):
        for path in ("/", "/pc"):
            body = self.req("GET", path)[1].decode("utf-8")
            self.assertFalse([c for c in body if ord(c) >= 0x1F000], path)


if __name__ == "__main__":
    unittest.main()
