"""Curated workflows backed by the active desktop catalog."""

import sys
import tkinter as tk
from tkinter import ttk

from tools.app_download import is_app_downloadable
from tools.gui_language import tr


PLATFORMS = {"windows": "Windows", "darwin": "macOS", "linux": "Linux"}
TOOLBOXES = {
    "本地视频制作": (
        ("录制素材", "OBS Studio", "obsproject/obs-studio", "software"),
        ("剪切与合并", "LosslessCut", "mifi/lossless-cut", "software"),
        ("准备媒体处理工具", "FFmpeg", "ffmpeg/ffmpeg", "software"),
        ("字幕与批量处理（需本机 FFmpeg）", "FFmpeg Skill", "kajisho5/ffmpeg-skill", "skill"),
    ),
    "OPC 从调研到发布": (
        ("调研方向", "Last30Days", "mvanhorn/last30days-skill", "skill"),
        ("开发与验证", "Superpowers", "obra/superpowers", "skill"),
        ("制作发布视频（需 Remotion）", "Remotion Skills", "remotion-dev/skills", "skill"),
        ("推广与复盘", "Marketing Skills", "coreyhaines31/marketingskills", "skill"),
    ),
    "Windows 换机装机": (
        ("解压归档", "7-Zip", "ip7z/7zip", "software"),
        ("增强桌面操作", "PowerToys", "microsoft/powertoys", "software"),
        ("配置版本控制", "Git for Windows", "git-for-windows/git", "software"),
    ),
}


def resolve_steps(entries, template, platform):
    """Prefer a downloadable catalog entry when a repository has multiple rows."""
    index = {}
    for row in entries:
        if row["platform"] != platform or row["directory"] != "apps":
            continue
        repo = (row["app"].get("repo_path") or "").casefold()
        kind = "skill" if row["category"] == "Agent Skills" else "software"
        key = repo, kind
        if key not in index or is_app_downloadable(row["app"]) and not is_app_downloadable(index[key]["app"]):
            index[key] = row
    steps = []
    for stage, title, repo, kind in TOOLBOXES[template]:
        row = index.get((repo, kind))
        if repo == "ffmpeg/ffmpeg":
            build = index.get(("btbn/ffmpeg-builds", kind))
            if build and is_app_downloadable(build["app"]):
                row = build
        steps.append((stage, title, kind, row))
    return steps


def open_toolboxes(app):
    window = tk.Toplevel(app.window)
    window.title(tr("工具盒"))
    window.transient(app.window)
    window.columnconfigure(0, weight=1)
    frame = ttk.Frame(window, padding=14)
    frame.grid(sticky="nsew")
    frame.columnconfigure(0, weight=1)
    filters = ttk.Frame(frame)
    filters.grid(sticky="ew")
    template = ttk.Combobox(filters, values=[tr(name) for name in TOOLBOXES], state="readonly", width=30)
    template.current(0)
    template.pack(side="left")
    platform = ttk.Combobox(filters, values=list(PLATFORMS.values()), state="readonly", width=12)
    native = {"win32": "Windows", "darwin": "macOS"}.get(sys.platform, "Linux")
    platform.set(native)
    platform.pack(side="left", padx=(8, 0))
    list_frame = ttk.Frame(frame, padding=(0, 10))
    list_frame.grid(sticky="ew")
    footer = ttk.Frame(frame)
    footer.grid(sticky="ew")
    checked = []

    def selected(kind):
        return [row for item_kind, row, flag in checked if item_kind == kind and flag.get()]

    def update_buttons():
        for kind, button in buttons.items():
            button.state(["!disabled"] if selected(kind) else ["disabled"])

    def render(_event=None):
        name = tuple(TOOLBOXES)[template.current()]
        windows_only = name == "Windows 换机装机"
        if windows_only:
            platform.set("Windows")
        platform.configure(state="disabled" if windows_only else "readonly")
        platform_key = tuple(PLATFORMS)[platform.current()]
        for child in list_frame.winfo_children():
            child.destroy()
        checked.clear()
        for step, (stage, title, kind, row) in enumerate(resolve_steps(app.entries.values(), name, platform_key), 1):
            if row is None:
                mode = "目录暂无条目"
            elif kind == "software" and not is_app_downloadable(row["app"]):
                mode, kind = "打开官方页面", "page"
            else:
                mode = "Skill" if kind == "skill" else "下载附件"
            flag = tk.BooleanVar(window, value=row is not None)
            item = ttk.Checkbutton(list_frame, variable=flag, command=update_buttons,
                                   text=f"{step}. {tr(stage)} · {title} [{tr(mode)}]")
            item.pack(anchor="w", pady=4)
            if row is None:
                item.state(["disabled"])
            else:
                checked.append((kind, row, flag))
        update_buttons()

    buttons = {}
    for kind, label, action in (
        ("software", "批量下载", app.enqueue_rows),
        ("skill", "复制安装指令", app.copy_skill_instructions_for_rows),
        ("page", "打开官方页面", app.open_rows),
    ):
        button = ttk.Button(footer, text=tr(label), command=lambda k=kind, run=action: run(selected(k)))
        button.pack(side="left", padx=(0, 6))
        buttons[kind] = button
    template.bind("<<ComboboxSelected>>", render)
    platform.bind("<<ComboboxSelected>>", render)
    render()
