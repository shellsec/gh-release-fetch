"""Desktop settings and tool dispatch for the local MCP service."""

from concurrent.futures import Future
from functools import lru_cache
from http.client import HTTPConnection
import json
from ipaddress import IPv4Address
from pathlib import Path
import re
from secrets import token_urlsafe
import socket
import sys
import tkinter as tk
from time import monotonic
from threading import Thread
from tkinter import messagebox, ttk
from urllib.parse import unquote, urlsplit

import requests

from lookup_app import match_score
from tools import program_update, mcp_models as models
from tools.app_download import resolve_open_page_url
from tools.download_engine import atomic_json
from tools.gui_language import tr
from tools.gui_link_converter import choose_route, original_url
from tools.link_batch import convert_batch, public_links
from tools.link_formats import github_file, model_location
from tools.local_mcp import PRIVATE, Server
from tools.mcp_client_config import CLIENTS, configure_client
from tools.mcp_pipe import LocalPipe, request_pipe
from tools.repository_download import api
from tools import mcp_downloads as plans
from tools.device_info import hardware_info
from tools.download_checks import disk_free
from tools.release_choices import AssetPreferences

PORT = 18765


def check_connection(exchange):
    began = monotonic()
    initialized = exchange(dict(jsonrpc="2.0", id=1, method="initialize",
                                params={"protocolVersion": "2025-06-18"}))
    if initialized.get("result", {}).get("serverInfo", {}).get("name") != "GH Release Fetch":
        raise ValueError("initialize")
    reply = exchange(dict(jsonrpc="2.0", id=2, method="tools/call",
                          params={"name": "catalog_search", "arguments": {"query": "Superpowers"}}))
    result = reply.get("result", {})
    if result.get("isError") or not result.get("content"):
        raise ValueError("catalog_search")
    matches = json.loads(result["content"][0]["text"])
    if not isinstance(matches, list):
        raise ValueError("catalog_search")
    return len(matches), round((monotonic() - began) * 1000)


def lan_addresses():
    addresses = []
    try:
        # A UDP connect selects a source interface without sending packets.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))
            addresses.append(probe.getsockname()[0])
    except OSError:
        pass
    try:
        addresses.extend(sorted({item[4][0] for item in
                                 socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}))
    except OSError:
        pass
    return [address for address in dict.fromkeys(addresses)
            if any(IPv4Address(address) in network for network in PRIVATE)]


def tool(name, description, required=(), **fields):
    properties = {key: {"type": kind} if isinstance(kind, str) else kind for key, kind in fields.items()}
    return dict(name=name, description=description,
                inputSchema=dict(type="object", properties=properties, required=list(required), additionalProperties=False))


