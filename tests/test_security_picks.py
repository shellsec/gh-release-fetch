# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

from tools.add_security_picks import (
    CATEGORY,
    PICKS,
    SHARD,
    build_entries,
    merge_catalog,
)


class SecurityPicksTests(unittest.TestCase):
    def test_entries_are_valid(self):
        entries = build_entries()
        self.assertEqual(len(entries), len(PICKS))
        ids = [entry["id"] for entry in entries]
        self.assertEqual(len(ids), len(set(ids)))
        for entry in entries:
            self.assertRegex(entry["id"], r"^[a-z][a-z0-9_]*$")
            self.assertEqual(entry["分类"], CATEGORY)
            self.assertIn(entry["子分类"], ("安全工具", "破甲插件", "破甲提示词"))
            self.assertLessEqual(len(entry["简介"]), 72)
            self.assertTrue(entry["open_page_url"].startswith("https://github.com/"))
            self.assertTrue(entry["open_page_only"])
            self.assertFalse(entry["run_installer"])

    def test_merge_preserves_existing_entries_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            existing = {
                "id": "tsec_agent_demo",
                "简介": "演示条目",
                "分类": CATEGORY,
                "子分类": "开源 Agent",
                "open_page_only": True,
                "open_page_url": "https://example.com/",
                "_目录来源": "TSecBench",
            }
            for platform in ("windows", "darwin", "linux"):
                directory = root / "apps" / platform
                directory.mkdir(parents=True)
                (directory / SHARD).write_text(
                    json.dumps([existing], ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
            entries = build_entries()
            written = merge_catalog(root, entries)
            self.assertEqual(len(written), 3)
            for platform in ("windows", "darwin", "linux"):
                rows = json.loads((root / "apps" / platform / SHARD).read_text(encoding="utf-8"))
                self.assertEqual(len(rows), len(entries) + 1)
                self.assertEqual(rows[0]["id"], "tsec_agent_demo")
                self.assertEqual(rows[0]["_目录来源"], "TSecBench")
            self.assertEqual(merge_catalog(root, entries), [])


if __name__ == "__main__":
    unittest.main()
