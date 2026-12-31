"""Platform-filtered rankings with actions on the existing catalog entries."""

from threading import Thread
import tkinter as tk
from tkinter import ttk
import webbrowser
from urllib.parse import quote

from tools import catalog_rankings
from tools.app_download import is_app_downloadable
from tools.gui_copy import CopyMenu, project as copy_project, select_target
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
    recent, rising_mode, trending_mode = tr("最近更新"), tr("本周上升"), "GitHub Trending"
    mode = ttk.Combobox(header, state="readonly", values=[recent, trending_mode], width=18)
    mode.pack(side="left", padx=6)
    mode.current(0)
    period = ttk.Combobox(header, state="readonly", width=9, values=[tr(x) for x in ("今日", "本周", "本月")])
    period.current(1)
    chinese = tk.BooleanVar(window, tr("项目") == "项目")
    toggle = ttk.Checkbutton(header, text=tr("中文介绍"), variable=chinese, command=lambda: render())
    status = tk.StringVar(window, tr("正在读取榜单…"))
    ttk.Label(frame, textvariable=status, wraplength=680).pack(fill="x", pady=5)
    body = ttk.Frame(frame)
    body.pack(fill="both", expand=True)
    table = ttk.Treeview(body, columns=("repo", "intro", "released", "language", "score", "total", "state"),
                         show="headings", height=15, selectmode="browse")
    table.heading("repo", text=tr("项目"))
    table.heading("intro", text=tr("介绍"))
    table.heading("released", text=tr("发布时间"))
    table.heading("language", text=tr("语言"))
    table.heading("score", text=tr("7 天新增 Star"))
    table.heading("total", text=tr("总 Star"))
    table.heading("state", text=tr("状态"))
    table.column("total", width=85, stretch=False)
    table.column("state", width=130, stretch=False)
    table.column("repo", width=225, minwidth=130)
    table.column("intro", width=370, minwidth=130)
    table.column("released", width=105, minwidth=90, stretch=False)
    table.column("language", width=105, minwidth=90, stretch=False)
    table.column("score", width=120, minwidth=90, stretch=False)
    table.pack(side="left", fill="both", expand=True)
    scroll = ttk.Scrollbar(body, orient="vertical", command=table.yview)
    scroll.pack(side="right", fill="y")
    table.configure(yscrollcommand=scroll.set)
    detail = tk.StringVar(window)
    ttk.Label(frame, textvariable=detail, wraplength=850).pack(fill="x", pady=3)
    variant = ttk.Combobox(frame, state="readonly", width=62)
    variant.pack(fill="x", pady=6)
    actions = ttk.Frame(frame)
    actions.pack(fill="x")
    data = catalog_rankings.read_cache(profile).get("data", {})
    failed = False
    loading = False
    platform_index = scope.current()
    by_repo = {}
    variants = []

    def selected_row():
        index = variant.current()
        return variants[index] if 0 <= index < len(variants) else None

    copier = CopyMenu(table, lambda i: copy_project(table.set(i, "repo")))

    def selected_repo():
        selection = table.selection()
        return table.focus() if table.focus() in selection else (selection[0] if selection else "")

    def repo_action():
        if repo := selected_repo():
            webbrowser.open(f"https://github.com/{repo}")

    def translate():
        intro = originals.get(selected_repo())
        if intro:
            webbrowser.open("https://translate.google.com/?sl=auto&tl=zh-CN&op=translate&text=" + quote(intro))

    def popup(event):
        repo = table.identify_row(event.y)
        if not repo:
            return
        select_target(table, repo)
        select()
        menu = tk.Menu(window, tearoff=False)
        copier.populate(menu)
        for label, action in (("打开 GitHub 仓库", repo_action), ("关注项目", follow),
                              ("在线翻译介绍", translate)):
            if action != translate or originals.get(repo):
                menu.add_command(label=tr(label), command=action)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.destroy()

    def follow():
        repo = selected_repo()
        if not repo:
            return
        row = selected_row()
        config = row["app"] if row else {}
        app.library.watchlist.add(repo, row["platform"] if row else None,
                                  config.get("pinned_release_tag") or config.get("release_tag_hint") or "")

        render()

    def preview():
        if row := selected_row():
            app.preview_catalog_asset(row)

    def download():
        if row := selected_row():
            app.enqueue_rows([row], priority=True)

    originals = {}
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
        repo = selected_repo()
        for label, enabled in (("打开 GitHub 仓库", repo), ("关注项目", repo),
                               ("预览附件", downloadable and not chrome),
                               ("立即下载", downloadable or chrome)):
            buttons[label].state(["!disabled"] if enabled else ["disabled"])

    def select(_=None):
        repo = selected_repo()
        detail.set(table.set(repo, "intro") if repo else "")
        variants[:] = by_repo.get(selected_repo(), [])
        variant.configure(values=[f"{labels.get(row['platform'], row['platform'])} · "
                                  f"{row['app'].get('简介') or row['app']['id']}" for row in variants])
        if variants:
            variant.current(next((i for i, row in enumerate(variants) if is_app_downloadable(row["app"])), 0))
        else:
            variant.set("")
        update_actions()

    def render(_=None):
        nonlocal platform_index
        if str(scope.cget("state")) == "readonly":
            platform_index = max(scope.current(), 0)
        group = keys[platform_index]
        projects = data.get("projects", {})
        modes = [recent, trending_mode]
        if any("gain" in project for project in projects.values()):
            modes.insert(1, rising_mode)
        mode.configure(values=modes)
        if mode.get() not in modes:
            mode.set(recent)
        external = mode.get() == trending_mode
        scope.configure(state="disabled" if external else "readonly")
        scope.current(0 if external else platform_index)
        if external:
            period.pack(side="left", before=refresh)
            toggle.pack(side="left", padx=6, before=refresh)
        else:
            period.pack_forget()
            toggle.pack_forget()
        originals.clear()
        trending = data.get(catalog_rankings.BOARDS[period.current()], {})
        table.heading("score", text=tr("新增 Star" if external else "7 天新增 Star"))

        def badges(repo):
            return " · ".join(tr(label) for label, yes in (
                ("已收录", repo in by_repo), ("已关注", repo in app.library.watchlist.items)) if yes) or "—"

        official_rows = trending.get("rows", [])
        repos = {row["repo"].lower() for row in official_rows} if external else projects
        by_repo.clear()
        for row in app.entries.values():
            if not external and group != "all" and group != row["group"] and group != row["platform"]:
                continue
            repo = (row["app"].get("repo_path") or "").lower()
            if repo in repos:
                by_repo.setdefault(repo, []).append(row)
        field = "gain" if mode.get() == rising_mode else "released"
        selected = selected_repo()
        table.delete(*table.get_children())
        if external:
            table.configure(displaycolumns=("repo", "intro", "language", "total", "score", "state"))
            for project in official_rows:
                repo = project["repo"]
                key = repo.lower()
                originals[key] = project["intro"]
                intro = project["intro"]
                if chinese.get():
                    intro = project.get("zh") or next((r["app"]["简介"] for r in by_repo.get(key, [])
                                                       if r["app"].get("简介")), intro)
                total = f"{project['total']:,}" if "total" in project else "—"
                table.insert("", "end", iid=key, values=(
                    repo, intro or "—", "", project["language"] or "—", f"+{project['gain']:,}", total, badges(key)))
        else:
            columns = ("repo", "intro", "released")
            table.configure(displaycolumns=(*columns, "total", "score", "state") if field == "gain" else (*columns, "total", "state"))
            ranked = sorted((repo for repo in by_repo if projects[repo].get(field)),
                            key=lambda repo: (projects[repo][field], repo), reverse=True)
            for repo in ranked:
                project = projects[repo]
                intro = next((row["app"]["简介"] for row in by_repo[repo] if row["app"].get("简介")), "—")
                released = project.get("released", "")[:10] or "—"
                gain = f"{project['gain']:+d}" if field == "gain" else ""
                samples = project.get("samples")
                stars = samples[max(samples)] if isinstance(samples, dict) and samples else None
                total = f"{stars:,}" if type(stars) is int else "—"
                table.insert("", "end", iid=repo, values=(repo, " ".join(intro.split()), released, "", gain, total, badges(repo)))
        children = table.get_children()
        if children:
            table.selection_set(selected if selected in children else children[0])
        select()
        if loading:
            hint = "正在读取榜单…"
        elif failed:
            hint = "榜单刷新失败，继续显示缓存。" if children else "榜单暂不可用。"
        elif external and not children:
            hint = "GitHub Trending 暂无数据。"
        elif not children:
            hint = "当前分类暂无榜单项目。"
        else:
            hint = ""
        timestamp = trending.get("updated", "").replace("T", " ")[:16] if external else data.get("date", "")
        if external and timestamp:
            timestamp = tr("抓取时间") + " " + timestamp + " UTC"
        status.set(" · ".join(value for value in (tr(hint) if hint else "", timestamp) if value))

    def ready(result):
        nonlocal data, failed, loading
        if not window.winfo_exists():
            return
        loading = False
        refresh.configure(state="normal")
        failed = result is None
        if result is not None:
            data = result
        render()

    def worker(force):
        try:
            result = catalog_rankings.load(profile, force=force)
        except (OSError, ValueError):
            result = None
        app.events.put(("library", ready, result))

    def reload_data(force=True):
        nonlocal loading
        if loading:
            return
        loading = True
        refresh.configure(state="disabled")
        render()
        Thread(target=worker, args=(force,), daemon=True).start()

    refresh = ttk.Button(header, text=tr("刷新"), command=reload_data)
    refresh.pack(side="left")
    period.bind("<<ComboboxSelected>>", render)
    table.bind("<Button-3>", popup)
    if window.tk.call("tk", "windowingsystem") == "aqua":
        table.bind("<Button-2>", popup)
    scope.bind("<<ComboboxSelected>>", render)
    mode.bind("<<ComboboxSelected>>", render)
    variant.bind("<<ComboboxSelected>>", update_actions)
    table.bind("<<TreeviewSelect>>", select)
    table.bind("<Double-1>", lambda _: repo_action())
    reload_data(False)
