#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Add curated AI productivity / replication / acceleration / agent projects.

The picks are grouped across the desktop AI catalog, Agent Skills, and the
security resources shard. Re-running replaces only rows marked with
``_目录来源 = GitHub 主题精选`` and keeps every other entry intact.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = ("windows", "darwin", "linux")
SOURCE_MARK = "GitHub 主题精选"
INTRO_LIMIT = 72

SHARDS = {
    "ai": ("01-AI.json", "AI"),
    "skills": ("32-Agent Skills.json", "Agent Skills"),
    "security": ("34-安全资源.json", "安全资源"),
}

# shard_key, id, 子分类, repo, 简介, extra aliases
PICKS = [
    # ---- 01-AI：推理与加速 ----
    ("ai", "prod_web_llm", "推理与加速", "mlc-ai/web-llm",
     "WebLLM（高性能浏览器内 LLM 推理引擎，基于 WebGPU 加速）", ["WebLLM", "web-llm"]),
    ("ai", "prod_mini_sglang", "推理与加速", "sgl-project/mini-sglang",
     "mini-sglang（SGLang 精简实现，用于理解现代 LLM 服务系统）", ["mini-sglang"]),
    ("ai", "prod_tokenspeed", "推理与加速", "lightseekorg/tokenspeed",
     "TokenSpeed（面向极速推理的 LLM 推理引擎）", ["TokenSpeed", "tokenspeed"]),
    ("ai", "prod_redknot", "推理与加速", "rednote-machine-learning/RedKnot",
     "RedKnot（高效长上下文 LLM 服务：头感知 KV 复用与 SegPagedAttention）", ["RedKnot"]),
    ("ai", "prod_tensorfold", "推理与加速", "ashhart/TensorFold",
     "TensorFold（支持 Metal、CUDA 与 Vulkan 的 LLM 推理引擎）", ["TensorFold"]),
    ("ai", "prod_sonar", "推理与加速", "dphnAI/sonar",
     "Sonar（面向大规模部署的 LLM 推理引擎）", ["Sonar LLM"]),
    ("ai", "prod_covex_neuron", "推理与加速", "Covex-Code/covex-neuron",
     "Covex Neuron（基于 vLLM 的 AWS Trainium LLM 推理引擎与 NKI 内核栈）", ["covex-neuron"]),
    ("ai", "prod_turborepo", "开发工具", "vercel/turborepo",
     "Turborepo（面向编码 Agent 的构建系统，加速 monorepo 任务）", ["Turborepo", "turborepo"]),
    # ---- 01-AI：复刻、研究、音视频 ----
    ("ai", "prod_website_cloner", "编程插件", "JCodesMore/ai-website-cloner-template",
     "AI Website Cloner（用 AI 编程 Agent 一条命令克隆任意网站）", ["ai-website-cloner-template", "网站克隆"]),
    ("ai", "prod_open_deep_research", "深度调研", "nickscamara/open-deep-research",
     "Open Deep Research（开源深度研究 Agent：用 Firecrawl 抓取网页并推理）", ["open-deep-research"]),
    ("ai", "prod_video_use", "视频剪辑", "browser-use/video-use",
     "video-use（用编程 Agent 编辑视频：剪辑、字幕与素材处理）", ["video-use"]),
    ("ai", "prod_arcreel", "视频生成", "ArcReel/ArcReel",
     "ArcReel（Agent 驱动的 AI 视频创作工作台，支持小说/剧本转视频与剪映草稿）", ["ArcReel"]),
    ("ai", "prod_aigcpanel", "语音合成", "modstart-lib/aigcpanel",
     "AIGCPanel（一站式 AI 数字人系统：视频合成、声音合成与声音克隆）", ["AIGCPanel", "aigcpanel"]),
    ("ai", "prod_deep_live_cam", "图像与视频生成", "hacksider/Deep-Live-Cam",
     "Deep-Live-Cam（实时换脸与单图一键视频 Deepfake 工具）", ["Deep-Live-Cam", "deep-live-cam"]),
    ("ai", "prod_open_generative_ai", "图像与视频生成", "Anil-matcha/Open-Generative-AI",
     "Open-Generative-AI（开源无审查 AI 图像与视频生成工作室，支持 800+ 模型）", ["Open-Generative-AI"]),
    ("ai", "prod_youdub", "语音与转录", "liuzhao1225/YouDub-Desktop",
     "YouDub Desktop（开源 AI 视频本地化与配音：识别、翻译、字幕与语音克隆）", ["YouDub", "YouDub-Desktop"]),
    ("ai", "prod_bilinote", "语音与转录", "JefferyHcool/BiliNote",
     "BiliNote（AI 视频笔记生成工具，为视频自动生成结构化笔记）", ["BiliNote"]),
    # ---- 01-AI：智能体、编程 Agent 与效率 ----
    ("ai", "prod_mirofish", "智能体", "666ghj/MiroFish",
     "MiroFish（简洁通用的群体智能引擎，用于预测万物）", ["MiroFish", "群体智能"]),
    ("ai", "prod_metagpt", "Agent 运行框架", "FoundationAgents/MetaGPT",
     "MetaGPT（多智能体框架：用 SOP 编排 AI 软件公司/团队）", ["MetaGPT"]),
    ("ai", "prod_grok_build", "终端 Agent", "xai-org/grok-build",
     "grok-build（xAI 开源的编程 Agent Harness 与全屏 TUI）", ["grok-build"]),
    ("ai", "prod_zcode", "终端 Agent", "zai-org/ZCode",
     "ZCode（Z.ai 编程 Agent Harness，支持扩展与多模型）", ["ZCode"]),
    ("ai", "prod_mistral_vibe", "终端 Agent", "mistralai/mistral-vibe",
     "Mistral Vibe（Mistral 官方极简 CLI 编程 Agent）", ["mistral-vibe", "Mistral Vibe"]),
    ("ai", "prod_freebuff", "终端 Agent", "CodebuffAI/freebuff",
     "Freebuff（免费 AI 编程 Agent，支持桌面、终端与浏览器）", ["Freebuff", "freebuff"]),
    ("ai", "prod_joyagent", "智能体", "jd-opensource/joyagent-jdgenie",
     "JoyAgent-JDGenie（京东开源端到端产品级通用智能体）", ["JoyAgent", "JDGenie"]),
    ("ai", "prod_voltagent", "Agent 运行框架", "VoltAgent/voltagent",
     "VoltAgent（开源 TypeScript AI Agent 工程平台与框架）", ["VoltAgent", "voltagent"]),
    ("ai", "prod_nasiko", "Agent 运行框架", "Nasiko-Labs/nasiko",
     "Nasiko（AI Agent 开放运行时）", ["Nasiko", "nasiko"]),
    ("ai", "prod_autoagent", "Agent 运行框架", "HKUDS/AutoAgent",
     "AutoAgent（零代码全自动 LLM Agent 框架）", ["AutoAgent"]),
    ("ai", "prod_openagent", "智能体", "the-open-agent/openagent",
     "OpenAgent（个人 AI 助手：RAG、Agent 循环、computer-use 与浏览器自动化）", ["openagent"]),
    ("ai", "prod_vibe_kanban", "Agent 工作台", "BloopAI/vibe-kanban",
     "Vibe Kanban（管理 Claude Code、Codex 等编程 Agent 的看板）", ["vibe-kanban", "Vibe Kanban"]),
    ("ai", "prod_agentmemory", "Agent 记忆", "rohitg00/agentmemory",
     "agentmemory（面向 AI 编程 Agent 的持久记忆）", ["agentmemory"]),
    ("ai", "prod_beads", "Agent 记忆", "gastownhall/beads",
     "Beads（给编程 Agent 的记忆升级）", ["Beads", "beads"]),
    ("ai", "prod_humanlayer", "Agent 工作台", "humanlayer/humanlayer",
     "HumanLayer（多人协作的编程 Agent 工作区）", ["HumanLayer", "humanlayer"]),
    ("ai", "prod_activepieces", "Agent 工作台", "activepieces/activepieces",
     "Activepieces（开源 AI Agent、MCP 与工作流自动化平台）", ["Activepieces", "activepieces"]),
    ("ai", "prod_magicrew", "Agent 工作台", "dtyq/magic",
     "Magicrew（一体化 AI 生产力平台：通用 Agent、工作流引擎与知识库）", ["Magicrew", "magic"]),
    ("ai", "prod_browser_use_webui", "浏览器自动化", "browser-use/web-ui",
     "browser-use web-ui（在浏览器中运行 browser-use AI Agent 的 Web UI）", ["browser-use web-ui", "web-ui"]),
    ("ai", "prod_agent_s", "桌面自动化", "simular-ai/Agent-S",
     "Agent-S（开源计算机使用 Agent，操控桌面 GUI 完成任务）", ["Agent-S", "Agent S"]),
    ("ai", "prod_pptagent", "文档与演示", "icip-cas/PPTAgent",
     "PPTAgent（反思式 Agentic 框架，自动生成 PowerPoint 演示文稿）", ["PPTAgent"]),
    # ---- 01-AI：MCP 服务 ----
    ("ai", "prod_playwright_mcp", "MCP 服务", "microsoft/playwright-mcp",
     "Playwright MCP（微软官方 Playwright 浏览器自动化 MCP 服务）", ["playwright-mcp"]),
    ("ai", "prod_github_mcp", "MCP 服务", "github/github-mcp-server",
     "GitHub MCP Server（GitHub 官方 MCP 服务，让 Agent 操作仓库与 Issue/PR）", ["github-mcp-server", "GitHub MCP"]),
    ("ai", "prod_mcp_inspector", "MCP 服务", "modelcontextprotocol/inspector",
     "MCP Inspector（MCP Server 的确定性测试与调试工具）", ["MCP Inspector", "mcp inspector"]),
    ("ai", "prod_firecrawl_mcp", "MCP 服务", "firecrawl/firecrawl-mcp-server",
     "Firecrawl MCP Server（为 AI Agent 提供搜索、抓取与网页交互的官方 MCP）", ["firecrawl-mcp-server"]),
    ("ai", "prod_excel_mcp", "MCP 服务", "haris-musa/excel-mcp-server",
     "Excel MCP Server（让 AI 创建和编辑 Excel 文件、图表与透视表）", ["excel-mcp-server"]),
    ("ai", "prod_notion_mcp", "MCP 服务", "makenotion/notion-mcp-server",
     "Notion MCP Server（Notion 官方 MCP，让 Agent 读写 Notion 内容）", ["notion-mcp-server", "Notion MCP"]),
    ("ai", "prod_windows_mcp", "MCP 服务", "CursorTouch/Windows-MCP",
     "Windows-MCP（让 AI 通过 MCP 操作 Windows 桌面的服务）", ["Windows-MCP"]),
    # ---- 01-AI：AI 学习 ----
    ("ai", "prod_500_agents", "AI 学习", "ashishpatel26/500-AI-Agents-Projects",
     "500 AI Agents Projects（500 个 AI Agent 行业应用案例精选）", ["500-AI-Agents-Projects"]),
    ("ai", "prod_awesome_ai_agents", "AI 学习", "e2b-dev/awesome-ai-agents",
     "awesome-ai-agents（AI 自主 Agent 项目大全与分类索引）", ["awesome-ai-agents"]),
    ("ai", "prod_genai_agents", "AI 学习", "NirDiamant/GenAI_Agents",
     "GenAI Agents（50+ 生成式 AI Agent 教程与实现）", ["GenAI_Agents"]),
    ("ai", "prod_learn_coding_agent", "AI 学习", "sanbuphy/learn-coding-agent",
     "learn-coding-agent（编程 Agent 研究资料与学习路线）", ["learn-coding-agent"]),
    ("ai", "prod_learnprompt", "AI 学习", "LearnPrompt/LearnPrompt",
     "LearnPrompt（永久免费开源的 AIGC 与 AI 编程课程）", ["LearnPrompt"]),
    ("ai", "prod_how_agentic", "AI 学习", "datawhalechina/how-agentic",
     "How Agentic（Datawhale《从零开始设计智能体》）", ["how-agentic", "How Agentic"]),
    ("ai", "prod_llm_beginner", "AI 学习", "nndl/llm-beginner",
     "LLM Beginner（《大模型与智能体》电子书与 6 个编程任务）", ["llm-beginner"]),
    ("ai", "prod_ai_coding_guide", "AI 学习", "stormzhang/ai-coding-guide",
     "AI Coding Guide（面向小白的 AI 编程 CLI 中文教程：Claude Code + Codex）", ["ai-coding-guide"]),
    # ---- 32-Agent Skills ----
    ("skills", "prod_skill_website_rebuild", "开发与测试", "boyang-hu/website-rebuild-skill",
     "website-rebuild-skill（复刻网站 Agent Skill：抓只读镜像、还原压缩代码并自动验收）", ["website-rebuild-skill"]),
    ("skills", "prod_skill_inference_opt", "开发与测试", "sybil-solutions/inference-optimisation-skill",
     "Inference Optimisation Skill（让 Agent 自动优化本地 LLM 服务速度的技能）", ["inference-optimisation-skill"]),
    ("skills", "prod_skill_superpowers_zh", "发现技能", "jnMetaCode/superpowers-zh",
     "superpowers-zh（superpowers 中文汉化增强版 + 4 个中国原创 skills）", ["superpowers-zh"]),
    # ---- 34-安全资源 ----
    ("security", "pojia_dsh_unrestricted", "破甲插件", "yexi-by/dsh-unrestricted",
     "dsh-unrestricted（DSH 提示词破限插件：解除回答限制，适配 Web 与桌面端）", ["dsh-unrestricted"]),
    ("security", "pojia_jailbreak_llms", "破甲提示词", "verazuo/jailbreak_llms",
     "jailbreak_llms（CCS'24 越狱提示词数据集：15,140 条 ChatGPT 越狱 prompt）", ["jailbreak_llms"]),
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


def build_entries() -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = {key: [] for key in SHARDS}
    seen_ids = set()
    for shard_key, item_id, subcategory, repo, intro, extra_aliases in PICKS:
        if shard_key not in SHARDS:
            raise ValueError(f"未知分片：{shard_key}")
        if not re.fullmatch(r"[a-z][a-z0-9_]*", item_id) or item_id in seen_ids:
            raise ValueError(f"非法或重复 ID：{item_id}")
        seen_ids.add(item_id)
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII):
            raise ValueError(f"非法仓库：{repo}")
        if len(intro) > INTRO_LIMIT:
            raise ValueError(f"简介超过 {INTRO_LIMIT} 字：{item_id}（{len(intro)}）")
        short_name = repo.split("/", 1)[1]
        grouped[shard_key].append(
            {
                "id": item_id,
                "简介": intro,
                "分类": SHARDS[shard_key][1],
                "子分类": subcategory,
                "enabled": False,
                "repo_path": repo,
                "aliases": _unique([short_name, repo, *extra_aliases]),
                "open_page_only": True,
                "open_page_url": f"https://github.com/{repo}",
                "run_installer": False,
                "_目录来源": SOURCE_MARK,
            }
        )
    return grouped


