#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Add curated AI projects, skills and security tools to the desktop catalog.

Entries are open-page resources. Re-running replaces only rows marked with
``_目录来源 = GitHub AI 精选`` and keeps all other entries untouched.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = ("windows", "darwin", "linux")
SOURCE_MARK = "GitHub AI 精选"
INTRO_LIMIT = 72

SHARDS = {
    "ai": ("01-AI.json", "AI"),
    "skills": ("32-Agent Skills.json", "Agent Skills"),
    "security": ("34-安全资源.json", "安全资源"),
}

# shard_key, id, 子分类, repo, 简介, extra aliases
PICKS = [
    # ---------- 01-AI.json ----------
    ("ai", "ai_pick_nvidia_noca", "桌面自动化", "NVIDIA/NOCA",
     "NVIDIA NOCA（开源计算机使用 Agent：跨桌面、浏览器与终端执行任务）", ["NOCA", "NVIDIA Open Computer Agent"]),
    ("ai", "ai_pick_vibe_trading", "智能体", "HKUDS/Vibe-Trading",
     "Vibe-Trading（HKUDS 个人交易 Agent：多 Agent、量化回测与 MCP 交易能力）", ["Vibe-Trading"]),
    ("ai", "ai_pick_trading_agents", "智能体", "TauricResearch/TradingAgents",
     "TradingAgents（面向金融研究的 LLM 多智能体交易分析框架）", ["TradingAgents"]),
    ("ai", "ai_pick_autogpt", "智能体", "Significant-Gravitas/AutoGPT",
     "AutoGPT（自主 AI Agent 平台：研究、内容、销售与运营等多任务团队）", ["AutoGPT"]),
    ("ai", "ai_pick_nanobot", "智能体", "HKUDS/nanobot",
     "Nanobot（轻量开源个人 AI Agent，支持多模型与工具调用）", ["nanobot", "Nanobot"]),
    ("ai", "ai_pick_astrbot", "智能体", "AstrBotDevs/AstrBot",
     "AstrBot（多聊天平台 AI Agent 助手与开发框架，支持插件扩展）", ["AstrBot"]),
    ("ai", "ai_pick_cowagent", "智能体", "zhayujie/CowAgent",
     "CowAgent（开源个人 AI 助手与 Agent Harness：多 Agent、多模型、多通道）", ["CowAgent"]),
    ("ai", "ai_pick_qwenpaw", "智能体", "agentscope-ai/QwenPaw",
     "QwenPaw（AgentScope 个人 AI 助手，可在本地或云端部署并接入聊天应用）", ["QwenPaw"]),
    ("ai", "ai_pick_vane", "智能搜索", "ItzCrazyKns/Vane",
     "Vane（AI 驱动的问答与搜索回答引擎）", ["Vane"]),
    ("ai", "ai_pick_aionui", "Agent 工作台", "iOfficeAI/AionUi",
     "AionUi（统一管理 Claude Code、Codex 等 20+ CLI Agent 的协作工作台）", ["AionUi"]),
    ("ai", "ai_pick_dsh_go", "Agent 工作台", "ccch1mneyyy/dsh-go",
     "DSH Go（把 DeepSeek Harness、Claude Code、Codex 等 Agent 装进口袋；手机运行，也能远程控电脑）",
     ["dsh-go", "dsh-Go", "DSH Go", "DSH Run", "手机 Agent"]),
    ("ai", "ai_pick_flowise", "Agent 工作台", "FlowiseAI/Flowise",
     "Flowise（可视化搭建 AI Agent 与工作流的低代码平台）", ["Flowise"]),
    ("ai", "ai_pick_ruflo", "Agent 运行框架", "ruvnet/ruflo",
     "Ruflo（多智能体蜂群编排 Agent Harness：自适应记忆、自学习与向量 RAG）", ["ruflo", "claude-flow"]),
    ("ai", "ai_pick_harness2", "Agent 运行框架", "google-research/harness2",
     "Harness²（Google Research 开放世界递归 Agent Harness 即插即用框架）", ["Harness2", "Harness²"]),
    ("ai", "ai_pick_jcode", "终端 Agent", "1jehuang/jcode",
     "jcode（Rust 高性能编程 Agent Harness，适合多 Agent 并行开发）", ["jcode"]),
    ("ai", "ai_pick_oh_my_pi", "终端 Agent", "can1357/oh-my-pi",
     "oh-my-pi（内嵌 IDE 能力的终端 AI 编程 Agent）", ["oh-my-pi", "omp"]),
    ("ai", "ai_pick_codewhale", "终端 Agent", "codewhale-hq/Codewhale",
     "Codewhale（Rust 开源编程 Agent，支持终端/Web/桌面、多 Agent 与 MCP）", ["Codewhale"]),
    ("ai", "ai_pick_anarlog", "语音与转录", "fastrepl/anarlog",
     "anarlog（本地优先 AI 会议笔记：离线 SQLite、BYOK、无需机器人入会）", ["anarlog"]),
    ("ai", "ai_pick_onyx", "知识库与RAG", "onyx-dot-app/onyx",
     "Onyx（开源 AI 平台：AI 对话、企业搜索与知识库，支持任意 LLM）", ["Onyx", "Danswer"]),
    ("ai", "ai_pick_weknora", "知识库与RAG", "Tencent/WeKnora",
     "WeKnora（腾讯开源 LLM 知识平台：文档转 RAG、推理 Agent 与自维护 Wiki）", ["WeKnora"]),
    ("ai", "ai_pick_private_gpt", "知识库与RAG", "zylon-ai/private-gpt",
     "PrivateGPT（本地模型私有 AI 应用层：RAG、工具、MCP 与 Text-to-SQL）", ["PrivateGPT", "private-gpt"]),
    ("ai", "ai_pick_serviette", "知识库与RAG", "pathwaycom/serviette",
     "Serviette（无代码 RAG 服务：答案与文档实时同步，支持 8 种向量库）", ["Serviette"]),
    ("ai", "ai_pick_mempalace", "Agent 记忆", "MemPalace/mempalace",
     "MemPalace（开源 AI 长期记忆系统，为 Agent 提供可检索记忆）", ["MemPalace", "mempalace"]),
    ("ai", "ai_pick_cognee", "Agent 记忆", "topoteretes/cognee",
     "Cognee（开源 Agent 记忆 SDK，为 AI 提供持久化长期记忆）", ["cognee"]),
    ("ai", "ai_pick_codebase_memory_mcp", "MCP 服务", "DeusData/codebase-memory-mcp",
     "codebase-memory-mcp（本地代码智能 MCP：代码、文档与基础设施持久图谱）", ["codebase-memory-mcp"]),
    ("ai", "ai_pick_context7", "MCP 服务", "upstash/context7",
     "Context7（为 AI 编程 Agent 提供实时最新文档的 MCP 服务与平台）", ["Context7"]),
    ("ai", "ai_pick_chrome_devtools_mcp", "MCP 服务", "ChromeDevTools/chrome-devtools-mcp",
     "Chrome DevTools MCP（让编程 Agent 检查与调试 Chrome 的 MCP 服务）", ["chrome-devtools-mcp", "Chrome DevTools MCP"]),
    ("ai", "ai_pick_awesome_mcp_servers", "模型与资源", "punkpeye/awesome-mcp-servers",
     "awesome-mcp-servers（MCP Server 资源大全与分类索引）", ["awesome-mcp-servers", "MCP Servers"]),
    ("ai", "ai_pick_context_mode", "上下文优化", "mksglu/context-mode",
     "Context Mode（本地插件：把工具输出移出编程 Agent 上下文并支持 SQLite 搜索）", ["context-mode", "Context Mode"]),
    ("ai", "ai_pick_prompt_optimizer", "提示词工具", "linshenkx/prompt-optimizer",
     "Prompt Optimizer（AI 提示词优化、调试与多模型测试工具）", ["prompt-optimizer", "Prompt Optimizer"]),
    ("ai", "ai_pick_prompts_chat", "提示词工具", "f/prompts.chat",
     "prompts.chat（原 Awesome ChatGPT Prompts：开源提示词分享与收藏社区）", ["prompts.chat", "Awesome ChatGPT Prompts"]),
    ("ai", "ai_pick_system_prompts_leaks", "提示词工具", "asgeirtj/system_prompts_leaks",
     "system_prompts_leaks（收集 ChatGPT、Claude、Gemini 等系统提示词泄露）", ["system_prompts_leaks"]),
    ("ai", "ai_pick_unsloth", "本地模型", "unslothai/unsloth",
     "Unsloth（本地高效训练与微调 LLM/扩散模型，支持 GGUF、MLX 等）", ["Unsloth", "unsloth"]),
    ("ai", "ai_pick_llamafactory", "本地模型", "hiyouga/LlamaFactory",
     "LLaMA-Factory（统一高效微调 100+ LLM/VLM 的开源框架）", ["LLaMA-Factory", "LlamaFactory"]),
    ("ai", "ai_pick_transformers", "模型评估与开发", "huggingface/transformers",
     "Transformers（Hugging Face 模型定义与训练/推理框架）", ["Transformers", "transformers"]),
    ("ai", "ai_pick_litellm", "模型网关", "BerriAI/litellm",
     "LiteLLM（统一调用 100+ LLM API 的 AI 网关与 Python SDK）", ["LiteLLM", "litellm"]),
    ("ai", "ai_pick_cliproxyapi", "模型网关", "router-for-me/CLIProxyAPI",
     "CLIProxyAPI（把 Antigravity、Codex、Claude 等包装为兼容多协议 API 的代理）", ["CLIProxyAPI"]),
    ("ai", "ai_pick_omniroute", "模型网关", "cheaper-inference/OmniRoute",
     "OmniRoute（聚合 541 家提供商与免费模型的 OpenAI 兼容路由网关）", ["OmniRoute"]),
    ("ai", "ai_pick_magpie", "模型网关", "yetone/magpie",
     "Magpie（聚合并调度 Claude、ChatGPT、Copilot 等订阅额度的本地网关）", ["Magpie", "magpie"]),
    ("ai", "ai_pick_gstack", "编程插件", "garrytan/gstack",
     "gstack（为 Agent 生成代码提供审查、QA、危险命令防护与证据化 PR）", ["gstack"]),
    ("ai", "ai_pick_oh_my_openagent", "编程插件", "code-yeongyu/oh-my-openagent",
     "oh-my-openagent（OmO 编程 Agent 插件，支持图工程与多 Agent 编排）", ["oh-my-openagent", "OmO"]),
    ("ai", "ai_pick_cursor_plugins", "编程插件", "cursor/plugins",
     "Cursor Plugins（Cursor 官方插件集合与插件规范）", ["cursor/plugins", "Cursor 插件"]),
    ("ai", "ai_pick_claude_plugins_official", "编程插件", "anthropics/claude-plugins-official",
     "Claude Plugins Official（Anthropic 官方管理的 Claude Code 插件目录）", ["claude-plugins-official", "Claude Plugins"]),
    ("ai", "ai_pick_ecc", "编程插件", "affaan-m/ECC",
     "ECC（Agent Harness 性能优化系统：Skills、记忆、安全与研究流程）", ["ECC", "everything-claude-code"]),
    ("ai", "ai_pick_ai_for_beginners", "AI 学习", "microsoft/generative-ai-for-beginners",
     "Generative AI for Beginners（微软 21 课生成式 AI 入门教程）", ["generative-ai-for-beginners"]),
    ("ai", "ai_pick_llms_from_scratch", "AI 学习", "rasbt/LLMs-from-scratch",
     "LLMs from Scratch（从零用 PyTorch 实现类 ChatGPT 大模型）", ["LLMs-from-scratch"]),
    ("ai", "ai_pick_hello_agents", "AI 学习", "datawhalechina/hello-agents",
     "Hello Agents（Datawhale《从零开始构建智能体》教程与代码）", ["hello-agents", "Hello Agents"]),
    ("ai", "ai_pick_prompt_engineering_guide", "AI 学习", "dair-ai/Prompt-Engineering-Guide",
     "Prompt Engineering Guide（提示工程、上下文工程、RAG 与 Agent 指南）", ["Prompt-Engineering-Guide"]),
    ("ai", "ai_pick_llm_course", "AI 学习", "mlabonne/llm-course",
     "LLM Course（大语言模型学习路线、Colab 笔记与实战课程）", ["llm-course"]),
    ("ai", "ai_pick_ai_agent_book", "AI 学习", "bojieli/ai-agent-book",
     "AI Agent Book（《深入理解 AI Agent：设计原理与工程实践》开源书）", ["ai-agent-book"]),
    # ---------- 32-Agent Skills.json ----------
    ("skills", "ai_skill_google_skills", "发现技能", "google/skills",
     "Google Agent Skills（Google 产品与技术官方 Agent 技能集，含 Google Cloud）", ["google/skills"]),
    ("skills", "ai_skill_gemini_skills", "发现技能", "google-gemini/gemini-skills",
     "Gemini API Skills（Gemini API/SDK 与模型交互技能库）", ["gemini-skills"]),
    ("skills", "ai_skill_claude_code_skills", "发现技能", "VoltAgent/claude-code-skills",
     "Claude Code Skills（1000+ 官方与社区 Agent 技能精选合集）", ["claude-code-skills"]),
    ("skills", "ai_skill_openclaw_skills", "发现技能", "VoltAgent/awesome-openclaw-skills",
     "OpenClaw Skills（从 ClawHub 6000+ 条目精选的 OpenClaw 技能合集）", ["awesome-openclaw-skills"]),
    ("skills", "ai_skill_awesome_design_md", "写作与视觉创作", "VoltAgent/awesome-design-md",
     "Awesome DESIGN.md（热门品牌设计系统分析，供编程 Agent 生成匹配 UI）", ["awesome-design-md", "DESIGN.md"]),
    ("skills", "ai_skill_academic_research", "调研与数据分析", "Imbad0202/academic-research-skills",
     "Academic Research Skills（Claude Code 学术研究：调研→写作→评审→修订）", ["academic-research-skills"]),
    ("skills", "ai_skill_i_have_adhd", "开发与测试", "ayghri/i-have-adhd",
     "I Have ADHD（让编程 Agent 先给答案、避免冗长埋没重点的输出技能）", ["i-have-adhd"]),
    ("skills", "ai_skill_wshobson_agents", "发现技能", "wshobson/agents",
     "wshobson/agents（面向 Claude Code/Codex/Cursor 等的 Agents、Skills 与命令集）", ["wshobson/agents"]),
    ("skills", "ai_skill_transitions", "写作与视觉创作", "Jakubantalik/transitions.dev",
     "Transitions.dev（43+ 可复用 CSS 交互动效与 UI Motion Skill 合集）", ["transitions.dev"]),
    # ---------- 34-安全资源.json ----------
    ("security", "sec_pick_artex", "开源 Agent", "BaaRai/ARTEX",
     "ARTEX（BaaRai 社区延续版：多智能体双图谱、MITM 流量证据、审批、范围控制、沙箱与 Kubernetes）",
     ["ARTEX", "BaaRai/ARTEX", "BaaRai ARTEX"]),
    ("security", "sec_pick_brtex", "开源 Agent", "ThanatosXingYu/BRTEX",
     "BRTEX（ARTEX 自用魔改版：保留双图谱与流量证据，增加断流续写、故障重试、主 Agent 有界续跑和模型轮转）",
     ["BRTEX", "ARTEX 魔改版", "ARTEX 自用魔改版"]),
    ("security", "sec_pick_ruoji6_artex", "开源 Agent", "RuoJi6/ARTEX",
     "RuoJi6/ARTEX（ARTEX 原作者维护版：Docker 沙箱、网关、审批记录、UA 随机化，保留完整 Planner/Worker）",
     ["ARTEX", "RuoJi6", "ARTEX 原作者维护版"]),
    ("security", "sec_pick_openhack", "开源 Agent", "openhackai/OpenHack",
     "OpenHack（本地 AI 安全扫描器：源码审计与授权 Web 渗透，含证据验证）", ["OpenHack"]),
    ("security", "sec_pick_garak", "安全工具", "NVIDIA/garak",
     "garak（NVIDIA LLM 漏洞扫描器：190+ 探针，覆盖提示注入、越狱与数据泄露）", ["garak"]),
    ("security", "sec_pick_heretic", "安全工具", "p-e-w/heretic",
     "Heretic（免训练语言模型修改：去除审查、抑制套话、降低谄媚；已归档）", ["Heretic", "heretic"]),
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
    for entries in grouped.values():
        for entry in entries:
            counts[(SHARDS[next(k for k, v in SHARDS.items() if v[1] == entry["分类"])][0], entry["子分类"])] += 1
    total = sum(len(rows) for rows in grouped.values())
    print(f"AI 精选条目：{total}")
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
