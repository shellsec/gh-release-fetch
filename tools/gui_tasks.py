"""Task dispatch for the Windows download queue."""
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import sys
from urllib.parse import unquote, urlsplit
import webbrowser

import auto_update
from tools import chrome_store, repository_download as repository
from tools.download_checks import FileCheck, sha256_value
from tools.release_choices import PACKAGE_TYPES, get_release, latest_matching_asset
from tools.download_engine import RouteHistory, available_target, check_pause, download, download_url


def extract_links(text, *, preserve_urls=False):
    """Extract download inputs from prose in their first-seen order."""
    text = re.sub(r"\\([:/])", r"\1", text)
    if preserve_urls:
        # Markdown often repeats the URL as the visible link label.
        text = re.sub(r"\[[^\[\]\n]*\]\(\s*(?=https?://)", " ", text, flags=re.I)
        text = re.sub(r"[,;](?=https?://)", " ", text, flags=re.I)
        text = re.sub(r"(?<![\w./@])(?=(?:github\.com|huggingface\.co|(?:www\.)?modelscope\.cn)/)", "https://", text, flags=re.I)
    pattern = r"""https?://[^\s<>"'`，。；：！？、（）【】《》]+|(?<![\w/])catalog:[a-z_]+/[^\s<>"'`，。；：！？、（）【】《》]+"""
    if preserve_urls:
        pattern = pattern.replace("，", "“”‘’「」|，")
    found = {}
    for match in re.finditer(pattern, text, re.IGNORECASE):
        value = match[0].rstrip(".,;!?]}")
        extra = value.count(")") - value.count("(")
        if extra > 0 and value.endswith(")"):
            value = value[:max(len(value.rstrip(")")), len(value)-extra)]
        try:
            address = urlsplit(value)
            if address.scheme in ("http", "https") and (not address.hostname or address.username):
                continue
            if preserve_urls:
                found.setdefault(value, value)
                continue
            if address.hostname == "github.com" and address.scheme == "https":
                parts = address.path.strip("/").split("/")
                if len(parts) >= 2 and (len(parts) == 2 or parts[2] in ("blob", "issues", "pull", "wiki", "releases")):
                    root = f"https://github.com/{parts[0]}/{parts[1].removesuffix('.git')}"
                    repository.parse_repository(root)
                    if len(parts) < 4 or parts[2] != "releases":
                        value = root
                key = value.casefold() if value.count("/") == 4 else value
            else:
                chrome = chrome_store.extension_id(value)
                if chrome:
                    value = chrome_store.store_url(chrome)
                key = value
        except ValueError:
            continue
        found.setdefault(key, value)
    if not found and not preserve_urls:
        for value in text.split():
            if chrome_store.EXTENSION_ID.fullmatch(value) or re.fullmatch(r"[\w.-]+/[\w.-]+", value, re.ASCII):
                found.setdefault(value, value)
    return list(found.values())


def catalog_assets(app, platform):
    """Return the catalog default and selectable files without downloading them."""
    repo = app.get("repo_path")
    special = (app.get("fixed_download_url") or auto_update.uses_github_pages_manifest(app)
               or auto_update.uses_go_dev_json(app) or auto_update.uses_docker_desktop(app))
    if repo and not special:
        tag = auto_update.pinned_release_tag(app)
        version, files = get_release(repo, tag)
        defaults = [a for a in files if auto_update.asset_targets_app(a["name"], a["browser_download_url"], app)]
        extensions = tuple("." + extension for extension in PACKAGE_TYPES)
        choices = [a for a in files if a in defaults or a["name"].lower().endswith(extensions)]
        return version, choices, defaults[0]["browser_download_url"] if len(defaults) == 1 else None
    with TemporaryDirectory() as folder:
        version, url = auto_update.check_latest_version(app, str(Path(folder) / "release.html"), platform_key=platform)
    if not url:
        return version, [], None
    name = unquote(urlsplit(url).path.rsplit("/", 1)[-1])
    return version, [{"name": name, "browser_download_url": url}], url


