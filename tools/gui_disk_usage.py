"""Local disk rankings and cleanup receipts. Analysis never offers deletion."""
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import tkinter as tk
from tkinter import ttk, messagebox

from tools import disk_cleanup as disk
from tools.gui_language import tr


def analysis_tabs(owner, dialog, tabs, cancel):
    def page(title, headings):
        frame = ttk.Frame(tabs)
        tabs.add(frame, text=tr(title))
        bar = ttk.Frame(frame)
        bar.pack(fill="x", padx=6, pady=6)
        hint = tk.StringVar(dialog)
        ttk.Label(frame, textvariable=hint, wraplength=980).pack(anchor="w", padx=6)
        tree = ttk.Treeview(frame, columns=list(range(len(headings))), show="headings")
        for index, (label, width) in enumerate(headings):
            tree.heading(index, text=tr(label))
            tree.column(index, width=width, stretch=index == len(headings)-1)
        scroll = ttk.Scrollbar(frame, command=tree.yview)
        scroll.pack(side="right", fill="y")
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(fill="both", expand=True, padx=6, pady=6)
        return bar, hint, tree

    def button(bar, title, fn):
        ttk.Button(bar, text=tr(title), command=fn).pack(side="left", padx=3)

    def copy(text):
        dialog.clipboard_clear()
        dialog.clipboard_append(text)

    bar, hint, tree = page("空间分析", [("类型",100),("大小 (MiB)",120),("变化 (MiB)",120),("路径",630)])
    drives = disk.fixed_drives()
    drive = ttk.Combobox(bar, state="readonly", values=[str(p) for p in drives], width=6)
    drive.pack(side="left")
    if drives:
        drive.current(0)

    def field(label, default):
        ttk.Label(bar, text=tr(label)).pack(side="left", padx=5)
        value = tk.StringVar(dialog, default)
        ttk.Entry(bar, textvariable=value, width=6).pack(side="left")
        return value

    minimum = field("至少 MiB", "100")
    days = field("修改距今至少（天）", "0")
    results = []

    def capacity(event=None):
        try:
            space = shutil.disk_usage(drive.get())
            hint.set(tr("总容量 {total:.1f} GiB · 剩余 {free:.1f} GiB · 目录与文件各前 100，仅分析").format(
                total=space.total/2**30, free=space.free/2**30))
        except OSError as exc:
            hint.set(str(exc))

    def switch_drive(event):
        tree.delete(*tree.get_children())
        results.clear()
        capacity()

    drive.bind("<<ComboboxSelected>>", switch_drive)
    capacity()

    def analyze():
        if owner.busy or not drives:
            if owner.busy:
                hint.set(tr("请等待当前任务完成或取消扫描"))
            return
        try:
            limit, age = int(minimum.get()), int(days.get())
            if not (0 <= limit <= 10**9 and 0 <= age <= 100000):
                raise ValueError
        except ValueError:
            hint.set(tr("请填写有效的非负整数"))
            return
        root = drives[drive.current()]
        drive.configure(state="disabled")
        cancel.clear()
        tree.delete(*tree.get_children())
        results.clear()
        count = [0]

        def tick():
            count[0] += 1
            if cancel.is_set():
                raise RuntimeError(tr("已取消扫描"))

        def show_progress():
            if dialog.winfo_exists() and str(drive.cget("state")) == "disabled":
                hint.set(tr("已扫描 {n:,} 项").format(n=count[0]))
                dialog.after(250, show_progress)

        def done(value, error):
            drive.configure(state="readonly")
            if error:
                hint.set(str(error))
                return
            data, skipped = value
            capacity()
            hint.set(hint.get()+ " · " + tr("跳过 {n} 项").format(n=skipped))
            for kind, path, size, diff in data:
                label = tr("目录" if kind=="directory" else "文件")
                change = "—" if diff is None else f"{diff/2**20:+,.2f}"
                tree.insert("", "end", values=(label,f"{size/2**20:,.2f}",change,path))
                results.append(f"{label} · {Path(path).name} · {size/2**20:.2f} MiB · Δ {change}")

        owner.job(lambda: disk.usage(root,limit*2**20,age,owner.report.parent,tick), done)
        show_progress()

    def menu(event):
        ident = tree.identify_row(event.y)
        if not ident:
            return
        tree.selection_set(ident)
        path = Path(tree.item(ident,"values")[-1])

        def locate():
            try:
                folder = path if path.is_dir() else path.parent
                if not disk.plain_path(folder):
                    raise OSError(tr("此文件或目录已不存在。"))
                os.startfile(str(folder))
            except OSError as exc:
                messagebox.showerror(tr("空间分析"),str(exc),parent=dialog)

        popup = tk.Menu(dialog, tearoff=False)
        popup.add_command(label=tr("打开目录"),command=locate)
        popup.add_command(label=tr("复制路径"),command=lambda:copy(str(path)))
        try:
            popup.tk_popup(event.x_root,event.y_root)
        finally:
            popup.destroy()

    tree.bind("<Button-3>",menu)
    button(bar,"开始分析",analyze)
    button(bar,"取消扫描",cancel.set)
    button(bar,"复制 AI 报告",lambda:copy(hint.get()+"\n"+"\n".join(results)))
    history_bar, summary, table = page("清理历史",[
        ("时间",160),("耗时 (s)",75),("预计 MiB",95),("删除 MiB",95),("删除项",72),
        ("跳过",70),("净变化 MiB",170),("项目",280)])
    receipts = []

    def refresh():
        table.delete(*table.get_children())
        receipts[:] = disk.history(owner.report)
        summary.set(tr("保留近 90 天回执。净变化受其他程序写入影响。"))
        for i, r in enumerate(receipts):
            delta = " / ".join(f"{k} {v/2**20:+.2f}" for k,v in r["changes"].items())
            table.insert("", "end", iid=str(i),values=(
                datetime.fromtimestamp(r["time"]).strftime("%Y-%m-%d %H:%M:%S"),r["seconds"],
                f"{r['estimated']/2**20:.2f}",f"{r['bytes']/2**20:.2f}",r["removed"],r["skipped"],
                delta or "—",", ".join(map(tr,r["items"]))))
        if receipts:
            table.selection_set("0")

    def receipt():
        if table.selection():
            copy(json.dumps(receipts[int(table.selection()[0])],ensure_ascii=False,indent=2))

    button(history_bar,"刷新",refresh)
    button(history_bar,"复制报告",receipt)
    button(history_bar,"查看磁盘清理日志",owner.open_log)
    refresh()
    return refresh
