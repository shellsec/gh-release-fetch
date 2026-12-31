# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

from tools.add_ai_picks import PICKS, SHARDS, SOURCE_MARK, build_entries, merge_catalog


class AiPicksTests(unittest.TestCase):
    def test_entries_are_valid(self):
        grouped = build_entries()
        self.assertEqual(set(grouped), set(SHARDS))
        total = sum(len(rows) for rows in grouped.values())
        self.assertEqual(total, len(PICKS))
        seen = set()
        for shard_key, rows in grouped.items():
            for entry in rows:
                self.assertRegex(entry["id"], r"^[a-z][a-z0-9_]*$")
                self.assertNotIn(entry["id"], seen)
                seen.add(entry["id"])
                self.assertEqual(entry["分类"], SHARDS[shard_key][1])
                self.assertLessEqual(len(entry["简介"]), 72)
                self.assertTrue(entry["open_page_url"].startswith("https://github.com/"))
                self.assertTrue(entry["open_page_only"])
                self.assertEqual(entry["_目录来源"], SOURCE_MARK)

    def test_merge_preserves_existing_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for platform in ("windows", "darwin", "linux"):
                directory = root / "apps" / platform
                directory.mkdir(parents=True)
                for shard_file, category in SHARDS.values():
                    existing = [{
                        "id": "existing_demo",
                        "简介": "已有条目",
                        "分类": category,
                        "子分类": "已有",
                        "open_page_only": True,
                        "open_page_url": "https://example.com/",
                        "_目录来源": "existing",
                    }]
                    (directory / shard_file).write_text(
                        json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                    )
            grouped = build_entries()
            written = merge_catalog(root, grouped)
            self.assertEqual(len(written), 9)
            for platform in ("windows", "darwin", "linux"):
                for shard_key, rows in grouped.items():
                    shard_file, _ = SHARDS[shard_key]
                    data = json.loads((root / "apps" / platform / shard_file).read_text(encoding="utf-8"))
                    self.assertEqual(len(data), len(rows) + 1)
                    self.assertEqual(data[0]["id"], "existing_demo")
                self.assertEqual(merge_catalog(root, grouped), [])


if __name__ == "__main__":
    unittest.main()
