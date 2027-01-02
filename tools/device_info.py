"""Read-only desktop hardware inventory. No network, persistent IDs or extra packages."""
from __future__ import annotations

from functools import lru_cache
import csv
import ctypes
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from threading import Lock
from time import monotonic


def _read(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def _command(*argv):
    try:
        result = subprocess.run(argv, shell=False, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                stdin=subprocess.DEVNULL, timeout=5, check=True,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return result.stdout.decode("utf-8", "replace").strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def local_platform():
    return {"win32": "windows", "darwin": "darwin"}.get(sys.platform, "linux")


@lru_cache(maxsize=1)
def cpu_arch():
    native = os.environ.get("PROCESSOR_ARCHITEW6432") if os.name == "nt" else None
    machine = (native or platform.machine()).lower()
    if sys.platform == "darwin" and machine == "x86_64":
        # Python can run under Rosetta on Apple Silicon.
        if _command("/usr/sbin/sysctl", "-n", "hw.optional.arm64") == "1":
            return "arm64"
    if machine in ("amd64", "x86_64", "x64"):
        return "x64"
    if machine in ("arm64", "aarch64"):
        return "arm64"
    if machine in ("x86", "i386", "i586", "i686"):
        return "x86"
    return machine or "unknown"


def _gpu(name, memory=None, *, unified=False):
    return {"name": name.strip(), "vram_bytes": None if unified else memory or None,
            "unified_memory": unified}


def _windows_adapters():
    """DXGI dedicated video memory is SIZE_T, unlike the 32-bit WMI AdapterRAM."""
    from ctypes import POINTER, WINFUNCTYPE, byref, c_uint, c_void_p
    from uuid import UUID

    class AdapterDesc(ctypes.Structure):
        _fields_ = [("name", ctypes.c_wchar * 128), ("vendor", c_uint), ("device", c_uint),
                    ("subsys", c_uint), ("revision", c_uint), ("vram", ctypes.c_size_t),
                    ("system", ctypes.c_size_t), ("shared", ctypes.c_size_t),
                    ("luid", c_uint * 2), ("flags", c_uint)]

    def method(obj, index, *args):
        table = ctypes.cast(obj, POINTER(POINTER(c_void_p)))[0]
        return WINFUNCTYPE(ctypes.c_long, c_void_p, *args)(table[index])

    factory = c_void_p()
    iid = UUID("770aae78-f26f-4dba-a829-253c83d1b387").bytes_le  # IDXGIFactory1
    create = ctypes.WinDLL("dxgi.dll", winmode=0x800).CreateDXGIFactory1  # System32
    create.argtypes = [ctypes.c_char_p, POINTER(c_void_p)]
    create.restype = ctypes.c_long
    if create(iid, byref(factory)) < 0:
        return []
    result = []
    try:
        enum = method(factory, 12, c_uint, POINTER(c_void_p))  # EnumAdapters1
        for index in range(64):
            adapter = c_void_p()
            if enum(factory, index, byref(adapter)) < 0:
                break
            try:
                desc = AdapterDesc()
                if method(adapter, 10, POINTER(AdapterDesc))(adapter, byref(desc)) >= 0:
                    if desc.name and not desc.flags & 2:  # Exclude software rasterizers.
                        result.append(_gpu(desc.name, desc.vram))
            finally:
                method(adapter, 2)(adapter)  # IUnknown::Release
    finally:
        method(factory, 2)(factory)
    return result


def _windows():
    import winreg

    cpu = ""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    except OSError:
        pass
    # MEMORYSTATUSEX starts with length, memory load and total physical RAM.
    status = (ctypes.c_ulonglong * 8)()
    status[0] = ctypes.sizeof(status)
    memory = int(status[1]) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else None
    try:
        adapters = _windows_adapters()
    except (AttributeError, OSError, ValueError):
        adapters = []
    return cpu, memory, adapters


def _linux():
    cpu = re.search(r"^(?:model name|Hardware)\s*:\s*(.+)$", _read("/proc/cpuinfo"), re.M)
    memory = re.search(r"^MemTotal:\s*(\d+) kB", _read("/proc/meminfo"), re.M)
    adapters = []
    # Use the driver's own VRAM totals, without adding GTT/shared memory.
    nvidia = _command("/usr/bin/nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits")
    for entry in csv.reader(nvidia.splitlines(), skipinitialspace=True):
        if len(entry) == 2 and entry[0].strip():
            adapters.append(_gpu(entry[0], int(entry[1]) * 1048576 if entry[1].isdigit() else None))
    have_nvidia = bool(adapters)
    for card in sorted(Path("/sys/class/drm").glob("card[0-9]*")):
        if not re.fullmatch(r"card\d+", card.name):
            continue
        device = card / "device"
        vendor = _read(device / "vendor")
        if not vendor or (vendor == "0x10de" and have_nvidia):
            continue
        vram = _read(device / "mem_info_vram_total")
        label = _command("/usr/bin/lspci", "-s", device.resolve().name)
        name = label.partition(": ")[2] or {"0x1002": "AMD", "0x8086": "Intel", "0x10de": "NVIDIA"}.get(vendor)
        if name:
            adapters.append(_gpu(name, int(vram) if vram.isdigit() else None))
    return cpu[1] if cpu else "", int(memory[1]) * 1024 if memory else None, adapters


def _mac():
    cpu = _command("/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string")
    memory = _command("/usr/sbin/sysctl", "-n", "hw.memsize")
    adapters = []
    try:
        raw = _command("/usr/sbin/system_profiler", "SPDisplaysDataType", "-json")
        for item in json.loads(raw or "{}").get("SPDisplaysDataType", []):
            name = item.get("sppci_model") or item.get("_name")
            if not name:
                continue
            capacity = re.fullmatch(r"(\d+)\s*(GB|MB)", item.get("spdisplays_vram") or "")
            vram = int(capacity[1]) * (1024 if capacity[2] == "GB" else 1) * 1048576 if capacity else None
            adapters.append(_gpu(name, vram, unified=name.startswith("Apple ")))
    except (ValueError, TypeError, AttributeError):
        pass
    return cpu, int(memory) if memory.isdigit() else None, adapters


def hardware_targets(info):
    """Links to existing catalog entries only. Never infer VRAM from a product name."""
    software, models = [], []
    for gpu in info["gpus"]:
        name = gpu["name"]
        match = re.search(r"\bRTX\s*([2345])0\d{2}\b", name, re.I)
        if (match and info["platform"] in ("linux", "windows")
                and (match[1] != "2" or info["platform"] == "linux")):
            software.append({"5": "jesdga95/basalt", "4": "KurrynDev13/Basalt-Ada",
                             "3": "dunkman/Basalt-Ampere", "2": "hicaonmb/basalt-turing"}[match[1]])
        if gpu.get("unified_memory"):
            models.append("canirunllm")
        elif gpu.get("vram_bytes"):
            # DXGI and drivers can reserve a small amount. Do not round up to
            # the next memory tier. The calculator is always an alternative.
            limit = gpu["vram_bytes"] / 2**30
            tier = next((n for n in (32, 24, 16, 12, 8) if n <= limit), None)
            if tier:
                models.append(f"vram-{tier}gb")
    if info["platform"] == "darwin" and info["architecture"] == "arm64":
        software.append("ml-explore/mlx-lm")
        models.append("canirunllm")
    if not software:
        software.append("ggml-org/llama.cpp")
    return {"software": list(dict.fromkeys(software)),
            "models": list(dict.fromkeys([*models, "gpu-fit", "canrunllm"]))}


_lock = Lock()
_cache = None


def hardware_info(*, refresh=False):
    global _cache
    with _lock:
        if not refresh and _cache and monotonic() - _cache[0] < 300:
            return _cache[1]
        system = local_platform()
        cpu, ram, gpus = {"windows": _windows, "darwin": _mac, "linux": _linux}[system]()
        info = dict(platform=system, os=platform.system(),
                    os_version=platform.mac_ver()[0] if system == "darwin" else platform.release(),
                    architecture=cpu_arch(), cpu=cpu or platform.processor() or None,
                    logical_cpus=os.cpu_count(), memory_bytes=ram, gpus=gpus)
        info["catalog_hints"] = hardware_targets(info)
        _cache = monotonic(), info
        return info
