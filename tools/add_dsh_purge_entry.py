#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Ensure the dsh-purge Community repository entry exists in all desktop catalogs.

The entry stays an open-page resource under AI -> DSH 插件. The extra
underscore-prefixed fields record the user-supplied download / plugin index /
DSH official repository links without affecting runtime scripts.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = ("windows", "darwin", "linux")
SHARD = "01-AI.json"
ENTRY = {
    "id": "dsh-purge",
    "简介": "dsh-purge Community（DeepSeek Harness 提示词/配置管理与宿主补丁插件；需要 DSH Desktop）",
    "分类": "AI",
    "子分类": "DSH 插件",
    "enabled": False,
    "repo_path": "kingcharleslzy-ai/dsh-purge",
    "open_page_only": True,
    "open_page_url": "https://github.com/kingcharleslzy-ai/dsh-purge",
    "releases_url": "https://github.com/kingcharleslzy-ai/dsh-purge/releases/tag/v1.8.24",
    "run_installer": False,
    "aliases": [
        "dsh-purge",
        "dsh-purge-community",
        "Purge",
        "DSH Desktop",
        "DSH 插件",
        "DeepSeek Harness",
        "Charles DSH 插件源",
    ],
    "_v1.8.24下载": "https://github.com/kingcharleslzy-ai/dsh-purge/releases/tag/v1.8.24",
    "_插件市场索引": "https://kingcharleslzy-ai.github.io/dsh-purge/index.json",
    "_DSH官方仓库": "https://github.com/deepseek-ai/deepseek-harness",
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    written = []
    for platform in PLATFORMS:
        path = args.root / "apps" / platform / SHARD
        raw = path.read_bytes()
        newline = "\r\n" if b"\r\n" in raw else "\n"
        data = json.loads(raw.decode("utf-8-sig"))
        if not isinstance(data, list):
            raise ValueError(f"分片不是数组：{path}")
        replaced = False
        for index, row in enumerate(data):
            if isinstance(row, dict) and row.get("id") == ENTRY["id"]:
                data[index] = dict(ENTRY)
                replaced = True
                break
        if not replaced:
            data.append(dict(ENTRY))
        payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        if path.read_bytes().decode("utf-8-sig") != payload:
            with open(path, "w", encoding="utf-8", newline=newline) as handle:
                handle.write(payload)
            written.append(path)
    if written:
        for path in written:
            print(f"已写入：{path.relative_to(args.root)}")
    else:
        print("目录已是最新，无需写入")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
