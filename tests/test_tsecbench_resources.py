# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

from tools.import_tsecbench_resources import (
    CATEGORY,
    SHARD,
    build_entries,
    merge_catalog,
    parse_resources,
)

SAMPLE = """# 示例资源

## 📋 开源Agent列表
| # | 项目 | Stars | 语言 | 类型 | 简介 |
|---|------|-------|------|------|------|
| 1 | [acme/demo-agent](https://github.com/acme/demo-agent) | 1.2k | Python | 渗透 Agent | 演示用安全测试 Agent |

## 📑 相关学术论文
### A. 渗透测试 & 红队 Agent
| # | 时间 | 论文 | 作者 / 机构 | 发表渠道 | 关联项目 / 主题 |
|---|------|------|-------------|----------|-----------------|
| A1 | 2026-09 | [Demo Paper](https://arxiv.org/abs/2609.00001) <small>*新补充*</small> | Ada | arXiv | 演示主题说明；附加说明 |

## 🧪 Agent 能力评测 Benchmark
| # | Benchmark | 仓库 / 平台 | Stars | 时间 | 任务规模 | 评测重点 | 关联论文 |
|---|-----------|-------------|-------|------|----------|----------|----------|
| 1 | DemoBench | [acme/demobench](https://github.com/acme/demobench) | 100 | 2026-01 | 演示任务 | 演示评测 | — |

## 💼 商业化解决方案
### 🇨🇳 国内厂商
| # | 公司 | 产品 | 官网 | 产品定位与特色 |
|---|------|------|------|----------------|
| 1 | 演示安全 | 演示产品 | [官方产品页](https://example.com/product) | 企业自主安全测试；未公开价格 |
"""


class TSecBenchImportTests(unittest.TestCase):
    def test_parse_resources(self):
        rows = parse_resources(SAMPLE)
        self.assertEqual([row["section"] for row in rows], ["agent", "paper", "bench", "vendor"])
        self.assertEqual(rows[0]["subcategory"], "开源 Agent")
        self.assertEqual(rows[0]["repo_path"], "acme/demo-agent")
        self.assertEqual(rows[1]["id"], "tsec_paper_a1")
        self.assertIn("演示主题说明", rows[1]["intro"])
        self.assertNotIn("新补充", rows[1]["intro"])
        self.assertEqual(rows[2]["subcategory"], "评测基准")
        self.assertEqual(rows[3]["id"], "tsec_vendor_cn_01")
        self.assertEqual(rows[3]["url"], "https://example.com/product")
        for row in rows:
            self.assertLessEqual(len(row["intro"]), 72)
            self.assertRegex(row["id"], r"^[a-z][a-z0-9_]*$")

    def test_merge_is_idempotent_and_preserves_existing_categories(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for platform in ("windows", "darwin", "linux"):
                (root / "apps" / platform).mkdir(parents=True)
            root_file = root / "apps" / "root.json"
            root_file.write_text(
                '{\r\n  "independent_categories": ["Agent Skills", "游戏资讯"],\r\n  "ssl_verify": false\r\n}\r\n',
                encoding="utf-8",
                newline="",
            )
            entries = build_entries(parse_resources(SAMPLE))
            written = merge_catalog(root, entries)
            self.assertEqual(len(written), 4)
            config = json.loads(root_file.read_bytes().decode("utf-8-sig"))
            self.assertEqual(config["independent_categories"], ["Agent Skills", "游戏资讯", CATEGORY])
            self.assertIn(b"\r\n", root_file.read_bytes())
            for platform in ("windows", "darwin", "linux"):
                shard = root / "apps" / platform / SHARD
                rows = json.loads(shard.read_text(encoding="utf-8"))
                self.assertEqual(len(rows), len(entries))
                self.assertTrue(all(row["分类"] == CATEGORY for row in rows))
                self.assertTrue(all(row["_目录来源"] == "TSecBench" for row in rows))
                self.assertTrue(all(row["open_page_only"] is True for row in rows))
            written_again = merge_catalog(root, entries)
            self.assertEqual(written_again, [])
            rows = json.loads((root / "apps" / "windows" / SHARD).read_text(encoding="utf-8"))
            self.assertEqual(len(rows), len(entries))


if __name__ == "__main__":
    unittest.main()
