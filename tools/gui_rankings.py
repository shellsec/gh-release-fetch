"""Platform-filtered rankings with actions on the existing catalog entries."""

from threading import Thread
import tkinter as tk
from tkinter import ttk
import webbrowser

from tools import catalog_rankings
from tools.app_download import is_app_downloadable
from tools.gui_language import tr


def show(app, profile, labels, initial):
    existing = getattr(app, "rankings_window", None)
    if existing and existing.winfo_exists():
        existing.lift()
        return
    window = app.rankings_window = tk.Toplevel(app.window)
    window.title(tr("热门榜单"))
    window.transient(app.window)
    frame = ttk.Frame(window, padding=10)
    frame.pack(fill="both", expand=True)
    groups = {"all": tr("所有平台"), **labels}
    groups.update(app.independent)
    keys = list(groups)
    header = ttk.Frame(frame)
    header.pack(fill="x")
    scope = ttk.Combobox(header, state="readonly", values=list(groups.values()), width=20)
    scope.pack(side="left")
    scope.current(keys.index(initial) if initial in keys else 0)
    mode = ttk.Combobox(header, state="readonly", values=[tr("本周上升"), tr("最近更新")], width=16)
    mode.pack(side="left", padx=6)
    mode.current(0)
    status = tk.StringVar(window, tr("正在读取榜单…"))
    ttk.Label(frame, textvariable=status, wraplength=680).pack(fill="x", pady=5)
    body = ttk.Frame(frame)
    body.pack(fill="both", expand=True)
    table = ttk.Treeview(body, columns=("repo", "score"), show="headings", height=15, selectmode="browse")
    table.heading("repo", text=tr("项目"))
    table.column("repo", width=360)
    table.column("score", width=170)
    table.pack(side="left", fill="both", expand=True)
    scroll = ttk.Scrollbar(body, orient="vertical", command=table.yview)
    scroll.pack(side="right", fill="y")
    table.configure(yscrollcommand=scroll.set)
    variant = ttk.Combobox(frame, state="readonly", width=62)
    variant.pack(fill="x", pady=6)
    actions = ttk.Frame(frame)
    actions.pack(fill="x")
    data = catalog_rankings.read_cache(profile).get("data", {})
    failed = False
    by_repo = {}
    variants = []

    def selected_row():
        index = variant.current()
        return variants[index] if 0 <= index < len(variants) else None

    def selected_repo():
        selection = table.selection()
        return selection[0] if selection else ""

    def repo_action():
        if repo := selected_repo():
            webbrowser.open(f"https://github.com/{repo}")

    def follow():
        if row := selected_row():
            app.library.watchlist.add(selected_repo(), row["platform"],
                                      row["app"].get("pinned_release_tag") or row["app"].get("release_tag_hint") or "")

    def preview():
        if row := selected_row():
            app.preview_catalog_asset(row)

    def download():
        if row := selected_row():
            app.enqueue_rows([row], priority=True)

    buttons = {}
    for label, action in (("打开 GitHub 仓库", repo_action), ("预览附件", preview),
                          ("立即下载", download), ("关注项目", follow)):
        button = ttk.Button(actions, text=tr(label), command=action)
        button.pack(side="left", padx=(0, 4))
        buttons[label] = button

    def update_actions(_=None):
        row = selected_row()
        chrome = row and (row["chrome"] or row["group"] == "chrome")
        downloadable = row and is_app_downloadable(row["app"])
        for label, enabled in (("打开 GitHub 仓库", row), ("关注项目", row),
                               ("预览附件", downloadable and not chrome),
                               ("立即下载", downloadable or chrome)):
            buttons[label].state(["!disabled"] if enabled else ["disabled"])

    def select(_=None):
        variants[:] = by_repo.get(selected_repo(), [])
        variant.configure(values=[f"{labels.get(row['platform'], row['platform'])} · "
                                  f"{row['app'].get('简介') or row['app']['id']}" for row in variants])
        if variants:
            variant.current(next((i for i, row in enumerate(variants) if is_app_downloadable(row["app"])), 0))
        else:
            variant.set("")
        update_actions()

    def render(_=None):
        group = keys[max(scope.current(), 0)]
        projects = data.get("projects", {})
        by_repo.clear()
        for row in app.entries.values():
            if group != "all" and group != row["group"] and group != row["platform"]:
                continue
            repo = (row["app"].get("repo_path") or "").lower()
            if repo in projects:
                by_repo.setdefault(repo, []).append(row)
        rising = mode.current() == 0
        fallback = rising and not any("gain" in projects[repo] for repo in by_repo)
        field = "gain" if rising and not fallback else "released"
        table.heading("score", text=tr("7 天新增 Star" if field == "gain" else "发布时间"))
        table.delete(*table.get_children())
        ranked = sorted((repo for repo in by_repo if projects[repo].get(field)),
                        key=lambda repo: (projects[repo][field], repo), reverse=True)
        for repo in ranked:
            score = projects[repo][field]
            table.insert("", "end", iid=repo, values=(repo, f"{score:+d}" if field == "gain" else score[:10]))
        children = table.get_children()
        if children:
            table.selection_set(children[0])
        select()
        if failed:
            hint = "榜单刷新失败，继续显示缓存。" if data else "榜单暂不可用。"
        elif not data:
            hint = "正在读取榜单…"
        elif fallback:
            hint = "涨星历史不足，先显示最近更新。"
        elif not ranked:
            hint = "当前分类暂无榜单项目。"
        else:
            hint = ""
        status.set(" · ".join(value for value in (tr(hint) if hint else "", data.get("date", "")) if value))

    def ready(result):
        nonlocal data, failed
        if not window.winfo_exists():
            return
        if result is None:
            failed = True
        else:
            data = result
        render()

    def worker():
        try:
            result = catalog_rankings.load(profile)
        except (OSError, ValueError):
            result = None
        app.events.put(("library", ready, result))

    scope.bind("<<ComboboxSelected>>", render)
    mode.bind("<<ComboboxSelected>>", render)
    variant.bind("<<ComboboxSelected>>", update_actions)
    table.bind("<<TreeviewSelect>>", select)
    table.bind("<Double-1>", lambda _: repo_action())
    render()
    Thread(target=worker, daemon=True).start()
