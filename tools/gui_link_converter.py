"""Manual GitHub and Hugging Face link conversion and local QR generation."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from urllib.parse import unquote, urljoin, urlsplit
import webbrowser

import requests

from tools.download_engine import HEADERS, ROUTES
from tools.gui_language import tr
from tools.gui_link_history import LinkHistory


GITHUB_HOSTS = {
    "github.com", "raw.githubusercontent.com", "gist.github.com",
    "gist.githubusercontent.com", "codeload.github.com",
    "release-assets.githubusercontent.com", "objects.githubusercontent.com",
}


HF_MIRROR = "hf-mirror.com"
HF_HOSTS = {"huggingface.co", HF_MIRROR}


def model_file(value, mirror=True, *, allow_page=False):
    """Return a public model file URL, never forward credentials or model pages."""
    raw = value.strip()
    parsed = urlsplit(raw)
    if parsed.hostname not in HF_HOSTS:
        return None
    if (parsed.scheme != "https" or parsed.netloc.lower() != parsed.hostname
            or parsed.query not in ("", "download=true", "download=1")
            or parsed.fragment or len(raw) > 8192
            or any(c.isspace() or ord(c) < 32 for c in raw)):
        raise ValueError(tr("仅支持公开模型文件，请移除签名、令牌和额外参数。"))
    parts = parsed.path.split("/")[1:]
    if len(parts) < 5 or parts[2] not in ("blob", "resolve"):
        if allow_page:
            return ""
        raise ValueError(tr("请在模型的 Files 页面选择具体文件，原链接可直接打开。"))
    for part in parts:
        decoded = unquote(part)
        if (decoded in ("", ".", "..") or any(c in decoded for c in "/\\?#")
                or any(ord(c) < 32 for c in decoded)):
            raise ValueError(tr("模型文件路径无效。"))
    parts[2] = "resolve"
    host = HF_MIRROR if mirror else "huggingface.co"
    return parsed._replace(netloc=host, path="/" + "/".join(parts)).geturl()


def original_url(value):
    url = value.strip()
    for _, prefix in ROUTES:
        if prefix and url.startswith(prefix):
            url = url[len(prefix):]
            break
    if not url or len(url) > 8192 or any(c.isspace() or ord(c) < 32 for c in url) or "\\" in url:
        raise ValueError(tr("请输入 GitHub HTTPS 链接或 Hugging Face 模型文件链接。"))
    try:
        address = urlsplit(url)
        valid = (address.scheme == "https" and address.hostname in GITHUB_HOSTS
                 and address.username is None and address.port in (None, 443))
    except ValueError:
        valid = False
    if not valid:
        raise ValueError(tr("请输入 GitHub HTTPS 链接或 Hugging Face 模型文件链接。"))
    return url


def direct_only(url):
    # Queries can carry access tokens or signed credentials.
    return bool(urlsplit(url).query) or urlsplit(url).hostname in {
        "release-assets.githubusercontent.com", "objects.githubusercontent.com",
    }


def test_route(target, url):
    """A link can be an HTML repository page or an actual downloadable file."""
    origin = urlsplit(url)
    is_page = origin.hostname in {"github.com", "gist.github.com"} and not any(
        segment in origin.path for segment in ("/releases/download/", "/archive/", "/raw/")
    )
    allowed = GITHUB_HOSTS | {urlsplit(target).hostname}
    start = time.monotonic()
    try:
        for _ in range(4):
            with requests.get(target, headers={**HEADERS, "Range": "bytes=0-65535"},
                              stream=True, timeout=(3, 3), allow_redirects=False) as response:
                if response.is_redirect:
                    target = urljoin(target, response.headers["Location"])
                    address = urlsplit(target)
                    if (address.scheme != "https" or address.hostname not in allowed
                            or address.username is not None or address.port not in (None, 443)):
                        return 0
                    continue
                if not 200 <= response.status_code < 300:
                    return 0
                html = "text/html" in response.headers.get("Content-Type", "").lower()
                deadline = time.monotonic() + 3
                sample = bytearray()
                for chunk in response.iter_content(4096):
                    sample.extend(chunk)
                    if len(sample) >= 65536 or time.monotonic() > deadline:
                        break
                if html:
                    if not is_page or not any(marker in sample for marker in (
                        b"github.githubassets.com", b'name="octolytics-', b'gist.github.com/assets/',
                    )):
                        return 0
                return len(sample) / max(time.monotonic() - start, 0.001)
    except (requests.RequestException, ValueError):
        pass
    return 0


def choose_route(url, probe=test_route):
    proxies = [(name, prefix + url) for name, prefix in ROUTES if prefix]
    with ThreadPoolExecutor(max_workers=4) as pool:
        speeds = list(pool.map(lambda item: probe(item[1], url), proxies))
    speed, route = max(zip(speeds, proxies), key=lambda item: item[0])
    return route if speed > 0 else ("direct", url)


class LinkConverter(ttk.LabelFrame):
    def __init__(self, parent, app, profile):
        super().__init__(parent, text=tr("加速链接转换"), padding=8)
        self.app = app
        self.history = LinkHistory(profile, "converted.json", "转换历史")
        self.refilling = False
        self.input = tk.StringVar(self)
        self.original = tk.StringVar(self)
        self.result = tk.StringVar(self)
        self.status = tk.StringVar(self)
        self.auto = tr("自动选线")
        self.direct = tr("GitHub 直连")
        self.route = tk.StringVar(self, self.auto)
        self.timer = None
        self.generation = 0
        self.running = False
        self.pending = None
        self.copy_request = None

        ttk.Label(self, text=tr("原链接")).grid(row=0, column=0, sticky="w")
        paste_bar = ttk.Frame(self)
        paste_bar.grid(row=0, column=1, sticky="e")
        ttk.Button(paste_bar, text=tr("粘贴"), command=self.paste).pack(side="left")
        ttk.Button(paste_bar, text=tr("粘贴并复制加速链接"),
                   command=lambda: self.paste(copy=True)).pack(side="left", padx=(4, 0))
        ttk.Button(paste_bar, text=tr("转换历史"),
                   command=lambda: self.history.show(self, self.refill_history)).pack(side="left", padx=(4, 0))
        self.input_box = ttk.Entry(self, textvariable=self.input, width=66)
        self.input_box.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(2, 4))
        self.link_actions(2, self.original)
        ttk.Label(self, text=tr("加速线路")).grid(row=3, column=0, sticky="w", pady=(7, 0))
        self.github_routes = (self.auto, self.direct, *(name for name, prefix in ROUTES if prefix))
        self.route_box = ttk.Combobox(self, textvariable=self.route, state="readonly", width=19,
                                      values=self.github_routes)
        self.route_box.grid(row=3, column=1, sticky="e", pady=(7, 0))
        ttk.Label(self, textvariable=self.status, wraplength=460).grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(3, 0))
        ttk.Label(self, text=tr("转换结果")).grid(row=5, column=0, sticky="w", pady=(5, 0))
        ttk.Entry(self, textvariable=self.result, state="readonly", width=66).grid(
            row=6, column=0, columnspan=2, sticky="ew", pady=(2, 4))
        self.link_actions(7, self.result)
        self.input.trace_add("write", self.changed)
        self.route.trace_add("write", self.changed)
        self.input_box.bind("<Return>", lambda _: self.convert_now())
        if self.register_drop():
            self.status.set(tr("可拖入 GitHub 链接或 Hugging Face 公开模型文件"))

    def register_drop(self):
        if os.name != "nt":
            return False
        try:
            from tkinterdnd2 import DND_TEXT, TkinterDnD

            TkinterDnD._require(self.winfo_toplevel())
            self.input_box.drop_target_register("DND_URL", DND_TEXT)
            self.input_box.dnd_bind("<<Drop>>", self.drop_link)
        except (ImportError, RuntimeError, tk.TclError):
            return False
        return True

    def drop_link(self, event):
        # The browser URL format can include a title after the first line.
        value = event.data.rstrip("\0").strip()
        candidate = value.splitlines()[0] if value else ""
        try:
            url = candidate if model_file(candidate, allow_page=True) is not None else original_url(candidate)
        except ValueError as exc:
            self.status.set(str(exc))
            return "refuse_drop"
        self.input.set(url)
        self.convert_now()
        return "copy"

    def link_actions(self, row, source):
        bar = ttk.Frame(self)
        bar.grid(row=row, column=0, sticky="w")
        ttk.Button(bar, text=tr("打开"), width=7, command=lambda: self.act(source, False)).pack(side="left")
        ttk.Button(bar, text=tr("复制"), width=7, command=lambda: self.act(source, True)).pack(side="left", padx=(4, 0))
        if source is self.result:
            ttk.Button(bar, text=tr("下载"), width=7, command=self.download_link).pack(side="left", padx=(4, 0))
        accelerated = source is self.result
        qr_button = ttk.Button(
            self, text=tr("加速链接转二维码" if accelerated else "转二维码"),
            command=lambda: self.show_qr(source),
        )
        qr_button.grid(row=row, column=1, sticky="e", padx=(4, 0))
        if accelerated:
            def update_qr_button(*_):
                qr_button.state(["!disabled"] if source.get() else ["disabled"])

            source.trace_add("write", update_qr_button)
            update_qr_button()

    def download_link(self):
        try:
            target = model_file(self.input.get(), self.route.get() != "huggingface.co")
            if target:
                filename = unquote(urlsplit(target).path.rsplit("/", 1)[-1])
                self.app.enqueue([self.app.make_task(filename, "direct", target, route="direct")])
                self.status.set(tr("已加入下载队列"))
                return
            url = original_url(self.input.get())
            selected = self.route.get()
            route = "auto" if selected == self.auto else "direct" if selected == self.direct else selected
            if selected == self.auto and self.result.get():
                route = next((name for name, prefix in ROUTES if prefix and self.result.get() == prefix + url),
                             "direct")
            self.status.set(self.app.converter_download(url, "direct" if direct_only(url) else route))
        except (OSError, ValueError) as exc:
            self.status.set(str(exc))

    def paste(self, *, copy=False):
        try:
            value = self.clipboard_get()
        except tk.TclError:
            self.status.set(tr("剪贴板没有文本。"))
            return
        self.input.set(value.strip())
        if copy:
            self.copy_request = value
        self.convert_now()

    def changed(self, *_):
        if self.refilling:
            return
        self.generation += 1
        self.pending = None
        self.copy_request = None
        self.result.set("")
        self.original.set("")
        self.status.set("")
        if self.timer:
            self.after_cancel(self.timer)
        self.timer = self.after(300, self.convert_now)

    def configure_routes(self, is_model):
        values = (HF_MIRROR, "huggingface.co") if is_model else self.github_routes
        self.route_box.configure(values=values)
        if self.route.get() not in values:
            previous = self.refilling
            self.refilling = True
            try:
                self.route.set(values[0])
            finally:
                self.refilling = previous

    def refill_history(self, row):
        self.generation += 1
        self.pending = None
        self.copy_request = None
        if self.timer:
            self.after_cancel(self.timer)
            self.timer = None
        self.refilling = True
        try:
            self.input.set(row["url"])
            self.original.set(row["url"])
            self.result.set(row.get("result", ""))
            name = row.get("route", "")
            is_model = urlsplit(row["url"]).hostname in HF_HOSTS
            self.configure_routes(is_model)
            if is_model:
                self.route.set(name if name in HF_HOSTS else "huggingface.co")
            else:
                self.route.set(self.direct if name == "direct" else name if name in dict(ROUTES) else self.auto)
        finally:
            self.refilling = False
        self.status.set(tr("已回填历史记录。"))

    def convert_now(self):
        if self.timer:
            self.after_cancel(self.timer)
            self.timer = None
        raw = self.input.get().strip()
        if not raw:
            self.configure_routes(False)
            return
        try:
            is_model = urlsplit(raw).hostname in HF_HOSTS
            self.configure_routes(is_model)
            if is_model:
                target = model_file(raw, self.route.get() == HF_MIRROR, allow_page=True)
                self.original.set(raw)
                if not target:
                    self.status.set(tr("请在模型的 Files 页面选择具体文件，原链接可直接打开。"))
                    return
                self.complete(self.route.get(), target, tr("公开模型单文件，下载整套模型请查看项目说明。"))
                return
            url = original_url(raw)
        except ValueError as exc:
            self.status.set(str(exc))
            return
        self.original.set(url)
        selected = self.route.get()
        if direct_only(url):
            self.complete("direct", url, tr("带参数或签名的链接使用直连。"))
        elif selected == self.auto:
            self.status.set(tr("正在测试加速线路…"))
            self.pending = (self.generation, url)
            self.start_probe()
        else:
            name = "direct" if selected == self.direct else selected
            self.complete(name, dict(ROUTES)[name] + url)

    def start_probe(self):
        if self.running or self.pending is None:
            return
        generation, url = self.pending
        self.pending = None
        self.running = True

        def work():
            try:
                result = choose_route(url)
            except Exception:
                result = ("direct", url)
            self.app.events.put(("library", lambda value: self.probe_done(generation, value), result))

        Thread(target=work, daemon=True).start()

    def probe_done(self, generation, result):
        if not self.winfo_exists():
            return
        self.running = False
        if generation == self.generation:
            name, url = result
            self.complete(name, url, tr("暂无可用加速线路，已保留原链接。") if name == "direct" else "")
        self.start_probe()

    def complete(self, name, url, message=""):
        self.result.set(url)
        history_status = self.history.record(self.original.get(), result=url, route=name)
        self.status.set(message or tr("当前线路：{route}").format(route=self.direct if name == "direct" else name))
        clipboard = self.copy_request
        self.copy_request = None
        if clipboard is not None:
            if name == "direct":
                self.status.set(self.status.get() + " " + tr("剪贴板保留原链接。"))
            else:
                try:
                    unchanged = self.clipboard_get() == clipboard
                except tk.TclError:
                    unchanged = False
                if unchanged:
                    self.act(self.result, True)
                    self.status.set(self.status.get() + " " + tr("已复制加速链接。"))
                else:
                    self.status.set(self.status.get() + " " + tr("剪贴板已变化，请手动复制结果。"))
        if history_status == "failed":
            self.status.set(f'{self.status.get()} {tr("无法保存历史记录。")}')

    def act(self, source, copy):
        url = source.get()
        if not url:
            return
        if copy:
            self.clipboard_clear()
            self.clipboard_append(url)
        else:
            webbrowser.open(url)

    def show_qr(self, source):
        from segno import DataOverflowError, make_qr

        try:
            url = source.get().strip() if source is self.result else self.input.get().strip()
            parsed = urlsplit(url)
            if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname or any(c.isspace() for c in url):
                raise ValueError(tr("请输入有效的 HTTP 或 HTTPS 链接。"))
            qr = make_qr(url, error="m", encoding="utf-8", eci=True)
        except DataOverflowError:
            messagebox.showerror(tr("二维码"), tr("链接太长，无法生成二维码。"), parent=self)
            return
        except ValueError as exc:
            messagebox.showerror(tr("二维码"), str(exc), parent=self)
            return
        buffer = BytesIO()
        qr.save(buffer, kind="png", scale=max(2, 320 // qr.symbol_size()[0]))
        png = buffer.getvalue()
        dialog = tk.Toplevel(self)
        dialog.title(tr("二维码"))
        dialog.transient(self.winfo_toplevel())
        frame = ttk.Frame(dialog, padding=12)
        frame.pack(fill="both", expand=True)
        photo = tk.PhotoImage(master=dialog, data=png, format="png")
        preview = ttk.Label(frame, image=photo)
        preview.image = photo
        preview.pack(pady=(0, 8))
        ttk.Label(frame, text=tr("二维码中的链接")).pack(anchor="w")
        address = ttk.Entry(frame, width=65)
        address.insert(0, url)
        address.state(["readonly"])
        address.pack(fill="x", pady=(2, 8))
        status = tk.StringVar(dialog)

        def copy():
            try:
                copy_qr_image(dialog, png)
                status.set(tr("已复制二维码"))
            except (OSError, subprocess.SubprocessError) as exc:
                messagebox.showerror(tr("复制二维码"), str(exc), parent=dialog)

        def save():
            path = filedialog.asksaveasfilename(parent=dialog, initialfile="qrcode.png",
                                                defaultextension=".png", filetypes=[("PNG", "*.png")])
            if path:
                try:
                    Path(path).write_bytes(png)
                    status.set(tr("已保存 PNG"))
                except OSError as exc:
                    messagebox.showerror(tr("保存 PNG"), str(exc), parent=dialog)

        actions = ttk.Frame(frame)
        actions.pack(fill="x")
        ttk.Button(actions, text=tr("复制二维码"), command=copy).pack(side="left")
        ttk.Button(actions, text=tr("保存 PNG"), command=save).pack(side="left", padx=(6, 0))
        ttk.Label(actions, textvariable=status).pack(side="left", padx=(8, 0))


def copy_qr_image(owner, png):
    if os.name == "nt":
        from ctypes import WinDLL, WinError, c_size_t, memmove, wintypes
        from PIL import Image

        with Image.open(BytesIO(png)) as image:
            bitmap = BytesIO()
            image.convert("RGB").save(bitmap, format="BMP")
        dib = bitmap.getvalue()[14:]
        user = WinDLL("user32", use_last_error=True)
        kernel = WinDLL("kernel32", use_last_error=True)
        user.OpenClipboard.argtypes = [wintypes.HWND]
        user.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        user.SetClipboardData.restype = wintypes.HANDLE
        kernel.GlobalAlloc.argtypes = [wintypes.UINT, c_size_t]
        kernel.GlobalAlloc.restype = wintypes.HGLOBAL
        for function in (kernel.GlobalLock, kernel.GlobalUnlock, kernel.GlobalFree):
            function.argtypes = [wintypes.HGLOBAL]
        kernel.GlobalLock.restype = wintypes.LPVOID
        kernel.GlobalFree.restype = wintypes.HGLOBAL
        handle = kernel.GlobalAlloc(2, len(dib))
        if not handle:
            raise WinError()
        try:
            address = kernel.GlobalLock(handle)
            if not address:
                raise WinError()
            try:
                memmove(address, dib, len(dib))
            finally:
                kernel.GlobalUnlock(handle)
            if not user.OpenClipboard(owner.winfo_id()):
                raise WinError()
            try:
                if not user.EmptyClipboard() or not user.SetClipboardData(8, handle):
                    raise WinError()
                handle = None
            finally:
                user.CloseClipboard()
        finally:
            if handle:
                kernel.GlobalFree(handle)
    elif sys.platform == "darwin":
        with TemporaryDirectory() as directory:
            path = Path(directory) / "qrcode.png"
            path.write_bytes(png)
            subprocess.run(["osascript", "-e",
                            'on run argv\nset the clipboard to (read (POSIX file (item 1 of argv)) as «class PNGf»)\nend run',
                            str(path)], check=True, timeout=10)
    else:
        if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-copy"):
            command = ["wl-copy", "--type", "image/png"]
        elif shutil.which("xclip"):
            command = ["xclip", "-selection", "clipboard", "-t", "image/png"]
        else:
            raise OSError(tr("未找到图片剪贴板工具，请使用「保存 PNG」。"))
        subprocess.run(command, input=png, check=True, timeout=10)