def merge_catalog(root: Path, grouped: dict[str, list[dict]]) -> list[Path]:
    written = []
    for platform in PLATFORMS:
        platform_dir = root / "apps" / platform
        new_ids = {entry["id"] for rows in grouped.values() for entry in rows}
        for shard_file, _ in SHARDS.values():
            if not (platform_dir / shard_file).exists():
                raise FileNotFoundError(f"缺少目录分片：{platform_dir / shard_file}")
        for other in sorted(platform_dir.glob("*.json")):
            try:
                data = json.loads(other.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                continue
            if not isinstance(data, list):
                continue
            conflicts = [
                row["id"]
                for row in data
                if isinstance(row, dict)
                and row.get("id") in new_ids
                and row.get("_目录来源") != SOURCE_MARK
            ]
            if conflicts:
                raise ValueError(f"{platform}/{other.name} 已存在同 ID：{conflicts[:5]}")
        for shard_key, entries in grouped.items():
            shard_file, _ = SHARDS[shard_key]
            target = platform_dir / shard_file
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
    grouped = build_entries()
    counts = Counter()
    for shard_key, entries in grouped.items():
        for entry in entries:
            counts[(SHARDS[shard_key][0], entry["子分类"])] += 1
    total = sum(len(rows) for rows in grouped.values())
    print(f"主题精选条目：{total}")
    for (shard, sub), count in counts.items():
        print(f"  {shard} / {sub}: {count}")
    if args.dry_run:
        for rows in grouped.values():
            for entry in rows[:2]:
                print("示例：", entry["id"], "|", entry["简介"], "|", entry["open_page_url"])
        return 0
    written = merge_catalog(args.root, grouped)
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
