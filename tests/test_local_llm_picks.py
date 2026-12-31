# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

from tools.add_local_llm_picks import PICKS, SHARD, SOURCE_MARK, build_entries, merge_catalog


class LocalLlmPicksTests(unittest.TestCase):
    def test_entries_are_valid(self):
        entries = build_entries()
        self.assertEqual(len(entries), len(PICKS))
        seen = set()
        for entry in entries:
            self.assertRegex(entry["id"], r"^[a-z][a-z0-9_]*$")
            self.assertNotIn(entry["id"], seen)
            seen.add(entry["id"])
            self.assertEqual(entry["分类"], "AI")
            self.assertIn(entry["子分类"], ("本地模型", "推理与加速", "模型与资源", "AI 学习"))
            self.assertLessEqual(len(entry["简介"]), 72)
            self.assertTrue(entry["open_page_url"].startswith("https://github.com/"))
            self.assertTrue(entry["open_page_only"])
            self.assertEqual(entry["_目录来源"], SOURCE_MARK)

    def test_merge_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for platform in ("windows", "darwin", "linux"):
                directory = root / "apps" / platform
                directory.mkdir(parents=True)
                (directory / SHARD).write_text(
                    json.dumps([{
                        "id": "existing_demo",
                        "简介": "已有条目",
                        "分类": "AI",
                        "子分类": "已有",
                        "open_page_only": True,
                        "open_page_url": "https://example.com/",
                        "_目录来源": "existing",
                    }], ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
            entries = build_entries()
            self.assertEqual(len(merge_catalog(root, entries)), 3)
            for platform in ("windows", "darwin", "linux"):
                data = json.loads((root / "apps" / platform / SHARD).read_text(encoding="utf-8"))
                self.assertEqual(len(data), len(entries) + 1)
                self.assertEqual(data[0]["id"], "existing_demo")
            self.assertEqual(merge_catalog(root, entries), [])


if __name__ == "__main__":
    unittest.main()
