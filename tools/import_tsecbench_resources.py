#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Import TSecBench learning resources into the desktop catalog.

Source page: https://tsecbench.zc.tencent.com/resources
The page reads a maintained README through:
    https://tsecbench.zc.tencent.com/api/v1/learning-resources/readme

All resources are added as open-page entries under the independent
"安全资源" category. Re-running is idempotent and refreshes entries that
came from this source (marked with ``_目录来源 = TSecBench``).
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SOURCE_URL = "https://tsecbench.zc.tencent.com/api/v1/learning-resources/readme"
PAGE_URL = "https://tsecbench.zc.tencent.com/resources"
CATEGORY = "安全资源"
SHARD = "34-安全资源.json"
PLATFORMS = ("windows", "darwin", "linux")
SOURCE_MARK = "TSecBench"
INTRO_LIMIT = 72

LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
SEPARATOR_RE = re.compile(r":?-{2,}:?")
GITHUB_RE = re.compile(
    r"https?://github\.com/([^/]+)/([^/#?]+?)(?:\.git)?/?(?:[?#].*)?$"
)


def _cells(line: str) -> list[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", text)]


def _links(text: str) -> list[tuple[str, str]]:
    return [
        (name, url)
        for name, url in LINK_RE.findall(text)
        if url.startswith(("http://", "https://"))
    ]


def _clean(text: str) -> str:
    text = str(text or "")
    text = re.sub(r"<small>.*?</small>", "", text, flags=re.S)
    text = re.sub(
        r"</?(?:br|sup|sub|b|i|em|strong|span|div|p)\b[^>]*>",
        " ",
        text,
        flags=re.I,
    )
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = LINK_RE.sub(lambda match: match.group(1), text)
    text = text.replace("\\|", "|")
    text = re.sub(r"\*\*|__|~~|`|\*", "", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _shorten(text: str, limit: int, *, word_boundary: bool = False) -> str:
    text = _clean(text)
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    if limit == 1:
        return "…"
    cut = text[: limit - 1].rstrip()
    if word_boundary and cut and re.match(r"[A-Za-z0-9]", cut[-1]):
        match = re.search(r"[A-Za-z0-9_./+-]+$", cut)
        if match and match.start() >= max(4, len(cut) - 18):
            trimmed = cut[: match.start()].rstrip(" ，,、/·-:;；（(")
            if len(trimmed) >= max(8, limit // 2):
                cut = trimmed
    cut = cut.rstrip(" ，,、/·-:;；：（(")
    return (cut + "…") if cut else "…"


def _brief(name: str, detail: str = "", limit: int = INTRO_LIMIT) -> str:
    name = _clean(name)
    detail = _clean(detail)
    if not detail:
        return _shorten(name, limit)
    full = f"{name}（{detail}）"
    if len(full) <= limit:
        return full
    room = limit - len(name) - 3
    if room >= 8:
        return f"{name}（{_shorten(detail, room)}）"
    return _shorten(name, limit)


def _paper_intro(title: str, topic: str = "", limit: int = INTRO_LIMIT) -> str:
    title = _clean(title)
    topic = _clean(topic)
    if not topic:
        return _shorten(title, limit)
    short_title = _shorten(title, 46, word_boundary=True)
    room = limit - len(short_title) - 3
    if room >= 8:
        return f"{short_title}（{_shorten(topic, room)}）"
    return _shorten(title, limit)


def _first_clause(text: str) -> str:
    text = _clean(text)
    text = re.split(r"[；;。]|\.(?:\s+|$)", text)[0]
    return text.strip(" ，,、")


def _strip_parens(text: str) -> str:
    cleaned = _clean(text)
    stripped = re.sub(r"（[^（）]*）|\([^()]*\)", " ", cleaned)
    stripped = re.sub(r"\s+", " ", stripped).strip()
    return stripped or cleaned


def _slug(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(text or ""))
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", ascii_text.lower()).strip("_")


def _github_repo(url: str) -> str:
    match = GITHUB_RE.fullmatch(url.strip())
    if not match:
        return ""
    return f"{match.group(1)}/{match.group(2)}"


def _rank_label(cell: str) -> str:
    raw = str(cell or "")
    if "🥇" in raw:
        return "冠军"
    if "🥈" in raw:
        return "亚军"
    if "🥉" in raw:
        return "季军"
    if "决赛" in raw:
        return "决赛入围"
    return _clean(raw)


def _tables(markdown: str) -> list[tuple[str, str, list[str], list[list[str]]]]:
    lines = markdown.splitlines()
    tables: list[tuple[str, str, list[str], list[list[str]]]] = []
    h2 = ""
    h3 = ""
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("## "):
            h2 = line[3:].strip()
            h3 = ""
        elif line.startswith("### "):
            h3 = line[4:].strip()
        elif line.startswith("|"):
            block: list[str] = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i])
                i += 1
            if len(block) >= 2:
                header = _cells(block[0])
                separator = _cells(block[1])
                if (
                    separator
                    and len(header) == len(separator)
                    and all(SEPARATOR_RE.fullmatch(cell.replace(" ", "")) for cell in separator if cell)
                ):
                    tables.append((h2, h3, header, [_cells(row) for row in block[2:]]))
            continue
        i += 1
    return tables


def parse_resources(markdown: str) -> list[dict]:
    """Parse the TSecBench README into normalized resource records."""
    resources: list[dict] = []
    used_ids: set[str] = set()

    def unique_id(base: str) -> str:
        base = (base or "tsec_item").strip("_")[:84]
        candidate = base
        n = 2
        while candidate in used_ids:
            candidate = f"{base}_{n}"
            n += 1
        used_ids.add(candidate)
        return candidate

    def add(
        *,
        base_id: str,
        section: str,
        subcategory: str,
        name: str,
        url: str,
        intro: str,
        repo: str = "",
        aliases: tuple[str, ...] | list[str] = (),
    ) -> None:
        url = (url or "").strip()
        if not url:
            return
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return
        cleaned_aliases: list[str] = []
        seen_aliases: set[str] = set()
        for alias in aliases:
            alias = _clean(alias)
            if not alias:
                continue
            key = alias.casefold()
            if key in seen_aliases:
                continue
            seen_aliases.add(key)
            cleaned_aliases.append(alias)
        resources.append(
            {
                "id": unique_id(base_id),
                "section": section,
                "subcategory": subcategory,
                "name": _clean(name),
                "url": url,
                "repo_path": repo,
                "intro": _clean(intro),
                "aliases": cleaned_aliases,
            }
        )

    for h2, h3, header, rows in _tables(markdown):
        if "开源Agent列表" in h2 and header[:3] == ["#", "项目", "Stars"]:
            for row in rows:
                if len(row) < 6:
                    continue
                links = _links(row[1])
                if not links:
                    continue
                name, url = links[0]
                repo = _github_repo(url)
                add(
                    base_id="tsec_agent_" + _slug(repo or name),
                    section="agent",
                    subcategory="开源 Agent",
                    name=name,
                    url=url,
                    intro=_brief(name, row[5]),
                    repo=repo,
                    aliases=[name, repo, _clean(row[1]), repo.split("/")[-1] if repo else ""],
                )
            continue

        if "开源模型" in h2 and len(header) >= 6 and header[1] == "模型":
            for row in rows:
                if len(row) < 6:
                    continue
                links = _links(row[1])
                if not links:
                    continue
                name, url = links[0]
                params = _strip_parens(row[2])
                publisher = _strip_parens(row[4])
                use = _clean(row[6]) if len(row) > 6 else ""
                desc = "" if use else _first_clause(row[5])
                detail = " · ".join(part for part in (params, publisher, use or desc) if part)
                add(
                    base_id="tsec_model_" + _slug(name),
                    section="model",
                    subcategory="安全模型",
                    name=name,
                    url=url,
                    intro=_brief(name, detail),
                    aliases=[name, *(link_name for link_name, _ in links)],
                )
            continue

        if "AI Skill 资源精选" in h2 and len(header) >= 5 and header[1] == "仓库":
            for row in rows:
                if len(row) < 5:
                    continue
                links = _links(row[1])
                if not links:
                    continue
                name, url = links[0]
                repo = _github_repo(url)
                add(
                    base_id="tsec_skill_" + _slug(repo or name),
                    section="skill",
                    subcategory="安全 Skills",
                    name=name,
                    url=url,
                    intro=_brief(name, _first_clause(row[4])),
                    repo=repo,
                    aliases=[name, repo, repo.split("/")[-1] if repo else ""],
                )
            continue

        if "MCP Server" in h2 and len(header) >= 5 and header[1] == "仓库":
            for row in rows:
                if len(row) < 5:
                    continue
                links = _links(row[1])
                if not links:
                    continue
                name, url = links[0]
                repo = _github_repo(url)
                add(
                    base_id="tsec_mcp_" + _slug(repo or name),
                    section="mcp",
                    subcategory="安全 MCP",
                    name=name,
                    url=url,
                    intro=_brief(name, _first_clause(row[4])),
                    repo=repo,
                    aliases=[name, repo, repo.split("/")[-1] if repo else ""],
                )
            continue

        if "赛事" in h2 and h3.startswith("1.") and len(header) >= 5 and header[2] == "CRS 系统":
            for row in rows:
                if len(row) < 5:
                    continue
                links = _links(row[4])
                if not links:
                    continue
                name = _clean(row[2])
                team = _clean(row[1])
                url = links[0][1]
                repo = _github_repo(url)
                add(
                    base_id="tsec_event_" + _slug(name or repo),
                    section="event",
                    subcategory="攻防赛事",
                    name=name,
                    url=url,
                    intro=_brief(name, f"DARPA AIxCC 2025 · {_rank_label(row[0])} · {team}"),
                    repo=repo,
                    aliases=[name, team, repo, repo.split("/")[-1] if repo else ""],
                )
            continue

        if "赛事" in h2 and h3.startswith("2.") and len(header) >= 4 and header[0] == "届次":
            for row in rows:
                if len(row) < 4:
                    continue
                links = [link for cell in row for link in _links(cell)]
                if not links:
                    continue
                name, url = next(
                    ((n, u) for n, u in links if "github.com" in u), links[0]
                )
                repo = _github_repo(url)
                when = _clean(row[1]).split("；")[0]
                detail = f"腾讯云智能渗透黑客松 · {_clean(row[0])} {when}".strip()
                add(
                    base_id="tsec_event_" + _slug(name or repo),
                    section="event",
                    subcategory="攻防赛事",
                    name=name,
                    url=url,
                    intro=_brief(name, detail),
                    repo=repo,
                    aliases=[name, repo, repo.split("/")[-1] if repo else ""],
                )
            continue

        if "赛事" in h2 and h3.startswith("3.") and len(header) >= 3 and header[0] == "作品":
            for row in rows:
                if len(row) < 3:
                    continue
                links = [link for cell in row for link in _links(cell)]
                if not links:
                    continue
                url = next((u for _, u in links if "github.com" in u), links[0][1])
                name = _clean(row[0])
                repo = _github_repo(url)
                add(
                    base_id="tsec_event_" + _slug(name or repo),
                    section="event",
                    subcategory="攻防赛事",
                    name=name,
                    url=url,
                    intro=_brief(name, "百度安全「Agent+」攻防能力挑战赛 2026 作品"),
                    repo=repo,
                    aliases=[name, _clean(row[0]), repo],
                )
            continue

        if "相关学术论文" in h2 and h3 and len(header) >= 6 and header[2] == "论文":
            subcategory = {
                "A.": "论文·红队渗透",
                "B.": "论文·漏洞挖掘",
                "C.": "论文·评测综述",
                "D.": "论文·欺骗防御",
            }.get(h3[:2], "学术论文")
            for row in rows:
                if len(row) < 6:
                    continue
                links = _links(row[2])
                if not links:
                    continue
                title, url = links[0]
                title = _clean(title)
                topic = _first_clause(row[5])
                add(
                    base_id="tsec_paper_" + _slug(_clean(row[0]) or title),
                    section="paper",
                    subcategory=subcategory,
                    name=title,
                    url=url,
                    intro=_paper_intro(title, topic),
                    aliases=[title],
                )
            continue

        if (
            h2.startswith("🧪")
            and len(header) >= 7
            and header[0] == "#"
            and header[1] == "Benchmark"
        ):
            for row in rows:
                if len(row) < 7:
                    continue
                links = _links(row[2])
                if not links:
                    continue
                name = _clean(row[1])
                url = links[0][1]
                repo = _github_repo(url)
                detail = "，".join(
                    part for part in (_clean(row[5]), _first_clause(row[6])) if part
                )
                add(
                    base_id="tsec_bench_" + _slug(name or repo),
                    section="bench",
                    subcategory="评测基准",
                    name=name,
                    url=url,
                    intro=_brief(name, detail),
                    repo=repo,
                    aliases=[name, repo, repo.split("/")[-1] if repo else ""],
                )
            continue

        if "商业化解决方案" in h2 and h3.startswith("🇨🇳") and len(header) >= 5 and header[0] == "#":
            for row in rows:
                if len(row) < 5:
                    continue
                links = _links(row[3])
                if not links:
                    continue
                company = _clean(row[1])
                product = _clean(row[2])
                name = f"{company} · {product}"
                index = re.sub(r"\D", "", _clean(row[0])) or str(len(resources) + 1)
                add(
                    base_id=f"tsec_vendor_cn_{index.zfill(2)}",
                    section="vendor",
                    subcategory="商业产品",
                    name=name,
                    url=links[0][1],
                    intro=_brief(name, _first_clause(row[4])),
                    aliases=[company, product],
                )
            continue

        if "商业化解决方案" in h2 and h3.startswith("🌍") and len(header) >= 6 and header[0] == "#":
            for row in rows:
                if len(row) < 6:
                    continue
                links = _links(row[3])
                if not links:
                    continue
                company = _clean(row[1])
                product = _clean(row[2])
                name = f"{company} · {product}"
                index = re.sub(r"\D", "", _clean(row[0])) or str(len(resources) + 1)
                add(
                    base_id=f"tsec_vendor_global_{index.zfill(2)}",
                    section="vendor",
                    subcategory="商业产品",
                    name=name,
                    url=links[0][1],
                    intro=_brief(name, _first_clause(row[5])),
                    aliases=[company, product],
                )
            continue

        if "Awesome List" in h2 and len(header) >= 5 and header[1] == "仓库":
            for row in rows:
                if len(row) < 5:
                    continue
                links = _links(row[1])
                if not links:
                    continue
                name, url = links[0]
                repo = _github_repo(url)
                add(
                    base_id="tsec_awesome_" + _slug(repo or name),
                    section="awesome",
                    subcategory="Awesome 资源",
                    name=name,
                    url=url,
                    intro=_brief(name, _first_clause(row[4])),
                    repo=repo,
                    aliases=[name, repo, repo.split("/")[-1] if repo else ""],
                )
            continue

    return resources


def build_entries(resources: list[dict]) -> list[dict]:
    entries: list[dict] = []
    for resource in resources:
        entry = {
            "id": resource["id"],
            "简介": resource["intro"],
            "分类": CATEGORY,
            "子分类": resource["subcategory"],
            "enabled": False,
        }
        if resource.get("repo_path"):
            entry["repo_path"] = resource["repo_path"]
        if resource.get("aliases"):
            entry["aliases"] = resource["aliases"]
        entry.update(
            {
                "open_page_only": True,
                "open_page_url": resource["url"],
                "run_installer": False,
                "_目录来源": SOURCE_MARK,
            }
        )
        entries.append(entry)
    return entries


def _write_if_changed(path: Path, payload: str, newline: str = "\n") -> bool:
    if path.exists():
        try:
            if path.read_text(encoding="utf-8-sig") == payload:
                return False
        except UnicodeDecodeError:
            pass
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline=newline) as handle:
        handle.write(payload)
    return True


