"""Desktop batch conversion and public model file selection."""
from threading import Thread
import tkinter as tk
from tkinter import ttk
from urllib.parse import unquote, urlsplit

from tools import mcp_models
from tools.download_checks import format_bytes
from tools.gui_language import tr
from tools.link_batch import convert_batch
from tools.link_formats import HF_MIRROR, model_file


class LinkPicker(tk.Toplevel):
    def __init__(self, parent, converter, *, repo="", text="", mirror=True):
        super().__init__(parent)
        self.transient(parent.winfo_toplevel())
        self.converter = converter
        self.app = converter.app
        self.repo = repo
        self.rows = []
        self.loaded_text = None
        self.status = tk.StringVar(self)
        self.query = tk.StringVar(self)
        self.mirror = tk.BooleanVar(self, mirror)
        self.title(tr("模型文件") if repo else tr("批量转换"))
        self.geometry(f"{min(910, self.winfo_screenwidth()-60)}x{min(520, self.winfo_screenheight()-100)}")
        body = ttk.Frame(self, padding=10)
        body.pack(fill="both", expand=True)
        if repo:
            ttk.Label(body, text=repo, wraplength=780).pack(anchor="w")
        else:
            ttk.Label(body, text=tr("粘贴文章或多个链接，自动提取并去重（最多 100 条）")).pack(anchor="w")
            self.text = tk.Text(body, height=5, wrap="word", undo=True)
            self.text.pack(fill="x")
            self.text.insert("1.0", text)
        bar = ttk.Frame(body)
        bar.pack(fill="x", pady=6)
        if repo:
            ttk.Label(bar, text=tr("筛选文件")).pack(side="left")
            ttk.Entry(bar, textvariable=self.query).pack(side="left", fill="x", expand=True, padx=5)
            self.query.trace_add("write", lambda *_: self.render())
        else:
            ttk.Button(bar, text=tr("粘贴"), command=self.paste).pack(side="left")
        self.start = ttk.Button(bar, text=tr("刷新" if repo else "提取并转换"), command=self.load)
        self.start.pack(side="left")
        if not repo or urlsplit(repo).hostname in ("huggingface.co", HF_MIRROR):
            ttk.Checkbutton(bar, text="Hugging Face → " + HF_MIRROR, variable=self.mirror,
                            command=self.update_routes).pack(side="right")
        box = ttk.Frame(body)
        box.pack(fill="both", expand=True)
        columns = (("文件路径", 480), ("量化", 120), ("大小", 120)) if repo else (
            ("类型", 105), ("原链接", 300), ("转换结果", 410))
        table = self.table = ttk.Treeview(box, columns=("a", "b", "c"), show="headings", selectmode="extended")
        for key, (label, width) in zip(table["columns"], columns):
            table.heading(key, text=tr(label))
            table.column(key, width=width, minwidth=70)
        for side, axis, fill in (("right", "y", "y"), ("bottom", "x", "x")):
            scroll = ttk.Scrollbar(box, orient="vertical" if axis == "y" else "horizontal",
                                   command=getattr(table, axis + "view"))
            scroll.pack(side=side, fill=fill)
            table.configure(**{axis + "scrollcommand": scroll.set})
        table.pack(fill="both", expand=True)
        actions = ttk.Frame(body)
        actions.pack(fill="x", pady=(8, 3))
        buttons = [("全选", self.select_all), ("复制所选", self.copy)]
        if not repo:
            buttons.extend([("复制全部", lambda: self.copy(True)), ("查看所选", self.inspect)])
        buttons.append(("下载所选", self.download))
        for label, command in buttons:
            ttk.Button(actions, text=tr(label), command=command).pack(side="left", padx=(0, 4))
        ttk.Label(body, textvariable=self.status, wraplength=760).pack(anchor="w")
        table.bind("<Control-a>", lambda _: self.select_all())
        table.bind("<Control-c>", lambda _: self.copy())
        table.bind("<Double-1>", lambda e: self.inspect() if table.identify_row(e.y) else None)
        if repo or text:
            self.load()

    def paste(self):
        try:
            text = self.clipboard_get()
        except tk.TclError:
            self.status.set(tr("剪贴板没有文本。"))
            return
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        self.load()

    def load(self):
        if self.start.instate(["disabled"]):
            return
        self.start.state(["disabled"])
        self.rows = []
        self.render()
        self.status.set(tr("正在读取链接…"))
        text = "" if self.repo else self.text.get("1.0", "end-1c")
        choose = self.converter.batch_route()

        def work():
            try:
                if self.repo:
                    _, _, files = mcp_models.repository_files(self.repo)
                    result = dict(items=[dict(files[p], kind="model_file", direct_url=files[p]["url"])
                                         for p in sorted(files)])
                else:
                    result = convert_batch(dict(text=text), choose)
            except (ValueError, OSError, KeyError, TypeError) as exc:
                result = str(exc) if isinstance(exc, ValueError) else tr("读取失败，请重试。")
            self.app.events.put(("library", self.loaded, (text, result)))
        Thread(target=work, daemon=True).start()

    def loaded(self, response):
        if not self.winfo_exists():
            return
        self.start.state(["!disabled"])
        text, result = response
        if not self.repo and self.text.get("1.0", "end-1c") != text:
            self.status.set(tr("内容已变化，请重新转换。"))
            return
        if isinstance(result, str):
            self.status.set(result)
            return
        self.loaded_text = text
        self.rows = result["items"]
        self.skipped = result.get("skipped", 0)
        self.update_routes()

    def update_routes(self):
        for row in self.rows:
            if row["kind"] == "model_file":
                row["url"] = model_file(row["direct_url"], self.mirror.get())
                row["route"] = HF_MIRROR if urlsplit(row["url"]).hostname == HF_MIRROR else "direct"
        self.render()

    def render(self):
        table = self.table
        selected = set(table.selection())
        table.delete(*table.get_children())
        labels = {"file": "文件", "page": "GitHub 页面", "model_file": "模型文件", "model_repo": "模型仓库"}
        for i, row in enumerate(self.rows):
            if self.repo:
                if self.query.get().casefold() not in row["path"].casefold():
                    continue
                values = row["path"], row["quantization"] or "—", format_bytes(row["size_bytes"])
            else:
                values = tr(labels[row["kind"]]), row["original"], row["url"] or tr("双击选择模型文件")
            table.insert("", "end", iid=str(i), values=values)
            if str(i) in selected:
                table.selection_add(str(i))
        self.status.set(tr("共 {count} 项，跳过 {skipped} 条。可按 Ctrl 或 Shift 多选。").format(
            count=len(table.get_children()), skipped=getattr(self, "skipped", 0)))

    def select_all(self):
        self.table.selection_set(self.table.get_children())

    def selected(self, all_rows=False):
        if not self.repo and self.loaded_text != self.text.get("1.0", "end-1c"):
            self.status.set(tr("内容已变化，请重新转换。"))
            return []
        indexes = self.table.get_children() if all_rows else self.table.selection()
        return [self.rows[int(i)] for i in indexes]

    def copy(self, all_rows=False):
        links = [r["url"] for r in self.selected(all_rows) if r["url"]]
        if not links:
            self.status.set(tr("请先选择有转换结果的条目。"))
            return
        self.clipboard_clear()
        self.clipboard_append("\n".join(links))
        self.status.set(tr("已复制 {count} 条链接").format(count=len(links)))

    def inspect(self):
        rows = self.selected()
        if len(rows) != 1:
            self.status.set(tr("请只选择一项。"))
            return
        row = rows[0]
        if row["kind"] == "model_repo":
            LinkPicker(self, self.converter, repo=row["direct_url"], mirror=self.mirror.get())
        elif row["kind"] == "page":
            try:
                self.status.set(self.app.converter_download(row["direct_url"], row["route"]))
            except (ValueError, OSError) as exc:
                self.status.set(str(exc))
        else:
            self.converter.refill_history(dict(url=row.get("original", row["direct_url"]),
                                               result=row["url"], route=row["route"]))
            self.destroy()

    def download(self):
        selected = self.selected()
        tasks = []
        try:
            for row in selected:
                model = row["kind"] == "model_file"
                if not model and row["kind"] != "file":
                    continue
                source = row["url"] if model else row["direct_url"]
                filename = unquote(urlsplit(source).path.rsplit("/", 1)[-1])
                options = dict(model_route=row["route"], digest=row.get("sha256"),
                               model_size=row.get("size_bytes")) if model else dict(
                    release_asset=urlsplit(source).hostname == "github.com" and "/releases/" in source)
                tasks.append(self.app.make_task(filename, "direct", source,
                                                route="direct" if model else row["route"], **options))
            if not tasks:
                self.status.set(tr("请选择文件，仓库请双击预览。"))
                return
            self.app.enqueue(tasks)
            self.status.set(tr("已提交 {count} 个文件，跳过 {pages} 个页面。").format(
                count=len(tasks), pages=len(selected)-len(tasks)))
        except (OSError, ValueError) as exc:
            self.status.set(str(exc))
