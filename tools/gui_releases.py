"""One explicit attachment picker shared by catalog, pasted links and watches."""
from pathlib import Path
from threading import Thread
import tkinter as tk
from tkinter import messagebox, ttk

from tools.download_checks import disk_free, format_bytes, queue_peak, sha256_value
from tools.gui_language import tr
from tools.release_choices import (AssetPreferences, asset_details, recommend, release_page,
                                   target_arch, target_platform)
from tools.repository_download import safe_name


def _system_name(platform):
    return {"darwin": "macOS", "windows": "Windows", "linux": "Linux", "ios": "iOS",
            "android": "Android", "switch": "Switch"}.get(platform, platform or "—")


def queue_files(app, assets, destination, *, route="auto", target=None, template=None):
    """Enqueue the exact previewed files. Don't resolve 'latest' again in the worker."""
    if target and len(assets) > 1:
        raise ValueError(tr("选择多个附件时请清空单个文件保存路径"))
    if destination and safe_name(destination) != destination:
        raise ValueError(tr("无效的目标平台。"))
    tasks = []
    for asset in assets:
        name = safe_name(asset["name"])
        task = app.make_task(name, "direct", asset["browser_download_url"], route=route,
                             release_asset=True, digest=sha256_value(asset.get("digest")), asset_size=asset.get("size"))
        if template:
            task.update(output=template["output"], threads=template["threads"],
                        title=f"{template['title']} · {name}")
        task["target"] = str(target or Path(task["output"]) / (destination or "repository") / name)
        tasks.append(task)
    return app.enqueue(tasks)


def _table(parent, columns, multiple=False):
    box = ttk.Frame(parent)
    box.pack(fill="both", expand=True)
    table = ttk.Treeview(box, columns=[c[0] for c in columns], show="headings",
                         selectmode="extended" if multiple else "browse", height=8)
    for key, title, width in columns:
        table.heading(key, text=tr(title))
        table.column(key, width=min(width, 174), minwidth=min(width, 140), stretch=width >= 170,
                     anchor="e" if key in ("size", "count") else "w")
    scroll = ttk.Scrollbar(box, command=table.yview)
    scroll.pack(side="right", fill="y")
    table.configure(yscrollcommand=scroll.set)
    table.pack(fill="both", expand=True)
    return table


