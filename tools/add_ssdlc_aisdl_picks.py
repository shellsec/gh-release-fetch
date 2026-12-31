#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Add the SSDLC + AISDL open-source toolchain to the security resources catalog.

All 38 tools are grouped by stage under the independent "安全资源" category.
Entries live in apps/{windows,darwin,linux}/34-安全资源.json and are marked with
``_目录来源 = SSDLC+AISDL 清单``. Re-running replaces only those entries.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = ("windows", "darwin", "linux")
SHARD = "34-安全资源.json"
CATEGORY = "安全资源"
SOURCE_MARK = "SSDLC+AISDL 清单"
INTRO_LIMIT = 72

# id, 子分类, repo, 简介, extra aliases, 备注
PICKS = [
    # 一、需求 & 威胁建模
    ("ssdlc_threat_dragon", "需求与威胁建模", "OWASP/threat-dragon",
     "OWASP Threat Dragon（开源威胁建模工具，绘制数据流图并识别威胁）",
     ["Threat Dragon", "OWASP Threat Dragon", "threat-dragon"], ""),
    ("ssdlc_pytm", "需求与威胁建模", "izar/pytm",
     "pytm（Python 威胁建模框架：用代码定义系统、数据流与威胁）",
     ["pytm", "Pythonic threat modeling"], ""),
    ("ssdlc_owasp_samm", "需求与威胁建模", "OWASP/samm",
     "OWASP SAMM（软件保证成熟度模型：评估与改进安全开发实践）",
     ["OWASP SAMM", "SAMM", "Software Assurance Maturity Model"],
     "仓库已归档（最后 push 2022-05），作为参考框架收录。"),
    # 二、提交 / 构建 / 供应链 / 门禁
    ("ssdlc_pre_commit", "构建与供应链", "pre-commit/pre-commit",
     "pre-commit（多语言 Git pre-commit 钩子管理框架）",
     ["pre-commit", "precommit"], ""),
    ("ssdlc_trufflehog", "构建与供应链", "trufflesecurity/trufflehog",
     "TruffleHog（扫描并验证代码仓库中的泄露凭据）",
     ["TruffleHog", "trufflehog"], ""),
    ("ssdlc_semgrep", "构建与供应链", "semgrep/semgrep",
     "Semgrep（多语言轻量静态分析，查找缺陷与不安全的代码模式）",
     ["Semgrep", "semgrep"], ""),
    ("ssdlc_syft", "构建与供应链", "anchore/syft",
     "Syft（从容器镜像与文件系统生成 SBOM 软件物料清单）",
     ["Syft", "syft", "SBOM"], ""),
    ("ssdlc_grype", "构建与供应链", "anchore/grype",
     "Grype（扫描容器镜像和文件系统漏洞的漏洞扫描器）",
     ["Grype", "grype"], ""),
    ("ssdlc_osv_scanner", "构建与供应链", "google/osv-scanner",
     "OSV-Scanner（基于 OSV.dev 的开源依赖漏洞扫描器）",
     ["OSV-Scanner", "osv-scanner"], ""),
    ("ssdlc_cosign", "构建与供应链", "sigstore/cosign",
     "Cosign（Sigstore 容器与二进制签名、验签及透明日志工具）",
     ["Cosign", "cosign", "Sigstore"], ""),
    ("ssdlc_dvc", "构建与供应链", "treeverse/dvc",
     "DVC（数据版本控制与机器学习实验管理工具）",
     ["DVC", "dvc", "iterative/dvc"],
     "原 iterative/dvc 已迁移至 treeverse/dvc，使用现行官方地址。"),
    # 三、模型、数据安全审计
    ("ssdlc_modelscan", "模型与数据安全", "protectai/modelscan",
     "ModelScan（检测模型序列化文件中的恶意代码与安全风险）",
     ["ModelScan", "modelscan"], ""),
    ("ssdlc_fickling", "模型与数据安全", "trailofbits/fickling",
     "Fickling（Python pickle 反编译与静态分析工具，用于审计模型文件）",
     ["Fickling", "fickling"], ""),
    ("ssdlc_presidio", "模型与数据安全", "data-privacy-stack/presidio",
     "Presidio（开源的 PII 检测、脱敏、掩码与匿名化框架）",
     ["Presidio", "presidio", "microsoft/presidio"],
     "原 microsoft/presidio 已迁移至 data-privacy-stack/presidio，使用现行官方地址。"),
    ("ssdlc_great_expectations", "模型与数据安全", "fivetran/great_expectations",
     "Great Expectations（数据质量断言与数据文档化框架）",
     ["Great Expectations", "great_expectations"],
     "原 great-expectations/great_expectations 已迁移至 fivetran/great_expectations。"),
    # 四、LLM / RAG / Agent / MCP 评测、红队
    ("ssdlc_promptfoo", "LLM 红队与评测", "promptfoo/promptfoo",
     "Promptfoo（提示词、Agent 与 RAG 评测及 AI 红队扫描平台）",
     ["Promptfoo", "promptfoo"], ""),
    ("ssdlc_garak", "LLM 红队与评测", "NVIDIA/garak",
     "garak（NVIDIA LLM 漏洞扫描器：提示注入、越狱、数据泄露等探针）",
     ["Garak", "garak", "leondz/garak"],
     "清单中的 leondz/garak 已重定向至 NVIDIA/garak；本分类已另有 sec_pick_garak，本条按阶段保留。"),
    ("ssdlc_pyrit", "LLM 红队与评测", "microsoft/PyRIT",
     "PyRIT（微软开源生成式 AI 红队测试工具包，支持自动扫描与多轮攻击）",
     ["PyRIT", "pyrit", "Azure/PyRIT"],
     "清单中的 Azure/PyRIT 已归档，现官方仓库为 microsoft/PyRIT。"),
    ("ssdlc_humanbound", "LLM 红队与评测", "humanbound/humanbound",
     "Humanbound（面向 AI Agent 的开源对抗测试引擎、SDK 与 CLI）",
     ["Humanbound", "humanbound", "humanbound-ai/humanbound"],
     "清单中的 humanbound-ai/humanbound 返回 404；现仓库为 humanbound/humanbound。"),
    ("ssdlc_pharos", "LLM 红队与评测", "pharosone/pharosone",
     "PharosOne（AI Agent 安全扫描器：运行攻击探针并输出攻击成功率报告）",
     ["PharosOne", "Pharos Framework", "pharosone/pharos"],
     "清单中的 pharosone/pharos 返回 404；当前同组织仓库为 pharosone/pharosone（规模较小，约 4 星）。"),
    ("ssdlc_rag_redteam", "LLM 红队与评测", "Srivatsa03/rag-redteam",
     "rag-redteam（RAG 管线评测：测量指令注入与文档泄露成功率）",
     ["rag-redteam", "rag redteam"], ""),
    ("ssdlc_mcp_scanner", "LLM 红队与评测", "cisco-ai-defense/mcp-scanner",
     "MCP Scanner（Cisco 开源 MCP Server 安全扫描器，发现工具与配置风险）",
     ["MCP Scanner", "mcp-scanner"], ""),
    ("ssdlc_a2a_scanner", "LLM 红队与评测", "cisco-ai-defense/a2a-scanner",
     "A2A Security Scanner（Cisco 开源 A2A Agent 安全扫描器）",
     ["A2A Security Scanner", "a2a-scanner"], ""),
    ("ssdlc_protectrag", "LLM 红队与评测", "Ritvik777/ProtectRAG",
     "ProtectRAG（面向 RAG 的评测与可观测性工具）",
     ["ProtectRAG", "ProtectRAG"], "仓库规模很小（0 星）；按清单收录，使用前请核对维护状态。"),
    ("ssdlc_purplellama", "LLM 红队与评测", "meta-llama/PurpleLlama",
     "PurpleLlama（Meta 开源 LLM 安全工具集：评测、基准与护栏）",
     ["PurpleLlama", "purplellama"], ""),
    # 五、运行时护栏、网关、策略、观测
    ("ssdlc_opa", "运行时护栏与观测", "open-policy-agent/opa",
     "Open Policy Agent（通用开源策略引擎，统一声明式策略与准入控制）",
     ["OPA", "Open Policy Agent", "opa"], ""),
    ("ssdlc_nemo_guardrails", "运行时护栏与观测", "NVIDIA-NeMo/Guardrails",
     "NeMo Guardrails（NVIDIA 可编程安全与主题护栏库，保护 LLM/Agent 应用）",
     ["NeMo Guardrails", "NeMo-Guardrails", "nemo guardrails"],
     "原 NVIDIA/NeMo-Guardrails 已迁移至 NVIDIA-NeMo/Guardrails，使用现行官方地址。"),
    ("ssdlc_vigil", "运行时护栏与观测", "deadbits/vigil-llm",
     "Vigil（检测提示注入、越狱与高风险 LLM 输入的护栏工具）",
     ["Vigil", "vigil-llm", "protectai/vigil"],
     "清单中的 protectai/vigil 已 404；同名 Vigil LLM 护栏项目现位于 deadbits/vigil-llm（最后更新 2024-01）。"),
    ("ssdlc_langfuse", "运行时护栏与观测", "langfuse/langfuse",
     "Langfuse（开源 LLM 工程平台：AI 网关、Agent 观测、评测与提示词管理）",
     ["Langfuse", "langfuse"], ""),
    ("ssdlc_mcp_gatehouse", "运行时护栏与观测", "nickgeorgeseo/mcp-gatehouse",
     "mcp-gatehouse（为 MCP Server 提供权限分级、审批门禁与审计日志）",
     ["mcp-gatehouse", "nickgeorgeai/mcp-gatehouse"],
     "清单中的 nickgeorgeai/mcp-gatehouse 404；现仓库为 nickgeorgeseo/mcp-gatehouse（规模较小，约 4 星）。"),
    ("ssdlc_openshell", "运行时护栏与观测", "ai-openshell/openshell",
     "OpenShell（安全、私密的自主 AI Agent 运行时）",
     ["OpenShell", "openshell", "NVIDIA/openshell"],
     "原 NVIDIA/openshell 已迁移至 ai-openshell/openshell，使用现行官方地址。"),
    # 六、黑盒、API、压测
    ("ssdlc_nuclei", "黑盒与压测", "projectdiscovery/nuclei",
     "Nuclei（基于模板的快速漏洞扫描器）",
     ["Nuclei", "nuclei"], ""),
    ("ssdlc_owasp_zap", "黑盒与压测", "zaproxy/zaproxy",
     "OWASP ZAP（Zed Attack Proxy，开源 Web 应用安全扫描与渗透代理）",
     ["OWASP ZAP", "ZAP", "zaproxy"], ""),
    ("ssdlc_k6", "黑盒与压测", "grafana/k6",
     "k6（Grafana 开源负载与压力测试工具，Go 核心 + JavaScript 脚本）",
     ["k6", "Grafana k6"], ""),
    # 七、漏洞闭环、证据管理
    ("ssdlc_defectdojo", "漏洞闭环", "DefectDojo/django-DefectDojo",
     "DefectDojo（开源漏洞管理、DevSecOps 与 ASPM 平台）",
     ["DefectDojo", "django-DefectDojo"], ""),
    # 八、靶场、基准、参考框架
    ("ssdlc_aigoat", "靶场与基准", "AISecurityConsortium/AIGoat",
     "AIGoat（开源 AI 安全靶场：提示注入、RAG 投毒、Agent 与 MCP 实战）",
     ["AIGoat", "AI Goat"], ""),
    ("ssdlc_harmbench", "靶场与基准", "centerforaisafety/HarmBench",
     "HarmBench（标准化自动化红队与鲁棒拒答评测框架）",
     ["HarmBench", "harmbench"], "仓库最后更新 2024-08，按清单收录。"),
    ("ssdlc_owasp_genai_security", "靶场与基准", "GenAI-Security-Project/GenAI-LLM-Top10",
     "OWASP GenAI Security（OWASP LLM 应用 Top 10 官方项目仓库）",
     ["OWASP GenAI Security", "GenAI Security", "OWASP LLM Top 10", "OWASP/genai-security"],
     "清单中的 OWASP/genai-security 返回 404；使用 OWASP GenAI Security Project 的 GenAI-LLM-Top10 官方仓库。"),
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
    for item_id, subcategory, repo, intro, extra_aliases, note in PICKS:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", item_id) or item_id in seen:
            raise ValueError(f"非法或重复 ID：{item_id}")
        seen.add(item_id)
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII):
            raise ValueError(f"非法仓库：{repo}")
        if len(intro) > INTRO_LIMIT:
            raise ValueError(f"简介超过 {INTRO_LIMIT} 字：{item_id}（{len(intro)}）")
        short_name = repo.split("/", 1)[1]
        entry = {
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
        if note:
            entry["_备注"] = note
        entries.append(entry)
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
    print(f"SSDLC + AISDL 工具条目：{len(entries)}")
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