def merge_catalog(root: Path, entries: list[dict]) -> list[Path]:
    """Write entries into apps/<platform>/34-安全资源.json and update root.json."""
    written: list[Path] = []
    new_ids = {entry["id"] for entry in entries}

    for platform in PLATFORMS:
        platform_dir = root / "apps" / platform
        if not platform_dir.is_dir():
            raise FileNotFoundError(f"缺少平台目录：{platform_dir}")
        conflicting: list[str] = []
        for other in sorted(platform_dir.glob("*.json")):
            if other.name == SHARD:
                continue
            try:
                data = json.loads(other.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                continue
            if not isinstance(data, list):
                continue
            for row in data:
                if isinstance(row, dict) and row.get("id") in new_ids:
                    conflicting.append(f"{row['id']}（{other.name}）")
        if conflicting:
            raise ValueError(f"{platform} 存在同 ID 条目：" + "、".join(conflicting[:10]))

        target = platform_dir / SHARD
        existing: list = []
        if target.exists():
            existing = json.loads(target.read_text(encoding="utf-8-sig"))
            if not isinstance(existing, list):
                raise ValueError(f"目录分片不是数组：{target}")
        kept = [
            row
            for row in existing
            if not (
                isinstance(row, dict)
                and (row.get("_目录来源") == SOURCE_MARK or str(row.get("id", "")).startswith("tsec_"))
            )
        ]
        payload = json.dumps(kept + entries, ensure_ascii=False, indent=2) + "\n"
        if _write_if_changed(target, payload):
            written.append(target)

    root_path = root / "apps" / "root.json"
    raw = root_path.read_bytes().decode("utf-8-sig")
    match = re.search(r'("independent_categories"\s*:\s*)(\[[^\]]*\])', raw, flags=re.S)
    if match:
        names = json.loads(match.group(2))
        if not isinstance(names, list):
            raise ValueError("apps/root.json 的 independent_categories 不是数组")
        if CATEGORY not in names:
            names.append(CATEGORY)
            new_raw = (
                raw[: match.start(2)]
                + json.dumps(names, ensure_ascii=False)
                + raw[match.end(2):]
            )
            root_path.write_bytes(new_raw.encode("utf-8"))
            written.append(root_path)
    else:
        newline = "\r\n" if "\r\n" in raw else "\n"
        added = f'  "independent_categories": {json.dumps([CATEGORY], ensure_ascii=False)},' + newline
        raw_with = raw.replace("{", "{" + newline + added, 1)
        root_path.write_bytes(raw_with.encode("utf-8"))
        written.append(root_path)
    return written


def load_markdown(input_path: Path | None) -> tuple[str, str]:
    if input_path is not None:
        raw = input_path.read_text(encoding="utf-8-sig")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return raw, "local"
        if isinstance(payload, dict) and isinstance(payload.get("content"), str):
            return payload["content"], str(payload.get("synced_at") or "local")
        return raw, "local"
    request = Request(
        SOURCE_URL,
        headers={
            "User-Agent": "gh-release-fetch-tsecbench-import",
            "Accept": "application/json",
        },
    )
    with urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("content"), str):
        raise ValueError("TSecBench 资源接口返回格式不正确")
    return payload["content"], str(payload.get("synced_at") or "unknown")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="仓库根目录")
    parser.add_argument(
        "--input",
        type=Path,
        help="离线输入：保存的 API JSON 或 Markdown 文件；省略则访问 TSecBench",
    )
    parser.add_argument("--dry-run", action="store_true", help="只解析并打印统计，不写文件")
    args = parser.parse_args(argv)

    markdown, synced_at = load_markdown(args.input)
    resources = parse_resources(markdown)
    if not resources:
        raise ValueError("未从 TSecBench 资源文档解析到任何条目")
    entries = build_entries(resources)

    counts = Counter(resource["subcategory"] for resource in resources)
    print(f"来源：{PAGE_URL}")
    print(f"同步时间：{synced_at}")
    print(f"解析条目：{len(entries)}")
    for name, count in counts.items():
        print(f"  {name}: {count}")
    duplicates = [item for item, count in Counter(entry["id"] for entry in entries).items() if count > 1]
    if duplicates:
        raise ValueError(f"生成条目存在重复 ID：{duplicates[:6]}")
    if len(entries) != len(resources):
        raise ValueError("条目数量与资源数量不一致")

    if args.dry_run:
        for entry in entries[:3]:
            print("示例：", entry["id"], "|", entry["简介"], "|", entry.get("open_page_url"))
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
    sys.exit(main())