def execute(task, root, report, cancelled, resolved=lambda _: None, save_target=lambda _: None,
            on_status=None):
    check_pause(cancelled)
    output = Path(task["output"])
    threads = task["threads"]
    transfer = dict(report=report, cancelled=cancelled, on_status=on_status)
    history = RouteHistory(root / "catalog_downloads" / "route-history.json")
    kind = task["kind"]
    replay = kind == "release-latest"
    if replay:
        asset = latest_matching_asset(task["source"])
        target = task.get("target") or str(output / "repository" / repository.safe_name(asset["name"]))
        task = dict(task, source=asset["browser_download_url"], target=target, extract=False,
                    asset_size=asset.get("size"), digest=sha256_value(asset.get("digest")))
        kind = "direct"
    guard = FileCheck(root, force=task.get("force_download"), extract=task.get("extract") and kind in ("source", "direct"),
                      size=task.get("asset_size") or task.get("model_size"))
    if kind not in ("crx", "page", "git"):
        transfer["guard"] = guard

    def destination(path):
        guard.requested = Path(path)
        previous = task.get("reserved_target")
        candidate = Path(previous) if previous else Path(path)
        if not previous or candidate.exists() or (guard.extract and candidate.with_suffix("").exists()):
            candidate = available_target(guard.requested, extract=guard.extract)
        if candidate != guard.requested and on_status:
            on_status("conflict", candidate.name)
        save_target(str(candidate))
        return candidate

    if kind == "direct":
        if task.get("digest"):
            transfer["digest"] = task["digest"]
        if task.get("model_size") is not None:
            def verify_size(path):
                if path.stat().st_size != task["model_size"]:
                    raise ValueError("模型文件大小与官方元数据不一致")
            transfer["validator"] = verify_size
        url = task["source"]
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None:
            raise ValueError("请输入 HTTP(S) 文件地址")
        filename = repository.safe_name(unquote(parsed.path.rsplit("/", 1)[-1]) or "download")
        target = destination(task.get("target") or output / filename)
        # A pasted release URL has no metadata. Look up the public digest only
        # when we have a local candidate. API limits must not block direct links.
        if (not transfer.get("digest") and not guard.force and parsed.netloc.lower() == "github.com"
                and "/releases/" in parsed.path and not parsed.query and not parsed.fragment
                and guard.has_candidate()):
            try:
                if repository.parse_repository(url)["asset"]:
                    _, matches = get_release(url)
                    if len(matches) == 1 and (sha := sha256_value(matches[0].get("digest"))):
                        transfer["digest"] = sha
                        guard.size = matches[0].get("size")
            except (OSError, ValueError, RuntimeError):
                pass
        if parsed.scheme == "https" and not parsed.query and parsed.netloc.lower() in (
            "github.com", "codeload.github.com", "raw.githubusercontent.com"
        ):
            result = download(url, target, route=task.get("route", "auto"), threads=threads, history=history, **transfer)
        else:
            if on_status:
                on_status("route", "direct")
            result = download_url(url, target, threads=threads, **transfer)
        if replay:
            resolved(url)
        return repository.extract_zip(result) if task.get("extract") else result
    if kind == "page":
        if not webbrowser.open(task["source"]):
            raise OSError("无法启动默认浏览器")
        return None
    if kind == "crx":
        target = Path(task["target"]) if task.get("target") else (output / "chrome" if task.get("catalog") else output) / (task["source"] + ".crx")
        if target.is_file():
            try:
                chrome_store.validate_crx(target)
            except (OSError, ValueError):
                pass
            else:
                return target
        target = destination(target)
        return chrome_store.download_crx(task["source"], target, threads=threads, **transfer)
    if kind == "catalog":
        platform = task["platform"]
        directory = task["directory"]
        # Queued tasks retain the snapshot selected when they were added.
        source = task.get("catalog_root") or (root if directory == "apps-custom" else getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
        cfg = auto_update.load_config(apps_dir=str(Path(source) / directory), only_platforms=[platform])
        apps = auto_update.select_apps(cfg, [task["source"]], platform)
        if len(apps) != 1:
            raise ValueError("目录中找不到该条目")
        cfg = dict(cfg, download_subdir_by_platform=True)
        selected = task.get("catalog_asset")
        return auto_update.update_one(
            apps[0], str(output), verify=auto_update.resolve_tls_verify(cfg, False),
            platform_key=platform, cfg=cfg, download_only=True,
            transfer=dict(transfer, threads=threads, resolved=resolved, destination=destination, history=history),
            selected_asset=selected,
        )
    source = task["source"]
    return repository.run(
        source=source, kind=kind, ref=task.get("ref", ""),
        output=task.get("target"), route=task.get("route", "auto"), threads=threads,
        shallow=task.get("shallow", False), submodules=task.get("submodules", False),
        lfs=task.get("lfs", False), extract=task.get("extract", False),
        interactive=False, base_dir=root, transfer=dict(transfer, resolved=resolved, destination=destination, history=history),
        download_dir=output / "repository",
    )
