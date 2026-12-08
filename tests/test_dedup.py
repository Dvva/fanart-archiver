"""基础单元测试：命名清洗、去重、存储。用标准库 unittest，无需 pytest。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fanart_archiver.dedup import Deduper, sha256_file
from fanart_archiver.downloader import safe_name
from fanart_archiver.models import Work
from fanart_archiver.storage import Storage


class SafeNameTest(unittest.TestCase):
    def test_illegal_chars_replaced(self):
        self.assertEqual(safe_name('a/b:c*?"<>|d'), "a_b_c______d")

    def test_truncate(self):
        self.assertLessEqual(len(safe_name("x" * 200)), 80)

    def test_empty_fallback(self):
        self.assertEqual(safe_name("   "), "untitled")


class DedupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.storage = Storage(Path(self.tmp.name) / "t.db")
        self.deduper = Deduper(self.storage)

    def tearDown(self):
        self.storage.close()
        self.tmp.cleanup()

    def test_work_duplicate(self):
        self.assertFalse(self.deduper.is_duplicate_work("pixiv", "1"))
        self.storage.upsert_work(Work(site="pixiv", work_id="1", title="t"))
        self.assertTrue(self.deduper.is_duplicate_work("pixiv", "1"))

    def test_content_hash(self):
        p = Path(self.tmp.name) / "a.bin"
        p.write_bytes(b"hello")
        digest = sha256_file(p)
        self.assertFalse(self.deduper.is_duplicate_content(digest))
        self.storage.add_file("pixiv", "1", str(p), sha256=digest)
        self.assertTrue(Deduper(self.storage).is_duplicate_content(digest))

    def test_roundtrip_work(self):
        w = Work(site="pixiv", work_id="42", title="标题", tags=["a", "b"], likes=7, r18=True)
        self.storage.upsert_work(w)
        got = self.storage.get_work("pixiv", "42")
        assert got is not None
        self.assertEqual(got.title, "标题")
        self.assertEqual(got.tags, ["a", "b"])
        self.assertEqual(got.likes, 7)
        self.assertTrue(got.r18)


if __name__ == "__main__":
    unittest.main()
