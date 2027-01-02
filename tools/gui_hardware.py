"""Local hardware and links into the active catalog, loaded only on request."""
from threading import Thread
import tkinter as tk
from tkinter import ttk

from tools.app_download import is_app_downloadable
from tools.device_info import hardware_info
from tools.download_checks import disk_free, format_bytes
from tools.gui_language import tr


def suggestions(entries, info):
    rows = tuple(row for row in entries if row["group"] != "custom")
    for group, keys in info["catalog_hints"].items():
        for key in keys:
            row = next((r for r in rows if r["platform"] == info["platform"]
                        and key.casefold() in (r["app"]["id"].casefold(),
                                               (r["app"].get("repo_path") or "").casefold())), None)
            if row:
                yield group, row


def describe(info, free):
    unknown = tr("未知")
    lines = [
        (tr("系统"), f"{info['os']} {info['os_version']} · {info['architecture']}"),
        ("CPU", f"{info['cpu'] or unknown} · " + tr("{count} 个逻辑处理器").format(count=info["logical_cpus"] or "—")),
        (tr("物理内存"), format_bytes(info["memory_bytes"]) if info["memory_bytes"] else unknown),
    ]
    for index, gpu in enumerate(info["gpus"], 1):
        memory = (tr("统一内存，与系统共享") if gpu["unified_memory"] else
                  tr("专用显存 {size}").format(size=format_bytes(gpu["vram_bytes"]) if gpu["vram_bytes"] else unknown))
        lines.append((f"GPU {index}", f"{gpu['name']} · {memory}"))
    if not info["gpus"]:
        lines.append(("GPU", tr("未检测到可识别的显卡")))
    lines.append((tr("下载盘可用空间"), format_bytes(free) if free is not None else unknown))
    return lines


def show_hardware(app):
    dialog = tk.Toplevel(app.window)
    dialog.title(tr("本机硬件与模型选型"))
    dialog.transient(app.window)
    dialog.geometry("740x505")
    dialog.minsize(590, 420)
    panel = ttk.Frame(dialog, padding=12)
    panel.pack(fill="both", expand=True)
    top = ttk.Frame(panel)
    top.pack(fill="x")
    status = tk.StringVar()
    ttk.Label(top, textvariable=status).pack(side="left")
    refresh = ttk.Button(top, text=tr("重新检测"))
    refresh.pack(side="right")
    specs = ttk.Treeview(panel, columns=("value",), show="tree", height=7, selectmode="none")
    specs.column("#0", width=160, stretch=False)
    specs.column("value", minwidth=260)
    specs.pack(fill="x", pady=8)
    ttk.Label(panel, text=tr("相关工具与模型选型")).pack(anchor="w")
    notice = ttk.Label(panel, text=tr("按单卡显存保守推荐，不合并多卡。实际需求还取决于量化、上下文和运行环境。"),
                       wraplength=685)
    notice.pack(fill="x", pady=(3, 8))
    notice.bind("<Configure>", lambda event: notice.configure(wraplength=max(240, event.width - 6)))
    listing = ttk.Treeview(panel, columns=("resource",), show="tree", height=5, selectmode="browse")
    listing.column("#0", width=126, stretch=False)
    listing.pack(fill="both", expand=True)
    actions = ttk.Frame(panel)
    actions.pack(side="bottom", fill="x", pady=(8, 0), before=specs)
    rows = {}

    def select(event=None):
        row = rows.get(listing.focus())
        preview.configure(state="normal" if row and is_app_downloadable(row["app"]) else "disabled")
        visit.configure(state="normal" if row and row.get("url") else "disabled")

    def open_page(event=None):
        key = listing.identify_row(event.y) if event else listing.focus()
        if key in rows:
            app.open_rows([rows[key]])

    def ready(result):
        if not dialog.winfo_exists():
            return
        refresh.configure(state="normal")
        if isinstance(result, Exception):
            status.set(str(result))
            return
        info, free = result
        status.set(tr("本机信息 · 仅在本地检测"))
        specs.delete(*specs.get_children())
        for name, value in describe(info, free):
            specs.insert("", "end", text=name, values=(value,))
        listing.delete(*listing.get_children())
        rows.clear()
        for group, row in suggestions(app.entries.values(), info):
            title = row["app"].get("简介") or row["app"]["id"]
            key = listing.insert("", "end", text=tr("推理工具") if group == "software" else tr("模型选型"),
                                 values=(title,))
            rows[key] = row
        if rows:
            first = next(iter(rows))
            listing.focus(first)
            listing.selection_set(first)
        else:
            status.set(tr("未在当前清单找到相关入口，可先在线更新清单。"))
        select()

    def load(force):
        folder = app.output.get().strip()
        status.set(tr("正在检测本机硬件…"))
        refresh.configure(state="disabled")

        def worker():
            try:
                try:
                    free = disk_free(folder) if folder else None
                except (OSError, ValueError):
                    free = None
                result = hardware_info(refresh=force), free
            except Exception as exc:
                result = exc
            app.events.put(("library", ready, result))

        Thread(target=worker, daemon=True).start()

    refresh.configure(command=lambda: load(True))
    visit = ttk.Button(actions, text=tr("打开项目页面"), command=open_page, state="disabled")
    visit.pack(side="left")
    preview = ttk.Button(actions, text=tr("预览附件"), command=lambda: app.preview_catalog_asset(rows[listing.focus()]),
                         state="disabled")
    preview.pack(side="left", padx=6)
    ttk.Button(actions, text=tr("关闭"), command=dialog.destroy).pack(side="right")
    listing.bind("<<TreeviewSelect>>", select)
    listing.bind("<Double-1>", open_page)
    dialog.bind("<Escape>", lambda _: dialog.destroy())
    load(False)
    return dialog
