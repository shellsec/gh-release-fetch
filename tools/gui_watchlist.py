"""Local GitHub release subscriptions for the desktop client."""

import json
import webbrowser
from pathlib import Path
import time
from threading import Thread
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText
from urllib.parse import urlsplit

from tools import repository_download as github
from tools.download_engine import atomic_json
from tools.gui_copy import CopyMenu, project as copy_project, select_target
from tools.gui_language import tr


DEFAULT_INTERVAL_HOURS = 24
INTERVAL_LABELS = {
    6: "每 6 小时",
    12: "每 12 小时",
    24: "每 24 小时",
    72: "每 3 天",
    168: "每 7 天",
}
DESKTOP_PLATFORMS = ("windows", "darwin", "linux")


def latest_release(repo, channel="", prereleases=False):
    if not channel and not prereleases:
        release = github.api(f"{repo}/releases/latest")
    else:
        release = None
        for page in range(1, 4):
            batch = github.api(f"{repo}/releases?per_page=30&page={page}")
            if not isinstance(batch, list):
                raise ValueError(tr("无法读取 GitHub 发行列表。"))
            release = next((item for item in batch if not item.get("draft")
                            and (prereleases or not item.get("prerelease"))
                            and item.get("tag_name", "").startswith(channel)), None)
            if release or len(batch) < 30:
                break
    if not isinstance(release, dict) or not release.get("tag_name"):
        raise ValueError(tr("没有符合条件的发布。"))
    return release


def update_release(item, release):
    tag = release["tag_name"]
    if not item.get("tag"):
        item["seen"] = tag
    item.update(tag=tag, published=release.get("published_at") or "",
                body=release.get("body") or "", assets=release.get("assets") or [], error="")


