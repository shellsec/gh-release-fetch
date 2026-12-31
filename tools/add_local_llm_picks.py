#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Add curated local LLM runtimes, inference engines and guides to 01-AI.json.

Re-running replaces only rows marked with ``_目录来源 = 本地大模型精选`` and
keeps every other catalog entry intact.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = ("windows", "darwin", "linux")
SHARD = "01-AI.json"
CATEGORY = "AI"
SOURCE_MARK = "本地大模型精选"
INTRO_LIMIT = 72

# id, 子分类, repo, 简介, extra aliases
PICKS = [
    ("local_llm_llmfit", "本地模型", "AlexsJones/llmfit",
     "llmfit（一条命令检测本机硬件可运行哪些大模型）", ["llmfit"]),
    ("local_llm_mnn", "本地模型", "alibaba/MNN",
     "MNN（阿里轻量高性能端侧推理引擎，支持本地 LLM 与边缘 AI）", ["MNN"]),
    ("local_llm_locally_uncensored", "本地模型", "PurpleDoubleD/locally-uncensored",
     "Locally Uncensored（本地 AI 工作室：对话、图像/视频生成与编程 Agent）", ["locally-uncensored"]),
    ("local_llm_ods", "本地模型", "Osmantic/ODS",
     "ODS（自有硬件上的本地 AI 平台：模型、对话、Agent 与工作流）", ["ODS"]),
    ("local_llm_turbo_fieldfare", "本地模型", "drumih/turbo-fieldfare",
     "Turbo Fieldfare（M 系列 Mac 上约 2GB 内存运行 Gemma 4 26B-A4B）", ["turbo-fieldfare"]),
    ("local_llm_shimmy", "本地模型", "Michael-A-Kuykendall/shimmy",
     "Shimmy（纯 Rust WebGPU 推理引擎，原生 GGUF 与 OpenAI API 兼容）", ["shimmy", "Shimmy"]),
    ("local_llm_splash", "本地模型", "incoai/splash",
     "Splash（面向 Apple Silicon 的本地 LLM 推理引擎）", ["splash"]),
    ("local_llm_project_maya", "本地模型", "mw00/project-maya",
     "Project Maya（单张 NVIDIA GPU 上高速运行 744B 级 GLM/DeepSeek 大模型）", ["Project Maya", "project-maya"]),
    ("local_llm_atomic_chat", "本地模型", "AtomicBot-ai/Atomic-Chat",
     "Atomic Chat（本地 AI 应用与 Agent 推理引擎，支持离线开源模型）", ["Atomic-Chat", "Atomic Chat"]),
    ("local_llm_rapid_mlx", "本地模型", "raullenchai/Rapid-MLX",
     "Rapid-MLX（Apple Silicon 的 OpenAI/Anthropic 兼容本地推理服务器）", ["Rapid-MLX", "Rapid MLX"]),
    ("local_llm_ogam", "本地模型", "off-grid-ai/OGAM",
     "OGAM（离线 AI 瑞士军刀：手机/Mac 上 GGUF LLM、视觉、语音与图像生成）", ["OGAM", "Off Grid AI"]),
    ("local_llm_llamasharp", "本地模型", "SciSharp/LLamaSharp",
     "LLamaSharp（C#/.NET 本地运行 LLaMA/LLaVA 的推理库）", ["LLamaSharp", "LLamaSharp"]),
    ("local_llm_atomic_agent", "本地模型", "AtomicBot-ai/atomic-agent",
     "Atomic Agent（本地优先 AI Agent，用 llama.cpp 在自己机器上运行模型）", ["atomic-agent", "Atomic Agent"]),
    ("local_llm_mtplx", "本地模型", "youssofal/MTPLX",
     "MTPLX（Apple Silicon 上的 Metal MTP 推理，Qwen 4 35B 最高 274 tok/s）", ["MTPLX"]),
    ("local_llm_mlx_serve", "本地模型", "ddalcu/mlx-serve",
     "mlx-serve（Apple Silicon 原生 LLM 推理服务器，兼容 OpenAI/Anthropic API）", ["mlx-serve"]),
    ("local_llm_llama_macos", "本地模型", "ggml-org/Llama-macOS",
     "Llama-macOS（llama.cpp 官方 Mac 菜单栏本地模型应用）", ["Llama-macOS", "Llama macOS"]),
    ("local_llm_openset", "本地模型", "opensetlabs/openset-llm",
     "OpenSet LLM（纯 CPU 本地推理，8GB 内存即可，OpenAI 兼容服务）", ["openset-llm", "OpenSet LLM"]),
    ("local_llm_nobodywho", "本地模型", "nobodywho-ooo/nobodywho",
     "NobodyWho（可嵌入任意设备的本地 LLM 推理引擎）", ["nobodywho", "NobodyWho"]),
    ("local_llm_node_llama_cpp", "本地模型", "withcatai/node-llama-cpp",
     "node-llama-cpp（Node.js 的 llama.cpp 绑定，本地运行与 JSON 约束输出）", ["node-llama-cpp"]),
    ("local_llm_big_moe_edge", "本地模型", "Helldez/BigMoeOnEdge",
     "BigMoeOnEdge（在手机/笔记本/边缘设备上运行超过内存的 MoE 大模型）", ["BigMoeOnEdge"]),
    ("local_llm_llama_modchip", "本地模型", "synchopate/llama-modchip",
     "llama-modchip（零 GPU 的 CPU/混合推理，本地运行超大 MoE 模型）", ["llama-modchip"]),
    ("local_llm_claude_code_local", "本地模型", "nicedreamzapp/claude-code-local",
     "claude-code-local（为 Claude Code 提供免费离线的本地模型替代）", ["claude-code-local"]),
    ("local_llm_openllm", "推理与加速", "bentoml/OpenLLM",
     "OpenLLM（把开源大模型运行并封装为 OpenAI 兼容 API 的平台）", ["OpenLLM", "openllm"]),
    ("local_llm_powerinfer", "推理与加速", "Tiiny-AI/PowerInfer",
     "PowerInfer（面向本地部署的高速 LLM 推理服务）", ["PowerInfer", "powerinfer"]),
    ("local_llm_xinference", "推理与加速", "xorbitsai/inference",
     "Xinference（开源多模态推理平台，统一部署 LLM、视觉、语音等模型）", ["Xinference", "xinference"]),
    ("local_llm_dynamo", "推理与加速", "ai-dynamo/dynamo",
     "Dynamo（数据中心级分布式推理服务框架）", ["Dynamo", "dynamo"]),
    ("local_llm_distributed_llama", "推理与加速", "b4rtaz/distributed-llama",
     "distributed-llama（把家用设备组成集群并行加速 LLM 推理）", ["distributed-llama"]),
    ("local_llm_exllamav3", "推理与加速", "turboderp-org/exllamav3",
     "ExLlamaV3（面向消费级 GPU 的量化与本地 LLM 推理库）", ["ExLlamaV3", "exllamav3"]),
    ("local_llm_hyperqwen", "推理与加速", "syv-ai/HyperQwen",
     "HyperQwen（单张 24GB 显卡高速服务大 Qwen 模型的 vLLM 方案）", ["HyperQwen"]),
    ("local_llm_awesome_local_llm", "模型与资源", "rafska/awesome-local-llm",
     "awesome-local-llm（本地运行 LLM 的平台、工具、实践与资源合集）", ["awesome-local-llm"]),
    ("local_llm_handy_ollama", "AI 学习", "datawhalechina/handy-ollama",
     "Handy Ollama（Datawhale《动手学 Ollama》CPU 部署大模型教程）", ["handy-ollama", "动手学Ollama"]),
    ("local_llm_guide", "AI 学习", "Hoper-J/AI-Guide-and-Demos-zh_CN",
     "AI Guide（从 API 到本地大模型部署与微调的中文教程与 Demo）", ["AI-Guide-and-Demos-zh_CN", "AI Guide"]),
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
    seen = set()
    for item_id, subcategory, repo, intro, extra_aliases in PICKS:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", item_id) or item_id in seen:
            raise ValueError(f"非法或重复 ID：{item_id}")
        seen.add(item_id)
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII):
            raise ValueError(f"非法仓库：{repo}")
        if len(intro) > INTRO_LIMIT:
            raise ValueError(f"简介超过 {INTRO_LIMIT} 字：{item_id}（{len(intro)}）")
        short_name = repo.split("/", 1)[1]
        entries.append(
            {
                "id": item_id,
                "简介": intro,
                "分类": CATEGORY,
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
    return entries


def merge_catalog(root: Path, entries: list[dict]) -> list[Path]:
    written = []
    new_ids = {entry["id"] for entry in entries}
    for platform in PLATFORMS:
        platform_dir = root / "apps" / platform
        target = platform_dir / SHARD
        if not target.exists():
            raise FileNotFoundError(f"缺少分片：{target}")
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
    counts = Counter(entry["子分类"] for entry in entries)
    print(f"本地大模型精选：{len(entries)}")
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