TOOLS = {t["name"]: t for t in (
    tool("catalog_categories", "List public local catalog platforms and categories"),
    tool("catalog_search", "Search the public local catalog, including Agent Skills. Pass page (1-based) or page_size for totals and deduplicated pages.",
         query="string", platform="string", category="string", subcategory="string", page=models.PAGE, page_size=models.SIZE),
    tool("model_search", "Search public models. Default huggingface, or modelscope. Page starts at 1.",
         ("query",), query="string", provider=models.PROVIDER, page=models.PAGE, page_size=models.SIZE),
    tool("model_files", "Preview files, sizes, quantization and URLs. Supply a public repository/tree url OR model_id plus provider. Optional path substring filter.",
         url="string", model_id="string", provider=models.PROVIDER, filter="string", page=models.PAGE, page_size=models.SIZE),
    tool("github_search", "Search GitHub repositories using official qualifiers such as language: and pushed:.",
         ("query",), query="string"),
    tool("hardware_info", "Read local OS, CPU, RAM, individual GPU memory and free download space. No serial numbers.",
         refresh="boolean"),
    tool("release_versions", "Page through public GitHub releases. Stable releases by default. Optional tag prefix (channel).",
         ("repository",), repository="string", page=models.PAGE, page_size=models.SIZE,
         prereleases="boolean", channel="string"),
    tool("release_assets", "Preview a GitHub release, with attachment details and an advisory recommendation. "
         "Use the returned version as tag and exact asset_name when downloading.",
         ("repository",), repository="string", tag="string", **plans.CRITERIA),
    tool("download_space", "Check free space in the configured destination. Optional size_bytes estimates peak "
         "space including parallel assembly before resume, or pass a public file URL for inspection.",
         platform=plans.PLATFORM, size_bytes={"type": "integer", "minimum": 0}, url="string", force_download="boolean"),
    tool("download_exists", "Check a public file URL against the configured destination. Only verified means "
         "that the local file hash matches public metadata. Same names and partial files are retained.",
         ("url",), url="string", platform=plans.PLATFORM),
    tool("convert_link", "Select an acceleration route for GitHub or public model files. model_route applies only to models.", ("url",), url="string", model_route=models.ROUTE),
    tool("convert_links", "Convert public GitHub, Hugging Face and ModelScope URLs from prose or a list. "
         "Up to 100 unique links. No download. Use model_files for model_repo and download with direct_url for chosen files.",
         text="string", urls={"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 100},
         model_route=models.ROUTE),
    tool("extract_links", "Extract and deduplicate download links.", ("text",), text="string"),
    tool("download", "Queue approved public file URLs or a GitHub repository with tag and exact asset_name. "
         "Alternatively supply platform, architecture and package_type for a unique match. "
         "Only remember a preference or force an extra copy if explicitly requested.",
         model_route=models.ROUTE, urls={"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 30},
         repository="string", tag="string", asset_name="string", remember_preference="boolean",
         force_download="boolean", **plans.CRITERIA),
    tool("download_status", "Check a task submitted through MCP.", ("task_id",), task_id="string"),
    tool("download_pause", "Pause an MCP download.", ("task_id",), task_id="string"),
    tool("download_resume", "Resume or retry an MCP download.", ("task_id",), task_id="string"),
    tool("catalog_status", "Check local catalog refresh status."),
    tool("catalog_refresh", "Start the existing public catalog refresh."),
)}

for name in ("catalog_categories", "catalog_search", "extract_links", "download_status", "catalog_status",
             "hardware_info", "release_versions", "download_exists", "download_space",
             "github_search", "release_assets", "convert_link", "convert_links", "model_search", "model_files"):
    TOOLS[name]["annotations"] = {
        "readOnlyHint": True,
        "openWorldHint": name in ("github_search", "release_versions", "download_space", "download_exists", "release_assets", "convert_link", "convert_links", "model_search", "model_files"),
    }


def get_release_assets(repository, **options):
    return plans.release_assets(repository, fetch=api, **options)


@lru_cache(maxsize=32)
def search_github(query, cache_window):
    with requests.get("https://api.github.com/search/repositories",
                      params={"q": query, "per_page": 25}, timeout=(5, 12)) as response:
        if response.status_code in (403, 429) and (
            response.headers.get("X-RateLimit-Remaining") == "0" or response.status_code == 429
        ):
            return {"rate_limited": True, "retry_after_seconds": response.headers.get("Retry-After"),
                    "reset_at_unix": response.headers.get("X-RateLimit-Reset")}
        response.raise_for_status()
        result = response.json()
    return {"incomplete": result["incomplete_results"], "repositories": [
        {"repo": row["full_name"], "url": row["html_url"], "description": row["description"],
         "stars": row["stargazers_count"], "pushed_at": row["pushed_at"]} for row in result["items"]
    ]}


class DesktopMCP:
    def __init__(self, app, profile):
        self.app = app
        self.path = profile / "mcp.json"
        self.server = None
        self.pipe = None
        self.error = ""
        try:
            config = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(config, dict):
                config = {}
        except (OSError, ValueError):
            config = {}
        token = config.get("token")
        self.config = dict(enabled=config.get("enabled") is not False, lan=config.get("lan") is True,
                           downloads=config.get("downloads") is not False,
                           token=token if isinstance(token, str) and re.fullmatch(r"[\w-]{40,100}", token) else token_urlsafe(32))

    def stop(self):
        self.stop_http()
        if self.pipe:
            self.pipe.stop()
            self.pipe = None

    def stop_http(self):
        if self.server:
            self.server.stop()
            self.server = None

    def start(self):
        self.stop_http()
        self.error = ""
        if not self.config["enabled"]:
            return
        source_url = f"https://github.com/{program_update.REPOSITORY}"
        if program_update.VERSION != "0.0":
            source_url += f"/tree/{program_update.VERSION}"
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            atomic_json(self.path, self.config)
            if sys.platform == "win32" and not self.pipe:
                self.pipe = LocalPipe(self.path.parent, lambda: self.config, TOOLS, self.invoke, source_url)
        except OSError as exc:
            self.error = str(exc)
        try:
            self.server = Server("0.0.0.0" if self.config["lan"] else "127.0.0.1", PORT,
                                 self.config["token"], TOOLS, self.invoke, source_url=source_url)
            self.server.start()
        except OSError as exc:
            self.error = str(exc)

    def settings(self):
        dialog = tk.Toplevel(self.app.window)
        dialog.title(tr("本地 MCP"))
        panel = ttk.Frame(dialog, padding=16)
        panel.pack(fill="both", expand=True)
        labels = {"enabled": "随程序启动 MCP", "lan": "允许局域网访问", "downloads": "允许 MCP 提交与管理下载"}
        settings = {key: tk.BooleanVar(dialog, value=self.config[key]) for key in labels}
        for key, label in labels.items():
            ttk.Checkbutton(panel, text=tr(label), variable=settings[key]).pack(anchor="w")
        status = tk.StringVar(dialog)
        ttk.Label(panel, textvariable=status, wraplength=440).pack(anchor="w", pady=8)
        ttk.Label(panel, text=tr("局域网使用 HTTP，仅在可信网络开启，请勿映射到公网。"),
                  wraplength=440).pack(anchor="w")
        address = tk.StringVar(dialog, value="127.0.0.1")
        address_row = ttk.Frame(panel)
        address_row.pack(fill="x", pady=8)
        address_box = ttk.Combobox(address_row, textvariable=address, state="readonly")
        address_box.pack(side="left", fill="x", expand=True)
        checking = False
        check_status = tk.StringVar(dialog)
        ttk.Label(panel, textvariable=check_status, wraplength=440).pack(anchor="w")

        def endpoint():
            return f"http://{address.get()}:{PORT}/mcp"

        def use_local_pipe():
            return address.get() == "127.0.0.1" and self.pipe is not None

        def show_status(_event=None):
            pending = any(value.get() != self.config[key] for key, value in settings.items())
            if pending:
                status.set(tr("待应用 · {address}").format(address=endpoint()) if settings["enabled"].get()
                           else tr("待应用 · MCP 将关闭"))
            else:
                status.set(self.error or (f"MCP · {endpoint()}" if self.server else tr("MCP 已关闭")))
            ready = "normal" if self.server and not pending else "disabled"
            apply_button.configure(state="normal" if pending else "disabled")
            can_connect = self.config["enabled"] and (self.pipe or self.server) and not pending
            instruction_button.configure(state="normal" if (use_local_pipe() or self.server) and self.config["enabled"]
                                         and not pending else "disabled")
            check_button.configure(state="normal" if (use_local_pipe() or self.server) and self.config["enabled"]
                                   and not pending and not checking else "disabled")
            more_menu.entryconfigure(0, state=ready)
            more_menu.entryconfigure(2, state="disabled" if pending else "normal")
            more_menu.entryconfigure(3, state="normal" if can_connect else "disabled")

        def update_status(prefer_lan=False):
            network = lan_addresses() if settings["lan"].get() else []
            addresses = [*network, "127.0.0.1"]
            address_box.configure(values=addresses)
            if prefer_lan or address.get() not in addresses:
                address.set(addresses[0])
            show_status()

        def selection_changed(_event=None):
            check_status.set("")
            show_status()

        address_box.bind("<<ComboboxSelected>>", selection_changed)

        def apply(rotate=False):
            previous = self.config.copy()
            self.config.update({key: value.get() for key, value in settings.items()})
            if rotate:
                self.config["token"] = token_urlsafe(32)
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                atomic_json(self.path, self.config)
                self.start()
            except OSError as exc:
                self.error = str(exc)
                self.config = previous
            update_status()
            if rotate and not self.error:
                copy(tr("令牌已更新，完整 Codex 配置已复制。也可通过「连接 AI 客户端」写入新令牌。"))

        def copy(message=None):
            config = (
                f'[mcp_servers.gh_release_fetch]\nurl = "{endpoint()}"\n'
                f'http_headers = {{ Authorization = "Bearer {self.config["token"]}" }}\n'
            )
            self.app.window.clipboard_clear()
            self.app.window.clipboard_append(config)
            messagebox.showinfo(tr("复制 Codex 配置"), message or
                                tr("已复制完整配置，包含访问令牌。请粘贴到 Codex 的 config.toml。"), parent=dialog)

        def copy_token():
            self.app.window.clipboard_clear()
            self.app.window.clipboard_append(self.config["token"])

        def self_check():
            nonlocal checking
            local, host, token = use_local_pipe(), address.get(), self.config["token"]
            checking = True
            check_status.set(tr("正在检查 MCP…"))
            show_status()

            def exchange(payload):
                if local:
                    return request_pipe(self.path.parent, payload, timeout=5)
                connection = HTTPConnection(host, PORT, timeout=5)
                try:
                    connection.request("POST", "/mcp", json.dumps(payload),
                                       {"Authorization": "Bearer " + token, "Content-Type": "application/json"})
                    response = connection.getresponse()
                    if response.status != 200:
                        raise OSError(f"HTTP {response.status}")
                    return json.loads(response.read(1_048_576))
                finally:
                    connection.close()

            def complete(result):
                nonlocal checking
                checking = False
                if dialog.winfo_exists():
                    check_status.set(result if host == address.get() and token == self.config["token"] else "")
                    show_status()

            def worker():
                try:
                    count, elapsed = check_connection(exchange)
                    result = tr("MCP 自检通过 · {count} 条结果 · {ms} ms").format(count=count, ms=elapsed)
                except Exception as exc:
                    result = tr("MCP 自检失败 · {reason}").format(reason=str(exc) or type(exc).__name__)
                if not local:
                    result += " · " + tr("本机 HTTP 测试")
                self.app.events.put(("library", complete, result))

            Thread(target=worker, daemon=True).start()

        def local_command():
            if getattr(sys, "frozen", False):
                return [sys.executable, "--mcp-stdio"]
            return [sys.executable, str(Path(__file__).resolve().parents[1] / "windows_gui.py"), "--mcp-stdio"]

        def copy_instruction():
            if use_local_pipe():
                command, *args = local_command()
                instruction = tr(
                    "请把 GH Release Fetch 添加为当前客户端的本机 MCP。使用 stdio，服务器名 gh_release_fetch。\n"
                    "可执行文件：{command}\n启动参数：{args}\n"
                    "保留其他 MCP 设置。配置后请调用 catalog_search 查询 Superpowers，确认连接可用。"
                ).format(command=command, args=json.dumps(args, ensure_ascii=False))
            else:
                instruction = tr(
                    "请把 GH Release Fetch 添加为当前客户端的 MCP。使用 Streamable HTTP，服务器名 gh_release_fetch。\n"
                    "连接地址：{url}\n请求头：Authorization: Bearer {token}\n"
                    "保留其他 MCP 设置，勿在回复中显示令牌。配置后请调用 catalog_search 查询 Superpowers，确认连接可用。"
                ).format(url=endpoint(), token=self.config["token"])
            self.app.window.clipboard_clear()
            self.app.window.clipboard_append(instruction)
            messagebox.showinfo(tr("复制安装指令"), tr("安装指令已复制。"), parent=dialog)

        def connect():
            choice = tk.Toplevel(dialog)
            choice.title(tr("连接 AI 客户端"))
            choice.transient(dialog)
            choice.grab_set()
            frame = ttk.Frame(choice, padding=16)
            frame.pack(fill="both", expand=True)
            client = tk.StringVar(choice, value="Codex")
            ttk.Combobox(frame, textvariable=client, values=CLIENTS, state="readonly").pack(fill="x")

            def register():
                try:
                    command = local_command() if self.pipe else None
                    configure_client(client.get(), endpoint(), self.config["token"], command=command)
                except Exception:
                    # Config parse errors can include sensitive snippets.
                    messagebox.showerror(tr("连接 AI 客户端"), tr("配置失败。请检查客户端配置格式和写入权限。"),
                                         parent=choice)
                    return
                choice.destroy()
                messagebox.showinfo(tr("连接 AI 客户端"),
                                    tr("已配置 {client}。请重新打开客户端以加载 MCP。").format(client=client.get()),
                                    parent=dialog)

            ttk.Button(frame, text=tr("一键配置"), command=register).pack(anchor="e", pady=(8, 0))

        actions = ttk.Frame(panel)
        actions.pack(fill="x", pady=(4, 0))
        apply_button = ttk.Button(address_row, text=tr("应用"), command=apply)
        apply_button.pack(side="left", padx=(8, 0))
        instruction_button = ttk.Button(actions, text=tr("复制安装指令"), command=copy_instruction)
        instruction_button.pack(side="left")
        check_button = ttk.Button(actions, text=tr("MCP 自检"), command=self_check)
        check_button.pack(side="left", padx=(8, 0))
        more_button = ttk.Menubutton(actions, text=tr("更多"))
        more_menu = tk.Menu(more_button, tearoff=False)
        more_menu.add_command(label=tr("复制 Codex 配置"), command=copy)
        more_menu.add_command(label=tr("复制访问令牌"), command=copy_token)
        more_menu.add_command(label=tr("重新生成令牌"), command=lambda: apply(True))
        more_menu.add_command(label=tr("连接 AI 客户端"), command=connect)
        more_button.configure(menu=more_menu)
        more_button.pack(side="right")
        settings["lan"].trace_add("write", lambda *_: update_status(prefer_lan=True))
        for key in ("enabled", "downloads"):
            settings[key].trace_add("write", lambda *_: show_status())
        update_status(prefer_lan=True)

    def invoke(self, name, args):
        if name == "model_search":
            return models.search(args)
        if name == "model_files":
            return models.preview(args)
        if name == "github_search":
            query = args["query"].strip()
            if not 0 < len(query) <= 256:
                raise ValueError("Enter a repository search query of up to 256 characters.")
            return search_github(query, int(monotonic() // 60))
        if name in ("hardware_info", "release_versions", "release_assets", "download_space", "download_exists", "download"):
            plans.validate_options(args)
        if name == "hardware_info":
            info = hardware_info(refresh=args.get("refresh", False))
            output, _, _ = self._snapshot()
            try:
                free = disk_free(output) if output.strip() else None
            except (OSError, ValueError):
                free = None
            return dict(info, free_bytes=free)
        if name == "release_versions":
            return plans.versions(args, fetch=api)
        if name == "release_assets":
            return self._release(args)
        if name in ("download_space", "download_exists"):
            if name == "download_exists" and not args.get("url"):
                raise ValueError("Provide a public file URL.")
            if args.get("url"):
                args = dict(args, url=github_file(args["url"]))
            return plans.inspect_download(self.path.parent, self._snapshot(), args, fetch=api)
        if name == "convert_links":
            return convert_batch(args, choose_route)
        if name == "convert_link":
            value = github_file(args["url"])
            loc = model_location(value)
            if loc and not loc[3]:
                return dict(kind="model_repo", original=value, route=None, url=None,
                            provider=loc[0], model_id=loc[1], next_tool="model_files")
            target = models.model_target(value, args.get("model_route", "auto"), {})
            if target:
                return target
            url = github_file(original_url(value))
            models.public_url(url)
            if urlsplit(url).query:
                return dict(original=url, route="direct", url=url)
            route, converted = choose_route(url)
            return dict(original=args["url"], direct_url=url, route=route, url=converted)
        if name == "extract_links":
            return list(public_links(args["text"]))[:100]
        if name == "download":
            if not self.config["downloads"]:
                raise ValueError("MCP downloads are disabled.")
            selection, release = None, None
            if "repository" in args:
                if "urls" in args:
                    raise ValueError("Provide either URLs or a repository.")
                release = self._release(args)
                selection, pending = plans.select_release(args, release)
                if pending:
                    return pending
                urls = [selection["url"]]
            else:
                if any(key in args for key in ("tag", "asset_name", "remember_preference", "architecture", "package_type")):
                    raise ValueError("Release options require a repository.")
                urls = args.get("urls")
            if not isinstance(urls, list) or not 1 <= len(urls) <= 30:
                raise ValueError("Provide 1..30 exact public file URLs.")
            if not all(isinstance(url, str) for url in urls):
                raise ValueError("Expected public URL strings.")
            urls = [github_file(url) for url in urls]
            for url in urls:
                models.public_url(url)
            targets, cache = {}, {}
            for url in dict.fromkeys(urls):
                info = models.model_target(url, args.get("model_route", "auto"), cache)
                targets[info["url"] if info else url] = info
            submitted = self._gui(name, dict(urls=list(targets), platform=args.get("platform"), targets=targets,
                                             asset=selection, force_download=args.get("force_download", False)))
            if (selection and selection["eligible"] and args.get("remember_preference")
                    and submitted and submitted[0].get("id")):
                try:
                    AssetPreferences(self.path.parent).set(release["repository"], args.get("platform"),
                                                           selection, release["version"], args.get("architecture"))
                    submitted[0]["preference_saved"] = True
                except OSError:
                    submitted[0]["preference_saved"] = False
            return submitted
        return self._gui(name, args)

    def _release(self, args):
        return get_release_assets(args["repository"], profile=self.path.parent, tag=args.get("tag", ""),
                                  **{key: args.get(key) for key in plans.CRITERIA})

    def _snapshot(self):
        return self._gui("_snapshot", {})

    def _gui(self, name, args):
        result = Future()
        self.app.events.put(("mcp", result, (name, args)))
        try:
            return result.result(timeout=12)
        finally:
            result.cancel()

    def on_gui(self, name, args):
        app = self.app
        if name == "_snapshot":
            return app.output.get(), int(app.threads.get()), [
                (task["source"], task["output"]) for task in app.tasks
                if task["state"] in ("waiting", "active", "paused") and task["kind"] == "direct"]
        if name in ("catalog_categories", "catalog_search"):
            rows = [row for row in app.entries.values() if row["group"] != "custom"]
            if name == "catalog_categories":
                return sorted({(row["platform"], row["category"], row["subcategory"] or "") for row in rows})
            query = args.get("query", "").strip()
            platform = args.get("platform")
            category = args.get("category")
            paged = "page" in args or "page_size" in args
            matches = {}
            for row in rows:
                if platform and platform != row["platform"] or category and category not in (row["category"], row["subcategory"]):
                    continue
                if args.get("subcategory") and args["subcategory"] != row["subcategory"]:
                    continue
                item = row["app"]
                score = match_score(query, item) if query else 40
                if score >= 40:
                    url = resolve_open_page_url(item)
                    key = (None if item.get("open_page_only") else row["platform"], item["id"], url)
                    if key in matches:
                        platforms = matches[key][1]["platforms"]
                        if row["platform"] not in platforms:
                            platforms.append(row["platform"])
                        if score > matches[key][0]:
                            matches[key] = score, matches[key][1]
                        continue
                    matches[key] = score, dict(id=item["id"], name=item.get("简介") or item["id"],
                        platform=row["platform"], platforms=[row["platform"]], category=row["category"],
                        subcategory=row["subcategory"], repo=item.get("repo_path"), url=url)
            items = [item for _, item in sorted(matches.values(), key=lambda match: -match[0])]
            return models.paginate(items, args) if paged else items[:40]
        if name in ("catalog_refresh", "catalog_status"):
            if name == "catalog_refresh":
                app.check_catalog()
            try:
                checked = float((self.path.parent / "catalog-updates" / "checked-at").read_text(encoding="ascii"))
            except (OSError, ValueError):
                checked = None
            return {"running": app.catalog_check_running, "status": app.catalog_status.get(), "checked_at_unix": checked}
        if name == "download":
            if not self.config["downloads"]:
                raise ValueError("MCP downloads are disabled.")
            urls = args["urls"]
            if not isinstance(urls, list) or not 1 <= len(urls) <= 30:
                raise ValueError("Provide between 1 and 30 exact HTTPS file URLs.")
            platform = args.get("platform")
            if platform is not None and platform not in TOOLS[name]["inputSchema"]["properties"]["platform"]["enum"]:
                raise ValueError("Unknown platform.")
            tasks = []
            for url in dict.fromkeys(urls):
                address = models.public_url(url)
                if address.scheme != "https" or not address.hostname or address.username is not None or address.fragment:
                    raise ValueError("Provide HTTPS file URLs without credentials or fragments.")
                resource = address.path.strip("/").split("/")[2:]
                if address.hostname == "github.com" and not (
                    len(resource) >= 4 and resource[:2] == ["releases", "download"]
                    or len(resource) == 4 and resource[:3] == ["releases", "latest", "download"]
                    or len(resource) >= 2 and resource[0] in ("archive", "raw")
                ):
                    raise ValueError("Preview the GitHub release and select an attachment URL first.")
                filename = unquote(address.path.rsplit("/", 1)[-1]) or "download"
                info = args.get("targets", {}).get(url)
                task = app.make_task(filename, "direct", url, route="direct" if info else "auto", mcp=True,
                                     force_download=args.get("force_download", False))
                if asset := args.get("asset"):
                    task.update(release_asset=True, digest=asset["sha256"], asset_size=asset["size"])
                if info:
                    task.update(digest=info["sha256"], model_route=info["route"], model_size=info["size_bytes"])
                if platform:
                    task["output"] = str(Path(task["output"]) / platform)
                tasks.append(task)
            submitted = app.enqueue(tasks)
            return [{"id": t["id"], "state": t["state"]} if t.get("mcp") else {"state": "already_queued"} for t in submitted]
        task = next((t for t in app.tasks if t.get("mcp") and t["id"] == args["task_id"]), None)
        if task is None:
            raise ValueError("MCP task not found.")
        if name != "download_status" and not self.config["downloads"]:
            raise ValueError("MCP downloads are disabled.")
        if name == "download_pause":
            app.pause_rows([task])
        if name == "download_resume":
            app.resume_rows([task])
        total = task.get("total_bytes")
        downloaded = task.get("downloaded_bytes")
        return dict(id=task["id"], title=task["title"], state=task["state"], message=task["message"],
                    path=task.get("result") or task.get("reserved_target"),
                    route=task.get("model_route") or task.get("transfer_route"), downloaded_bytes=downloaded, total_bytes=total or None,
                    speed_mib_s=task.get("speed_mib_s") if task["state"] == "active" else None,
                    percent=100 if task["state"] == "done" else
                    min(100, downloaded * 100 / total) if total and downloaded is not None else None,
                    reused=task.get("reused"), space=task.get("space"), conflict=task.get("conflict"),
                    failure=task.get("transfer_error"),
                    error=task["message"] if task["state"] == "failed" or task.get("transfer_error") else None)
