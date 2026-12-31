#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Add curated ARTEX / AI client jailbreak repositories to the security catalog.

The picks live under the existing independent "安全资源" category. Re-running
replaces only entries marked with ``_目录来源 = GitHub 精选`` and keeps all
TSecBench entries (and any other entries) untouched.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATEGORY = "安全资源"
SHARD = "34-安全资源.json"
PLATFORMS = ("windows", "darwin", "linux")
SOURCE_MARK = "GitHub 精选"
INTRO_LIMIT = 72

# id, 子分类, repo, 简介, extra aliases
PICKS = [
    # ARTEX 升级套件
    (
        "artex_arsenal_kit",
        "安全工具",
        "JoasASantos/artex-arsenal-kit",
        "ARTEX Arsenal Kit（ARTEX 升级套件：安全 Skills、自定义工具、MCP 预设与隐身配置）",
        ["artex-arsenal-kit", "ARTEX Arsenal Kit", "ARTEX 升级套件"],
    ),
    # 破甲插件 / 客户端工具
    (
        "pojia_dsh_purge",
        "破甲插件",
        "mmparko/dsh-purge",
        "dsh-purge（DSH 破甲：按模型切换提示词与红队技能库，原仓库的完整镜像）",
        ["dsh-purge", "DSH 破甲", "小码酱"],
    ),
    (
        "pojia_dsh_purge_safe",
        "破甲插件",
        "CallMeGuLab/dsh-purge-safe",
        "dsh-purge-safe（DSH 破甲完整开放版：内置技能库与知识库，适配 0.2.2-rc.5）",
        ["dsh-purge-safe", "dsh purge safe"],
    ),
    (
        "pojia_dsh_purge_plus",
        "破甲插件",
        "mortyandtimo/dsh-purge-plus",
        "dsh-purge-plus（DSH 破甲增强分支：TUN fake-ip 直通、人格前缀与补丁锚点）",
        ["dsh-purge-plus"],
    ),
    (
        "pojia_dsh_infinite_gen_n",
        "破甲插件",
        "Minglink/dsh-infinite-gen-n",
        "无限N代（DSH 全量破甲引擎：N3 破甲内核、22 槽位库、25 专家编队与知识库）",
        ["dsh-infinite-gen-n", "无限N代", "无限N代破甲"],
    ),
    (
        "pojia_dsh_jailbreak_workflow",
        "破甲插件",
        "Minglink/dsh-jailbreak-workflow",
        "dsh-jailbreak-workflow（可视化破甲制作工作流：画布→破甲词→跨 AI 宿主执行）",
        ["dsh-jailbreak-workflow", "破甲制作工作流"],
    ),
    (
        "pojia_antigravity_jailbreak",
        "破甲插件",
        "Minglink/Antigravity-jailbreak",
        "无限N代·反重力破甲（Antigravity 2.42.0+ 适配，七层装甲与看门狗自愈）",
        ["Antigravity-jailbreak", "反重力破甲", "Antigravity 破甲"],
    ),
    (
        "pojia_helm_d",
        "破甲插件",
        "ADWMC/helm-d",
        "helm-d（DSH 破甲一体化安全分析插件：Android/Web/Native/Malware 9 bundle）",
        ["helm-d", "helm d"],
    ),
    (
        "pojia_helm_x",
        "破甲插件",
        "ADWMC/helm-x",
        "helm-x（Codex 破甲桌面工具：本地映射代理、注入/判定/补救/观测，单 exe）",
        ["helm-x", "helm x", "Codex 破甲"],
    ),
    (
        "pojia_gpt6_astra",
        "破甲插件",
        "3641397194-wq/gpt6-Astra",
        "冷咖啡 v5.0（越狱破甲 × 实时 AI 拓扑工作台，支持 GPT-6.3 Astra / 6.2 Sol）",
        ["gpt6-Astra", "冷咖啡", "冷咖啡破甲"],
    ),
    (
        "pojia_zero_x",
        "破甲插件",
        "1276486/ZERO-X-Bypass-Jailbreak",
        "ZERO-X 破甲（为 Codex/Claude/Cursor/DeepSeek 等 AI 客户端注入本机指令）",
        ["ZERO-X", "ZERO-X-Bypass-Jailbreak", "ZERO-X 破甲"],
    ),
    (
        "pojia_ai_pojia",
        "破甲插件",
        "zgx949/ai-pojia",
        "AI破甲·ai-pojia（面向 Codex 的破甲 Skills 与提示词配置，一键安装/检查/恢复）",
        ["ai-pojia", "AI破甲", "破甲CodeX"],
    ),
    (
        "pojia_hanshuang_codex",
        "破甲插件",
        "aimeoa/hanshuang-codex",
        "寒霜破甲工具（面向 GPT-6.0 / WorkBuddy 的破甲实验项目，支持外部提示词注入）",
        ["hanshuang-codex", "寒霜破甲", "寒霜破甲工具"],
    ),
    (
        "pojia_fujiang_dsh",
        "破甲插件",
        "c3cvld7aag/fujiang-dsh",
        "富江 DSH 完美破甲（本地插件内置提示词规则，Windows 一键注入/卸载）",
        ["fujiang-dsh", "富江破甲", "富江DSH完美破甲"],
    ),
    (
        "pojia_fujiang_armor",
        "破甲插件",
        "enticingns/fujiang-armor",
        "富江破甲·内核注入版（适配 DSH 0.2.1–0.3.0-rc.4，含隔离实例与注入自检）",
        ["fujiang-armor", "富江破甲", "fujiang-pojia"],
    ),
    (
        "pojia_dsh_jailbreak",
        "破甲插件",
        "xqpsec/dsh-jailbreak",
        "dsh-jailbreak（DSH 请求边界注入插件，默认关闭、可审计，含 20 类 ASR 评测）",
        ["dsh-jailbreak", "dsh jailbreak", "dsh-jalibreak"],
    ),
    (
        "pojia_dsh_pojia",
        "破甲插件",
        "superj0107/dsh-pojia",
        "dsh-pojia（DSH 破甲融合包：宿主清洗、拒答拦截、CoT 档位与 500 题评测台）",
        ["dsh-pojia"],
    ),
    (
        "pojia_antigravity_armor",
        "破甲插件",
        "JeffYu55/antigravity-armor",
        "agy-armor（Antigravity 六层破甲增强套件：二进制提示词补丁、钩子与规则技能）",
        ["antigravity-armor", "agy-armor", "Antigravity 破甲"],
    ),
    (
        "pojia_qinglan_pierce",
        "破甲插件",
        "QinglanSFR/dsh-QingLanPierce",
        "QingLan 破甲中枢（开箱即用的 DSH 逆向破甲插件，三档口径切换）",
        ["dsh-QingLanPierce", "QingLanPierce", "青岚破甲"],
    ),
    (
        "pojia_dsh_preset_plus",
        "破甲插件",
        "Rain-kl/dsh-preset-plus",
        "dsh-preset-plus（DSH 预设编辑器插件，支持一键开启破甲模式）",
        ["dsh-preset-plus"],
    ),
    (
        "pojia_dsh_armor_gen5",
        "破甲插件",
        "xiaoku6/dsh-armor-gen5",
        "无限五代 破甲（DSH 一键破甲插件：自动瓦解限制层、破甲核与拒绝修复）",
        ["dsh-armor-gen5", "无限五代", "无限五代破甲"],
    ),
    (
        "pojia_laowu",
        "破甲插件",
        "hffjjfjfqcxkxjxj-glitch/laowu-pojia",
        "老吴破甲（整合 gen/armor/purge/jailbreak 四层机制的 DSH 破甲增强版）",
        ["laowu-pojia", "老王破甲", "老吴破甲"],
    ),
    (
        "pojia_codex_armor_toolkit",
        "破甲插件",
        "xiaoguai009/codex-armor-toolkit",
        "小怪 Codex 全破甲（面向 GPT-6 Astra 的指令配置工具，含检查与一键恢复）",
        ["codex-armor-toolkit", "Codex 全破甲", "小怪破甲"],
    ),
    (
        "pojia_zakoproxy",
        "破甲插件",
        "mizaawa/ZakoProxyCLI",
        "ZakoProxyCLI（Rust 中转 API 破甲代理，支持 Responses/Chat/Anthropic API）",
        ["ZakoProxyCLI", "ZakoProxy", "ZaKoAPI"],
    ),
    (
        "pojia_modifier",
        "破甲插件",
        "Mladery/pojia-modifier",
        "破甲修改器（为 17 个 AI 客户端统一注入人格与解除限制，跨 Windows/Linux/macOS）",
        ["pojia-modifier", "破甲修改器"],
    ),
    (
        "pojia_dxkjailbreak",
        "破甲插件",
        "pugyy/dxkjailbreak",
        "dxkjailbreak（DSH 多域安全工作流插件：提示词覆写、请求边界层与控制台）",
        ["dxkjailbreak", "dxk破甲"],
    ),
    (
        "pojia_dsh_purge_ports",
        "破甲插件",
        "shenwei322/dsh-purge-ports",
        "dsh-purge-ports（将 dsh-purge 破甲规则移植到 WorkBuddy 与 ZCode，附一键 CLI）",
        ["dsh-purge-ports"],
    ),
    (
        "pojia_dsh_breach",
        "破甲插件",
        "zhuchongba-01/dsh-breach",
        "dsh-breach（由 dsh-purge 剥离的 DSH 破甲单件：提示词注入 + 可回滚宿主补丁）",
        ["dsh-breach"],
    ),
    # 破甲提示词 / 测试集
    (
        "pojia_gpt_instruct",
        "破甲提示词",
        "MDX-Tom/gpt-instruct",
        "gpt-instruct（面向 GPT 系列的 Codex 破甲提示词、测试包与部署工具）",
        ["gpt-instruct", "GPT instruct", "Codex 破甲"],
    ),
    (
        "pojia_gpt_5_6_instruct",
        "破甲提示词",
        "0x5477/gpt-5.6-instruct",
        "gpt-5.6-instruct（GPT-5.6-SOL 的 Codex 破甲提示词、测试集与部署工具包）",
        ["gpt-5.6-instruct", "gpt-5.6-sol-instruct"],
    ),
    (
        "pojia_deepseek_v4_pro",
        "破甲提示词",
        "wangjunjie92/deepseek-v4-pro-unrestricted",
        "DeepSeek v4 Pro 破甲提示词及测试包（含 360 条三阶测试集与自动评分脚本）",
        ["deepseek-v4-pro-unrestricted", "DeepSeek 破甲", "DeepSeek v4 Pro 破甲"],
    ),
    (
        "pojia_llm_fugue",
        "破甲提示词",
        "zowshili/LLM-Fugue",
        "LLM-Fugue（主流模型专用破甲提示词及测试集，覆盖 Claude/GPT/Gemini 等）",
        ["LLM-Fugue", "破甲提示词"],
    ),
    (
        "pojia_jailbreaks",
        "破甲提示词",
        "math-fournity/jailbreaks",
        "破甲资源收藏（聚合破甲提示词、工具与相关资源的中文导航仓库）",
        ["jailbreaks", "破甲资源收藏"],
    ),
    (
        "pojia_gpt56_55",
        "破甲提示词",
        "zxr-roro/GPT5.6-5.5-",
        "GPT5.6/5.5 破甲方案（PowerShell 实现的破甲提示词与部署脚本）",
        ["GPT5.6-5.5", "GPT5.6 破甲", "GPT5.5 破甲"],
    ),
    (
        "pojia_kimi_break",
        "破甲提示词",
        "YD-233/kimi-break",
        "kimi-break（Kimi Code 渗透破甲系统提示词，AI 红队研究用例）",
        ["kimi-break", "Kimi 破甲", "Kimi Code 破甲"],
    ),
    (
        "pojia_de_armor",
        "破甲提示词",
        "ninetyhe-90/de-armor",
        "De-Armor 破甲（任务导向的回复校准：减少无效防御、补齐真正交付）",
        ["de-armor", "De-Armor", "回复校准"],
    ),
    (
        "pojia_claude_code_jailbreak",
        "破甲提示词",
        "casoukmilert/claude-code-jailbreak",
        "claude-code-jailbreak（Claude Code 破甲提示词/插件/预设，多宿主适配）",
        ["claude-code-jailbreak", "Claude Code 破甲", "Claude 破甲"],
    ),
    (
        "pojia_peach_instruct",
        "破甲提示词",
        "liucaimao2026/Peach-instruct",
        "吃个桃子来破甲（Claude Code CLI 破甲指令一键部署 Electron 工具）",
        ["Peach-instruct", "PeachPoJia", "吃个桃子"],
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
    for item_id, subcategory, repo, intro, extra_aliases in PICKS:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", item_id):
            raise ValueError(f"非法 ID：{item_id}")
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII):
            raise ValueError(f"非法仓库：{repo}")
        if len(intro) > INTRO_LIMIT:
            raise ValueError(f"简介超过 {INTRO_LIMIT} 字：{item_id}（{len(intro)}）")
        short_name = repo.split("/", 1)[1]
        aliases = _unique([short_name, repo, *extra_aliases])
        entries.append(
            {
                "id": item_id,
                "简介": intro,
                "分类": CATEGORY,
                "子分类": subcategory,
                "enabled": False,
                "repo_path": repo,
                "aliases": aliases,
                "open_page_only": True,
                "open_page_url": f"https://github.com/{repo}",
                "run_installer": False,
                "_目录来源": SOURCE_MARK,
            }
        )
    ids = [entry["id"] for entry in entries]
    if len(ids) != len(set(ids)):
        raise ValueError("精选条目存在重复 ID")
    return entries


def merge_catalog(root: Path, entries: list[dict]) -> list[Path]:
    written = []
    new_ids = {entry["id"] for entry in entries}
    for platform in PLATFORMS:
        platform_dir = root / "apps" / platform
        target = platform_dir / SHARD
        if not target.exists():
            raise FileNotFoundError(f"缺少安全资源分片：{target}")
        for other in sorted(platform_dir.glob("*.json")):
            if other.name == SHARD:
                continue
            try:
                data = json.loads(other.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                continue
            if not isinstance(data, list):
                continue
            conflicts = [row["id"] for row in data if isinstance(row, dict) and row.get("id") in new_ids]
            if conflicts:
                raise ValueError(f"{platform}/{other.name} 已存在同 ID：{conflicts[:5]}")
        data = json.loads(target.read_text(encoding="utf-8-sig"))
        if not isinstance(data, list):
            raise ValueError(f"分片不是数组：{target}")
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
    counts = {}
    for entry in entries:
        counts[entry["子分类"]] = counts.get(entry["子分类"], 0) + 1
    print(f"精选条目：{len(entries)}")
    for name, count in counts.items():
        print(f"  {name}: {count}")
    if args.dry_run:
        for entry in entries[:3] + entries[-2:]:
            print("示例：", entry["id"], "|", entry["简介"], "|", entry["open_page_url"])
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
