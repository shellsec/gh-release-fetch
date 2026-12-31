# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

from tools.add_skydive_picks import PICKS, SHARD, SOURCE_MARK, build_entries, merge_catalog


class SkydivePicksTests(unittest.TestCase):
    def test_entries_are_valid(self):
        entries = build_entries()
        self.assertEqual(len(entries), len(PICKS))
        self.assertEqual({entry["id"] for entry in entries}, {"opensky", "openskydive", "nanoskydive"})
        for entry in entries:
            self.assertRegex(entry["id"], r"^[a-z][a-z0-9_]*$")
            self.assertEqual(entry["分类"], "AI")
            self.assertEqual(entry["子分类"], "桌面自动化")
            self.assertLessEqual(len(entry["简介"]), 72)
            self.assertTrue(entry["open_page_only"])
            self.assertTrue(entry["open_page_url"].startswith("https://github.com/"))
            self.assertEqual(entry["_目录来源"], SOURCE_MARK)

    def test_merge_keeps_freefall_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for platform in ("windows", "darwin", "linux"):
                directory = root / "apps" / platform
                directory.mkdir(parents=True)
                (directory / SHARD).write_text(
                    json.dumps([{
                        "id": "freefall",
                        "简介": "已有 Freefall",
                        "分类": "AI",
                        "子分类": "桌面自动化",
                        "open_page_only": True,
                        "open_page_url": "https://github.com/walidboulanouar/freefall",
                    }], ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
            entries = build_entries()
            self.assertEqual(len(merge_catalog(root, entries)), 3)
            for platform in ("windows", "darwin", "linux"):
                rows = json.loads((root / "apps" / platform / SHARD).read_text(encoding="utf-8"))
                self.assertEqual(len(rows), 4)
                self.assertEqual(rows[0]["id"], "freefall")
                self.assertEqual({row["id"] for row in rows}, {"freefall", "opensky", "openskydive", "nanoskydive"})
            self.assertEqual(merge_catalog(root, entries), [])


if __name__ == "__main__":
    unittest.main()