class ReleasePicker:
    def __init__(self, app, repo, submit, *, title="", platform="", destinations=None, catalog=None,
                 multiple=True, on_close=None, channel="", prereleases=False, output=None, target=None):
        self.app, self.repo, self.submit, self.on_close = app, repo, submit, on_close
        self.preferences = AssetPreferences(app.state_path.parent.parent)
        self.catalog = catalog
        self.output = output or app.output.get().strip()
        self.target = target
        self.free = None
        self.space_generation = 0
        self.channel = channel
        self.assets, self.default_url, self.tag = [], None, ""
        self.page = 1
        self.generation = 0
        self.dialog = dialog = tk.Toplevel(app.window)
        dialog.title(f'{tr("预览附件")} · {title or repo}')
        dialog.geometry("860x435")
        dialog.minsize(730, 360)
        dialog.transient(app.window)
        dialog.protocol("WM_DELETE_WINDOW", self.close)
        dialog.bind("<Escape>", lambda _: self.close())
        panel = ttk.Frame(dialog, padding=10)
        panel.pack(fill="both", expand=True)
        top = ttk.Frame(panel)
        top.pack(fill="x", pady=(0, 7))
        self.destinations = destinations
        self.platform = platform
        if destinations:
            self.folder = tk.StringVar(value=next(k for k, v in destinations.items() if v == platform))
            ttk.Label(top, text=tr("保存到平台目录")).pack(side="left")
            combo = ttk.Combobox(top, textvariable=self.folder, values=list(destinations), state="readonly", width=15)
            combo.pack(side="left", padx=(5, 10))
            combo.bind("<<ComboboxSelected>>", self.change_folder)
        self.title = tk.StringVar()
        if repo:
            self.toggle = ttk.Button(top, text=tr("历史版本"), command=self.show_history)
            self.toggle.pack(side="right")
        ttk.Label(top, textvariable=self.title).pack(side="left", fill="x", expand=True)
        self.status = tk.StringVar()
        notice = ttk.Label(panel, textvariable=self.status, wraplength=810)
        notice.pack(fill="x", pady=(0, 6))
        notice.bind("<Configure>", lambda event: notice.configure(wraplength=max(220, event.width - 6)))
        self.files = ttk.Frame(panel)
        self.files.pack(fill="both", expand=True)
        self.listing = _table(self.files, [("name", "附件文件名", 174), ("platform", "平台", 83),
                                           ("arch", "架构", 108), ("flavor", "类型", 80),
                                           ("package", "包类型", 106), ("size", "大小", 105)], multiple)
        self.space_text = tk.StringVar()
        self.capacity = ttk.Label(self.files, textvariable=self.space_text)
        self.capacity.pack(side="bottom", anchor="w", fill="x", before=self.listing.master)
        self.detail = tk.StringVar()
        detail = ttk.Label(self.files, textvariable=self.detail)
        detail.pack(side="bottom", anchor="w", fill="x", pady=(5, 0), before=self.capacity)
        detail.bind("<Configure>", lambda event: detail.configure(wraplength=max(200, event.width - 4)))
        actions = ttk.Frame(self.files)
        actions.pack(side="bottom", fill="x", pady=(8, 0), before=detail)
        self.remember = tk.BooleanVar(value=False)
        if repo:
            self.save = ttk.Checkbutton(actions, variable=self.remember, text=tr("记住此附件偏好"))
            self.save.pack(side="left")
            self.forget = ttk.Button(actions, text=tr("忘记偏好"), command=self.reset)
            self.forget.pack(side="left", padx=5)
        self.commit = ttk.Button(actions, text=tr("加入下载队列"), command=self.confirm)
        self.commit.pack(side="right")
        self.copy = ttk.Button(actions, text=tr("复制附件链接"), command=self.copy_links)
        self.copy.pack(side="right", padx=6)
        self.listing.bind("<<TreeviewSelect>>", self.selection_changed)
        self.listing.bind("<Return>", lambda _: self.confirm())
        self.listing.bind("<Double-1>", self.double_click)
        self.history = ttk.Frame(panel)
        self.prereleases = tk.BooleanVar(value=prereleases)
        bar = ttk.Frame(self.history)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Checkbutton(bar, text=tr("包含预发布版"), variable=self.prereleases,
                        command=self.show_history).pack(side="left")
        self.next = ttk.Button(bar, text=tr("下一页"), command=lambda: self.show_history(self.page + 1))
        self.next.pack(side="right")
        self.prev = ttk.Button(bar, text=tr("上一页"), command=lambda: self.show_history(self.page - 1))
        self.prev.pack(side="right", padx=6)
        self.versions = _table(self.history, [("tag", "版本标签", 215), ("published", "发布时间", 120),
                                              ("name", "标题", 285), ("type", "类型", 100), ("count", "附件数", 75)])
        self.versions.bind("<Return>", lambda _: self.use_version())
        self.versions.bind("<Double-1>", self.use_version)
        self.pick = ttk.Button(self.history, text=tr("查看该版本附件"), command=self.use_version)
        self.pick.pack(side="bottom", anchor="e", pady=(6, 0), before=self.versions.master)
        self.selection_changed()
        if on_close:
            dialog.grab_set()

    def close(self):
        self.dialog.destroy()
        if self.on_close:
            self.on_close()

    def change_folder(self, _event=None):
        self.platform = self.destinations[self.folder.get()]
        if self.files.winfo_manager():
            self.render()

    def request(self, operation, callback):
        self.generation += 1
        generation = self.generation

        def ready(value):
            if not self.dialog.winfo_exists() or generation != self.generation:
                return
            if isinstance(value, Exception):
                self.status.set(str(value))
                return
            callback(value)

        def worker():
            try:
                value = operation()
            except Exception as exc:
                value = exc
            self.app.events.put(("library", ready, value))

        Thread(target=worker, daemon=True).start()

    def load_catalog(self, operation):
        self.status.set(tr("正在读取发布附件…"))
        self.request(operation, lambda response: self.show_assets(*response))

    def show_assets(self, tag, assets, default_url=None):
        self.tag, self.assets, self.default_url = tag, assets, default_url
        self.history.pack_forget()
        self.files.pack(fill="both", expand=True)
        if self.repo:
            self.toggle.configure(text=tr("历史版本"), command=self.show_history, state="normal")
        self.render()

    def render(self):
        self.remember.set(False)
        self.listing.delete(*self.listing.get_children())
        arch = target_arch(self.platform)
        platform = target_platform(self.platform)
        self.title.set(" · ".join(filter(None, (self.tag, _system_name(platform), arch))))
        preference = self.preferences.get(self.repo, self.platform, tag=self.tag)
        index, reason = recommend(self.assets, platform=self.platform, tag=self.tag,
                                  preference=preference, default_url=self.default_url)
        if self.repo:
            self.forget.configure(state="normal" if preference else "disabled")
        messages = {"catalog": tr("已选中目录默认附件"), "preference": tr("已匹配你记住的附件偏好"),
                    "platform_arch": tr("已按平台和架构推荐，可手动更改。"),
                    "platform": tr("仅匹配到平台，请确认架构。"),
                    "manual": tr("没有唯一匹配的附件，请手动选择。")}
        self.recommended = index
        self.suggestion = messages[reason] if self.assets else tr("没有发布附件")
        self.status.set(self.suggestion)
        flavors = {"portable": tr("便携版"), "installer": tr("安装包"), "archive": tr("压缩包")}
        for i, raw in enumerate(self.assets):
            a = asset_details(raw)
            self.listing.insert("", "end", iid=str(i), values=(a["name"], _system_name(a["platform"]),
                a["architecture"] or "—", flavors.get(a["flavor"], "—"), a["package_type"] or "—",
                format_bytes(a["size"])))
        if index is not None:
            self.listing.selection_set(str(index))
            self.listing.focus(str(index))
            self.listing.see(str(index))
        self.free = None
        self.selection_changed()
        self.check_capacity()

    def check_capacity(self):
        self.space_generation += 1
        generation = self.space_generation
        if not self.output and not self.target:
            return
        folder = Path(self.target).parent if self.target else Path(self.output) / (self.platform or "repository")

        def ready(free):
            if self.dialog.winfo_exists() and generation == self.space_generation and self.files.winfo_manager():
                self.free = free
                self.selection_changed()

        def work():
            try:
                free = disk_free(folder)
            except (OSError, ValueError):
                free = None
            self.app.events.put(("library", ready, free))

        Thread(target=work, daemon=True).start()

    def selection_changed(self, _event=None):
        chosen = [self.assets[int(key)] for key in self.listing.selection()]
        state = "normal" if chosen else "disabled"
        self.copy.configure(state=state)
        self.commit.configure(state=state)
        if self.repo:
            enabled = (len(chosen) == 1 and asset_details(chosen[0])["eligible"]
                       and recommend(chosen, platform=self.platform, default_url=chosen[0]["browser_download_url"])[0] == 0)
            self.save.configure(state="normal" if enabled else "disabled")
            if not enabled:
                self.remember.set(False)
        peak = queue_peak([a.get("size") for a in chosen], int(self.app.threads.get())) if chosen else None
        if self.free is not None and peak is not None:
            low = peak > self.free
            self.capacity.configure(foreground="#ad4515" if low else "")
            self.space_text.set(tr("预计峰值 {need} · 当前可用 {free}").format(
                need=format_bytes(peak), free=format_bytes(self.free)) +
                (" · " + tr("空间可能不足") if low else ""))
        else:
            self.space_text.set("")
        if self.files.winfo_manager() and hasattr(self, "suggestion"):
            self.status.set(self.suggestion if not chosen or self.listing.selection() == (str(self.recommended),)
                            else tr("已手动选择，请确认平台和架构。"))
        if len(chosen) == 1:
            self.detail.set(chosen[0]["name"])
        elif chosen:
            sizes = [a.get("size") for a in chosen]
            self.detail.set(tr("已选 {count} 个附件 · {size}").format(
                count=len(chosen), size=format_bytes(sum(sizes)) if None not in sizes else tr("大小未知")))
        else:
            self.detail.set(tr("按 Ctrl 或 Shift 选择多个附件") if self.listing.cget("selectmode") == "extended" else "")

    def reset(self):
        try:
            self.preferences.set(self.repo, self.platform, tag=self.tag)
            self.render()
        except OSError as exc:
            messagebox.showerror(tr("操作失败"), str(exc), parent=self.dialog)

    def double_click(self, event):
        key = self.listing.identify_row(event.y)
        if key:
            self.listing.selection_set(key)
            self.confirm()
        return "break"

    def copy_links(self):
        urls = [self.assets[int(i)]["browser_download_url"] for i in self.listing.selection()]
        if urls:
            self.app.copy_link("\n".join(urls))

    def confirm(self):
        selected = [self.assets[int(i)] for i in self.listing.selection()]
        try:
            if not selected or not self.submit(self.tag, selected, self.platform):
                return
        except (OSError, ValueError) as exc:
            messagebox.showerror(tr("无法加入下载队列"), str(exc), parent=self.dialog)
            return
        if self.repo and self.remember.get() and len(selected) == 1:
            try:
                self.preferences.set(self.repo, self.platform, selected[0], self.tag)
            except OSError as exc:
                messagebox.showwarning(tr("未能保存偏好"), str(exc), parent=self.dialog)
        self.close()

    def show_history(self, page=1):
        self.files.pack_forget()
        self.history.pack(fill="both", expand=True)
        self.toggle.configure(text=tr("返回附件") if self.tag else tr("刷新"),
                              command=self.back if self.tag else lambda: self.show_history(self.page))
        self.page = max(1, page)
        self.versions.delete(*self.versions.get_children())
        self.prev.configure(state="normal" if self.page > 1 else "disabled")
        self.next.configure(state="disabled")
        self.pick.configure(state="disabled")
        self.title.set(tr("历史版本 · 第 {page} 页").format(page=self.page))
        self.status.set(tr("正在读取发布版本…"))
        include = self.prereleases.get()
        self.request(lambda: release_page(self.repo, page, prereleases=include, channel=self.channel),
                     self.render_history)

    def back(self):
        self.generation += 1
        self.show_assets(self.tag, self.assets, self.default_url)

    def render_history(self, result):
        self.releases, more = result
        self.next.configure(state="normal" if more else "disabled")
        self.pick.configure(state="normal" if self.releases else "disabled")
        if self.releases:
            self.status.set(tr("选择一个版本查看附件，双击不会直接下载。"))
        elif self.prereleases.get():
            self.status.set(tr("本页没有符合条件的版本。"))
        else:
            self.status.set(tr("本页没有匹配的正式版，可勾选「包含预发布版」或查看其他页。"))
        if self.channel:
            self.status.set(self.status.get() + " · " + self.channel)
        for i, item in enumerate(self.releases):
            self.versions.insert("", "end", iid=str(i), values=(item["tag_name"],
                (item.get("published_at") or "")[:10], item.get("name") or "—",
                tr("预发布版") if item.get("prerelease") else tr("正式版"), len(item.get("assets") or [])))

    def use_version(self, event=None):
        selection = self.versions.selection()
        key = self.versions.identify_row(event.y) if event else selection[0] if selection else ""
        if not key:
            return
        release = self.releases[int(key)]
        assets = [a for a in release.get("assets") or [] if a.get("name") and a.get("browser_download_url")]
        if not assets:
            self.status.set(tr("该版本没有附件，请选择其他版本。"))
            return
        default = None
        if self.catalog:
            from auto_update import asset_targets_app
            defaults = [a for a in assets if asset_targets_app(a["name"], a["browser_download_url"], self.catalog)]
            if len(defaults) == 1:
                default = defaults[0]["browser_download_url"]
        self.show_assets(release["tag_name"], assets, default)
        return "break"