class Watchlist:
    def __init__(self, app, tabs, profile, labels):
        self.app, self.tabs, self.labels = app, tabs, labels
        self.path = Path(profile) / "project-following.json"
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        stored = data.get("items")
        self.items = {row["repo"].casefold(): row for row in (stored if isinstance(stored, list) else [])
                      if isinstance(row, dict) and isinstance(row.get("repo"), str)}
        self.automatic = tk.BooleanVar(value=data.get("automatic") is True)
        stored_interval = data.get("interval_hours")
        self.interval_hours = (stored_interval if isinstance(stored_interval, int)
                               and stored_interval in INTERVAL_LABELS else DEFAULT_INTERVAL_HOURS)
        self.interval_choices = {tr(label): hours for hours, label in INTERVAL_LABELS.items()}
        self.interval_choice = tk.StringVar(value=tr(INTERVAL_LABELS[self.interval_hours]))
        self.busy = False
        self.frame = ttk.Frame(tabs, padding=8)
        tabs.add(self.frame, text=tr("我的关注"))
        toolbar = ttk.Frame(self.frame)
        toolbar.pack(fill="x")
        self.source = tk.StringVar()
        field = ttk.Entry(toolbar, textvariable=self.source)
        field.pack(side="left", fill="x", expand=True)
        field.bind("<Return>", lambda _: self.add_input())
        ttk.Button(toolbar, text=tr("关注项目"), command=self.add_input).pack(side="left", padx=4)
        self.check_selected_button = ttk.Button(toolbar, text=tr("检查所选"), command=self.check_selected)
        self.check_selected_button.pack(side="left")
        ttk.Button(toolbar, text=tr("检查全部"), command=self.check).pack(side="left", padx=(4, 0))
        ttk.Checkbutton(toolbar, text=tr("定期检查"), variable=self.automatic,
                        command=self.toggle_schedule).pack(side="left", padx=8)
        self.interval_picker = ttk.Combobox(toolbar, textvariable=self.interval_choice,
                                            values=list(self.interval_choices), width=12)
        self.interval_picker.pack(side="left")
        self.interval_picker.bind("<<ComboboxSelected>>", self.change_interval)
        self.update_interval_picker()
        ttk.Label(self.frame, text=tr("粘贴 GitHub 仓库地址或 owner/repo")).pack(anchor="w", pady=(4, 0))
        table_frame = ttk.Frame(self.frame)
        table_frame.pack(fill="both", expand=True, pady=5)
        self.table = ttk.Treeview(table_frame, show="headings", columns=("project", "tag", "seen", "date", "status"),
                                  height=7, selectmode="browse")
        for key, title, width in (("project", "项目", 235), ("tag", "最新版本", 150), ("seen", "上次已读版本", 150),
                                  ("date", "发布时间", 110), ("status", "检查状态", 170)):
            self.table.heading(key, text=tr(title))
            self.table.column(key, width=width)
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.table.bind("<<TreeviewSelect>>", lambda _: self.details())
        self.table.bind("<Double-1>", self.preview_clicked)
        self.copy_menu = CopyMenu(self.table, lambda i: copy_project(self.items[i]["repo"]))
        self.repository_menu = tk.Menu(self.table, tearoff=False)
        self.table.bind("<Button-3>", self.project_menu)
        if self.table.tk.call("tk", "windowingsystem") == "aqua":
            self.table.bind("<Button-2>", self.project_menu)
            self.table.bind("<Control-Button-1>", self.project_menu)
        actions = ttk.Frame(self.frame)
        actions.pack(fill="x")
        for title, action in (("标为已读", self.mark_read), ("全部标为已读", self.mark_all_read),
                              ("预览附件", self.preview), ("关注设置", self.configure),
                              ("取消关注", self.remove)):
            ttk.Button(actions, text=tr(title), command=action).pack(side="left", padx=(0, 4))
        self.summary = tk.StringVar()
        ttk.Label(actions, textvariable=self.summary).pack(side="left", padx=4)
        self.notes = ScrolledText(self.frame, height=7, wrap="word", state="disabled")
        self.notes.pack(fill="both", expand=True, pady=(5, 0))
        self.refresh()
        self.frame.after(1500, self.tick)

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            atomic_json(self.path, {"automatic": self.automatic.get(), "interval_hours": self.interval_hours,
                                    "items": list(self.items.values())})
        except OSError as exc:
            messagebox.showerror(tr("我的关注"), str(exc), parent=self.app.window)
            return False
        return True

    def toggle_schedule(self):
        if not self.save():
            self.automatic.set(not self.automatic.get())
        elif self.automatic.get():
            self.check(due_only=True)
        self.update_interval_picker()

    def update_interval_picker(self):
        self.interval_picker.configure(state="readonly" if self.automatic.get() else "disabled")

    def change_interval(self, _event=None):
        if not self.automatic.get():
            return
        previous = self.interval_hours
        self.interval_hours = self.interval_choices[self.interval_choice.get()]
        if not self.save():
            self.interval_hours = previous
            self.interval_choice.set(tr(INTERVAL_LABELS[previous]))
        else:
            self.check(due_only=True)

    def tick(self):
        if self.app.closing:
            return
        if self.automatic.get():
            self.check(due_only=True)
        self.frame.after(60_000, self.tick)

    @staticmethod
    def repo_for(data):
        for value in (data.get("repo_path"), data.get("custom_source"), data.get("source"), data.get("url"),
                      data.get("fixed_download_url"),
                      data.get("open_page_url"), data.get("releases_url")):
            if not value:
                continue
            try:
                return github.parse_repository(value)["repo"]
            except ValueError:
                continue
        return ""

    def add_input(self):
        if self.add(self.source.get()):
            self.source.set("")

    def add(self, address, platform=None, tag=""):
        try:
            repo = github.parse_repository(address)["repo"]
        except ValueError as exc:
            messagebox.showerror(tr("我的关注"), str(exc), parent=self.app.window)
            return False
        key = repo.casefold()
        if key in self.items:
            previous = self.items[key].get("platforms", [])
            if platform and platform not in previous:
                self.items[key]["platforms"] = previous + [platform]
                if not self.save():
                    self.items[key]["platforms"] = previous
                    return False
            self.refresh(key)
            self.tabs.select(self.frame)
            return True
        channel = tag.rpartition("/")[0] + "/" if "/" in tag else ""
        self.items[key] = {"repo": repo, "platforms": [platform] if platform else [], "channel": channel,
                           "prereleases": False}
        if not self.save():
            self.items.pop(key)
            return False
        self.refresh(key)
        self.tabs.select(self.frame)
        return True

    def selection(self):
        values = self.table.selection()
        return self.table.focus() if self.table.focus() in values else (values[0] if values else "")

    def refresh(self, preferred=None):
        selected = preferred or self.selection()
        self.table.delete(*self.table.get_children())
        unread = 0
        for key, item in self.items.items():
            tag, seen = item.get("tag", ""), item.get("seen", "")
            new = bool(tag and tag != seen)
            unread += new
            status = tr("检查失败") if item.get("error") else tr("有未读更新") if new else tr("已检查") if tag else tr("未检查")
            self.table.insert("", "end", iid=key, values=(item["repo"], tag, seen, item.get("published", "")[:10], status))
        label = tr("我的关注")
        self.tabs.tab(self.frame, text=f"{label} ({unread})" if unread else label)
        if selected in self.items:
            self.table.selection_set(selected)
            self.table.see(selected)
        self.details()

    def details(self):
        item = self.items.get(self.selection(), {})
        self.check_selected_button.state(["!disabled"] if item else ["disabled"])
        content = "\n\n".join(filter(None, (item.get("error"), item.get("body"))))
        self.notes.configure(state="normal")
        self.notes.delete("1.0", "end")
        self.notes.insert("1.0", content)
        self.notes.configure(state="disabled")

    def check_selected(self):
        if key := self.selection():
            self.check(selected_key=key)

    def check(self, due_only=False, selected_key=None):
        if self.busy or self.app.closing:
            return
        now = time.time()
        pending = [(key, item, dict(item)) for key, item in self.items.items()
                   if (selected_key is None or key == selected_key)
                   and (not due_only or now - item.get("checked_at", 0) >= self.interval_hours * 3600)]
        if not pending:
            return
        self.busy = True
        self.summary.set(tr("正在检查项目更新…"))

        def work():
            results = []
            for key, current, config in pending:
                if self.app.closing:
                    break
                try:
                    value = latest_release(config["repo"], config.get("channel", ""), config.get("prereleases", False))
                except (OSError, ValueError, TypeError, KeyError) as exc:
                    value = exc
                results.append((key, current, config, time.time(), value))
            self.app.events.put(("library", self.finish, results))

        Thread(target=work, daemon=True).start()

    def finish(self, results):
        self.busy = False
        for key, current, config, checked_at, result in results:
            if self.items.get(key) is not current or any(current.get(k) != config.get(k) for k in ("channel", "prereleases")):
                continue
            current["checked_at"] = checked_at
            if isinstance(result, Exception):
                current["error"] = str(result)
            else:
                update_release(current, result)
        self.save()
        self.summary.set(tr("检查结束"))
        self.refresh()

    def project_menu(self, event):
        key = self.table.identify_row(event.y)
        if not key or key not in self.items:
            return
        select_target(self.table, key)
        url = f"https://github.com/{self.items[key]['repo']}"
        menu = self.repository_menu
        menu.delete(0, "end")
        menu.add_command(label=tr("打开 GitHub 仓库"), command=lambda: webbrowser.open(url))
        self.copy_menu.populate(menu)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    def copy_project_url(self, url):
        self.table.clipboard_clear()
        self.table.clipboard_append(url)

    def mark_read(self):
        key = self.selection()
        if key:
            self.mark_items_read((key,), key)

    def mark_all_read(self):
        self.mark_items_read(self.items, self.selection())

    def mark_items_read(self, keys, selected):
        previous = {}
        for key in keys:
            item = self.items[key]
            if not item.get("tag") or item.get("seen") == item["tag"]:
                continue
            previous[key] = item.get("seen", "")
            item["seen"] = item["tag"]
        if not previous:
            return
        if not self.save():
            for key, seen in previous.items():
                self.items[key]["seen"] = seen
        self.refresh(selected)

    def configure(self):
        key = self.selection()
        if not key:
            return
        item = self.items[key]
        channel = simpledialog.askstring(tr("关注设置"), tr("发行标签前缀（留空表示不限，例如 cli/）"),
                                         initialvalue=item.get("channel", ""), parent=self.app.window)
        if channel is None:
            return
        prereleases = messagebox.askyesnocancel(tr("关注设置"), tr("包含预发布版本？"), parent=self.app.window)
        if prereleases is None:
            return
        channel = channel.strip()
        if (channel, prereleases) == (item.get("channel", ""), item.get("prereleases", False)):
            return
        old = dict(item)
        item.update(channel=channel, prereleases=prereleases, checked_at=0, tag="", seen="",
                    body="", published="", assets=[], error="")
        if not self.save():
            item.update(old)
        self.refresh(key)

    def remove(self):
        key = self.selection()
        if key and messagebox.askyesno(tr("取消关注"), self.items[key]["repo"], parent=self.app.window):
            item = self.items.pop(key)
            if not self.save():
                self.items[key] = item
            self.refresh()

    def preview_clicked(self, event):
        if iid := self.table.identify_row(event.y):
            self.table.selection_set(iid)
            self.preview()
        return "break"

    def preview(self):
        item = self.items.get(self.selection())
        if not item:
            return
        assets = self.downloadable_assets(item)
        if not assets:
            messagebox.showinfo(tr("预览附件"), tr("没有发布附件，请先检查项目更新。"), parent=self.app.window)
            return
        dialog = tk.Toplevel(self.app.window)
        dialog.title(f'{tr("预览附件")} · {item["repo"]} · {item["tag"]}')
        dialog.geometry("670x390")
        dialog.transient(self.app.window)
        heading = ttk.Frame(dialog, padding=8)
        heading.pack(fill="x")
        platforms = dict.fromkeys((*item.get("platforms", []), *DESKTOP_PLATFORMS, "repository"))
        display = {self.labels.get(key, tr("仓库") if key == "repository" else key): key for key in platforms}
        selection = tk.StringVar(value=next(iter(display)) if item.get("platforms") else next(reversed(display)))
        ttk.Label(heading, text=tr("保存到平台目录")).pack(side="left")
        ttk.Combobox(heading, textvariable=selection, values=list(display), state="readonly").pack(side="left", padx=6)
        listing = tk.Listbox(dialog, selectmode="extended")
        listing.pack(fill="both", expand=True, padx=8)
        for asset in assets:
            listing.insert("end", asset["name"])

        def enqueue():
            if not listing.curselection():
                return
            try:
                if self.enqueue_assets(assets, listing.curselection(), display[selection.get()]):
                    dialog.destroy()
            except (OSError, ValueError) as exc:
                messagebox.showerror(tr("无法加入下载队列"), str(exc), parent=dialog)

        def copy_selected():
            urls = [assets[index]["browser_download_url"] for index in listing.curselection()]
            if urls:
                self.app.copy_link("\n".join(urls))

        buttons = ttk.Frame(dialog)
        buttons.pack(pady=7)
        ttk.Button(buttons, text=tr("复制附件链接"), command=copy_selected).pack(side="left", padx=4)
        ttk.Button(buttons, text=tr("加入下载队列"), command=enqueue).pack(side="left", padx=4)
        listing.bind("<Return>", lambda _: enqueue())

    @staticmethod
    def downloadable_assets(item):
        assets = []
        for asset in item.get("assets", []):
            url = urlsplit(asset.get("browser_download_url", ""))
            if (url.scheme == "https" and url.netloc.lower() == "github.com"
                    and url.path.casefold().startswith(f'/{item["repo"]}/releases/download/'.casefold())
                    and asset.get("name")):
                assets.append(asset)
        return assets

    def enqueue_assets(self, assets, indices, platform):
        tasks = []
        for index in indices:
            asset = assets[index]
            name = github.safe_name(asset["name"])
            task = self.app.make_task(name, "direct", asset["browser_download_url"], route="auto",
                                      release_asset=True, digest=asset.get("digest"))
            task["target"] = str(Path(task["output"]) / platform / name)
            tasks.append(task)
        return self.app.enqueue(tasks)
