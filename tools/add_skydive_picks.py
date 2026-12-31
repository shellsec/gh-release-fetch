#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Add the open Skydive-family desktop agents to the desktop AI catalog.

Freefall is already maintained in 01-AI.json per platform; this script adds
Opensky, Valen-Team OpenSkydive and NanoSkydive as open-page entries and
verifies Freefall is present. Re-running is idempotent.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = ("windows", "darwin", "linux")
SHARD = "01-AI.json"
CATEGORY = "AI"
SUBCATEGORY = "桌面自动化"
SOURCE_MARK = "Skydive 精选"
INTRO_LIMIT = 72

# id, repo, 简介, extra aliases, open_page_url
PICKS = [
    (
        "opensky",
        "saadkamal/opensky",
        "Opensky（开源 Skydive 替代：语音/文字操控桌面，支持 Mac/Win/Linux 与 Ollama 离线）",
        ["Opensky", "saadkamal/opensky", "OpenAI Skydive 替代", "Ollama 桌面 Agent"],
        "https://github.com/saadkamal/opensky/releases",
    ),
    (
        "openskydive",
        "Valen-Team/open-skydive",
        "OpenSkydive（Valen-Team 开源桌面 Agent：逆向复现+双脑架构，含 4B 决策模型）",
        ["OpenSkydive", "Open Skydive", "openskydive", "Valen-Team/open-skydive", "Valen 4B", "双脑架构"],
        "https://github.com/Valen-Team/open-skydive/releases",
    ),
    (
        "nanoskydive",
        "TianyuCodings/NanoSkydive",
        "NanoSkydive（约 900 行 Python 的极简 Skydive 实现，可读可改，支持桌面/浏览器/机器人）",
        ["NanoSkydive", "nanoskydive", "TianyuCodings/NanoSkydive", "极简 Skydive"],
        "https://github.com/TianyuCodings/NanoSkydive",
    ),
]


def _unique(items):
    seen = set()
    result = []
    for item in items:
        item = str(item or "").strip()
        if not item or item.casefold() in seen:
            continue
        seen.add(item.casefold())
        result.append(item)
    return result


def build_entries() -> list[dict]:
    entries = []
    for item_id, repo, intro, extra_aliases, url in PICKS:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", item_id):
            raise ValueError(f"非法 ID：{item_id}")
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII):
            raise ValueError(f"非法仓库：{repo}")
        if len(intro) > INTRO_LIMIT:
            raise ValueError(f"简介超过 {INTRO_LIMIT} 字：{item_id}（{len(intro)}）")
        entries.append(
            {
                "id": item_id,
                "简介": intro,
                "分类": CATEGORY,
                "子分类": SUBCATEGORY,
                "enabled": False,
                "repo_path": repo,
                "aliases": _unique([repo.split("/", 1)[1], repo, *extra_aliases]),
                "open_page_only": True,
                "open_page_url": url,
                "run_installer": False,
                "_目录来源": SOURCE_MARK,
            }
        )
    return entries


def merge_catalog(root: Path, entries: list[dict]) -> list[Path]:
    written = []
    new_ids = {entry["id"] for entry in entries}
    for platform in PLATFORMS:
        platform_dir = root / "apps" / platform
        target = platform_dir / SHARD
        data = json.loads(target.read_text(encoding="utf-8-sig"))
        if not isinstance(data, list):
            raise ValueError(f"分片不是数组：{target}")
        if not any(
            isinstance(row, dict) and row.get("id") == "freefall"
            for row in data
        ):
            raise ValueError(f"{platform}: 缺少已有的 freefall 条目")
        conflicts = []
        for item_id in new_ids:
            for other in sorted(platform_dir.glob("*.json")):
                rows = json.loads(other.read_text(encoding="utf-8-sig"))
                if not isinstance(rows, list):
                    continue
                for row in rows:
                    if (
                        isinstance(row, dict)
                        and row.get("id") == item_id
                        and row.get("_目录来源") != SOURCE_MARK
                    ):
                        conflicts.append(f"{item_id}（{other.name}）")
        if conflicts:
            raise ValueError(f"{platform} 已存在同 ID：" + "、".join(conflicts[:5]))
        kept = [
            row
            for row in data
            if not (
                isinstance(row, dict)
                and (row.get("_目录来源") == SOURCE_MARK or row.get("id") in new_ids)
            )
        ]
        payload = json.dumps(kept + entries, ensure_ascii=False, indent=2) + "\n"
        if target.read_text(encoding="utf-8-sig") != payload:
            with open(target, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
            written.append(target)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    entries = build_entries()
    print(f"Skydive 系列条目：{len(entries)}（Freefall 已存在，保留）")
    for entry in entries:
        print(f"  {entry['id']}: {entry['简介']}")
    if args.dry_run:
        return 0
    written = merge_catalog(args.root, entries)
    if written:
        for path in written:
            try:
                shown = path.relative_to(args.root)
            except ValueError:
                shown = path
            print(f"已写入：{shown}")
    else:
        print("目录已是最新，无需写入")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
