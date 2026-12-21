"""Allowlisted Windows maintenance. Never scan arbitrary disks or download folders."""
import ctypes
import json
import fnmatch
import subprocess
import os
import shutil
import stat
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from tools.disk_cleanup import DAY, delete_verified, plain_path, run_command, system_command


@dataclass(frozen=True)
class Rule:
    name: str
    root: Path
    patterns: str = "*"
    days: int = 7
    processes: str = ""
    recursive: bool = True


@contextmanager
def exclusive():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    ctypes.set_last_error(0)
    handle = kernel.CreateMutexW(None, False, r"Global\GHReleaseFetch.JunkCleanup.v1")
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if ctypes.get_last_error() == 183:
            raise RuntimeError("Cleanup already running")
        yield
    finally:
        kernel.CloseHandle(ctypes.c_void_p(handle))


def rules(profile):
    local, roaming, win, data = (Path(os.environ[x]) for x in
                                 ("LOCALAPPDATA", "APPDATA", "SystemRoot", "ProgramData"))
    yield Rule("User Temp", local/"Temp", "*.tmp *.temp *.cache", recursive=False)
    yield Rule("Thumbnails", local/"Microsoft/Windows/Explorer", "thumbcache_*.db", recursive=False)
    yield Rule("INetCache", local/"Microsoft/Windows/INetCache/IE", days=14, processes="iexplore msedge")
    yield Rule("WER", local/"Microsoft/Windows/WER/ReportArchive", "*.wer *.dmp *.hdmp", 30)
    if ctypes.windll.shell32.IsUserAnAdmin():
        yield Rule("Windows Temp", win/"Temp", "*.tmp *.temp *.cache", recursive=False)
        yield Rule("Prefetch", win/"Prefetch", "*.pf", 90, recursive=False)
        yield Rule("CBS archives", win/"Logs/CBS", "cbspersist_*.cab cbspersist_*.log", 30, recursive=False)
        yield Rule("WER", data/"Microsoft/Windows/WER/ReportArchive", "*.wer *.dmp *.hdmp", 30)
        # Only stale scratch files, never update payloads or service databases.
        yield Rule("Windows Update", win/"SoftwareDistribution/Download", "*.tmp *.temp", 30,
                   "tiworker trustedinstaller usoclient setuphost")
        yield Rule("Delivery Optimization", win/"ServiceProfiles/NetworkService/AppData/Local/Microsoft/Windows/DeliveryOptimization/Cache",
                   "*.tmp *.temp", 30, "dosvc")
    for folder in ("D3DSCache","Intel/ShaderCache","AMD/DxCache","AMD/GLCache","AMD/VkCache",
                   "NVIDIA/DXCache","NVIDIA/GLCache","NVIDIA/ComputeCache"):
        yield Rule("Shader "+folder, local/folder)
    yield Rule("NVIDIA Debug", local/"NVIDIA Corporation/NV_Cache", "*.log *.log.bak", 30)
    yield Rule("NVIDIA Debug", local/"NVIDIA Corporation/NVIDIA App", "debug.log debug.log.old", 30)
    yield Rule("WPS Temp", local/"Kingsoft/WPS Office/temp", "*.tmp *.temp", 14, "wps et wpp wpscloudsvr")
    for name, folder, exe in (("Chrome","Google/Chrome/User Data","chrome"),
                              ("Edge","Microsoft/Edge/User Data","msedge"),
                              ("Firefox","Mozilla/Firefox/Profiles","firefox")):
        root = local/folder
        try:
            if plain_path(root):
                for child in root.iterdir():
                    if name == "Firefox":
                        yield Rule(name, child/"cache2/entries", processes=exe)
                    elif child.name == "Default" or child.name.startswith("Profile "):
                        for part in ("Cache/Cache_Data","Code Cache","GPUCache"):
                            yield Rule(name, child/part, processes=exe)
        except OSError:
            continue
    for name in ("Code","Cursor","Discord","Slack","Electron"):
        for part in ("Cache/Cache_Data","Code Cache","GPUCache"):
            yield Rule(name, roaming/name/part, processes=name.lower())
    # Selected QtWebEngine cache locations from Winapp2, no imported delete directives.
    for folder, exe in (("AnyMusic/QtWebEngine/Default","anymusic"),
                        ("ClipGrab/ClipGrab/QtWebEngine/Default","clipgrab"),
                        ("calibre-ebook.com/calibre/QtWebEngine/OffTheRecord","calibre calibre-parallel ebook-viewer")):
        yield Rule("Qt "+exe, local/folder/"GPUCache", processes=exe)
    for name, folder, exe in (("pip","pip/Cache/http-v2","python pythonw pip uv"),
                              ("npm","npm-cache/_cacache","npm node"),
                              ("NuGet","NuGet/v3-cache","dotnet nuget msbuild devenv"),
                              ("Go","go-build","go compile")):
        yield Rule(name, local/folder, days=30, processes=exe)
    yield Rule("Gradle", Path.home()/".gradle/caches/build-cache-1", days=30, processes="java javaw gradle")
    # Older abandoned catalog staging copies are private to the updater.
    for cache in ("catalog-updates","page-index-updates"):
        base = profile/cache
        try:
            if plain_path(base):
                for stage in base.glob(".stage-????????"):
                    yield Rule("GH staging", stage, "bundle.zip", 14, recursive=False)
        except OSError:
            continue
    yield Rule("GH logs", profile/"catalog_downloads", "download.log.bak download.log.[0-9] download.log.*.gz", 30, recursive=False)
    yield Rule("GH crash dumps", profile/"CrashDumps", "ghreleasefetch*.dmp", 30)
    yield Rule("GH cache", profile, "rankings-cache.json rankings-cache.json.tmp", 30, recursive=False)
    for folder in ("api-cache","release-cache","icon-cache","image-cache"):
        yield Rule("GH "+folder, profile/folder, "*.json *.png *.ico *.webp", 30)
    yield Rule("GH history", profile/"disk_cleanup", "cleanup-*.log", 90, recursive=False)


def services_idle(names):
    # State 1 is SERVICE_STOPPED. Never issue service control commands.
    import re
    for name in names:
        try:
            status = run_command([system_command("sc.exe"),"query",name],timeout=4)
            values = re.findall(rb":\s+(\d+)\s+", status)
            if len(values)<2 or values[1] != b"1":
                return False
        except (OSError,subprocess.TimeoutExpired):
            return False
    return True


def running():
    import csv
    raw = run_command([system_command("tasklist.exe"), "/FO", "CSV", "/NH"], timeout=12)
    names = {row[0].lower().removesuffix(".exe") for row in csv.reader(raw.decode("oem","replace").splitlines()) if row}
    if not names:
        raise OSError("Empty process list")
    return names


KEEP = (".exe",".msi",".msix",".zip",".7z",".rar",".gz",".tar",".xz",".iso",".apk",".dmg",
        ".part",".crdownload",".download",".partial",".key",".pem",".sqlite",".db",".dll",".sys",
        ".ps1",".bat",".cmd",".py",".js",".ts",".cpp",".git",".ini",".toml",".yaml",".yml")


def protected(path, roots):
    return (path in roots or any(p in roots for p in path.parents) or
            any(s.lower().startswith(("_mei",".ghrf-update","ghrf-update","ghreleasefetch-update"))
                or s.lower().endswith(".parts") or s.lower() in ("downloads",".git","backup","backups")
                for s in path.parts))


def scan(rule, roots, stop, now):
    pending = [rule.root]
    files, issues = [], []
    patterns = rule.patterns.split()
    while pending and not stop.is_set():
        folder = pending.pop()
        try:
            if protected(folder, roots) or not plain_path(folder):
                issues.append("protected directory")
                continue
            with os.scandir(folder) as entries:
                for entry in entries:
                    if stop.is_set():
                        break
                    path = Path(entry.path)
                    try:
                        info = path.lstat()
                        if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                            issues.append("reparse point")
                            continue
                        if stat.S_ISDIR(info.st_mode):
                            if rule.recursive:
                                pending.append(path)
                            continue
                        name = entry.name.lower()
                        if not any(fnmatch.fnmatchcase(name, p) for p in patterns):
                            continue
                        if max(info.st_ctime, info.st_mtime) > now - rule.days*DAY:
                            continue
                        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or protected(path, roots)
                                or name in ("cookies","login data","bookmarks","preferences","credentials","token")
                                or (name.endswith(KEEP) and rule.name not in ("Thumbnails","GH staging"))
                                or (name.endswith(".json") and not rule.name.startswith("GH "))):
                            issues.append("protected file")
                            continue
                        files.append((path,info))
                    except OSError as exc:
                        issues.append(str(exc))
        except FileNotFoundError:
            continue
        except OSError as exc:
            issues.append(str(exc))
    return files, issues


def assembly_scan(rule,stop,now):
    path = rule.root/"assembled"
    try:
        if not stop.is_set() and plain_path(rule.root):
            info = path.lstat()
            if (stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                    not info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT and
                    max(info.st_ctime,info.st_mtime) <= now-rule.days*DAY):
                return [(path,info)], []
    except FileNotFoundError:
        pass
    except OSError as exc:
        return [], [str(exc)]
    return [], []


def obsolete_assemblies(failed):
    # download_url always recreates assembled with wb. Only .part files resume.
    for target in failed():
        work = target.with_name(target.name + ".parts")
        try:
            if not plain_path(work):
                continue
            meta = work/"state.json"
            info = meta.lstat()
            if (info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT or
                    info.st_size > 65536 or not stat.S_ISREG(info.st_mode)):
                continue
            data = json.loads(meta.read_text("utf8"))
            if isinstance(data,dict) and {"url","total","etag","count"} <= data.keys():
                yield Rule("GH failed assembly", work, "assembled", 7, recursive=False)
        except (OSError,ValueError):
            continue


def clean(profile, stop, guards, *, plan=None, processes=running, failed=tuple):
    with exclusive():
        start = time.monotonic()
        now = time.time()
        drive = Path("C:/")
        before = shutil.disk_usage(drive).free
        folder = profile/"disk_cleanup"
        folder.mkdir(parents=True, exist_ok=True)
        if not plain_path(folder):
            raise OSError("Unsafe log path")
        report = folder/(time.strftime("cleanup-%Y%m%d-%H%M%S-")+str(time.time_ns())+".log")
        count = skipped = 0
        seen = set()
        with report.open("x",encoding="utf8") as stream:
            def log(line):
                print(time.strftime("[%H:%M:%S]"),line,file=stream,flush=True)
            log("Cleanup started")
            roots = guards()
            try:
                active = processes()
            except (OSError, subprocess.TimeoutExpired) as exc:
                log(str(exc))
                active = None
            jobs = []
            if plan is None:
                plan = [*rules(profile), *obsolete_assemblies(failed)]
            with ThreadPoolExecutor(max_workers=4) as pool:
                for rule in plan:
                    if stop.is_set():
                        break
                    if not rule.root.is_absolute() or ctypes.windll.kernel32.GetDriveTypeW(rule.root.anchor) != 3:
                        log(rule.name+" skipped: not a fixed drive")
                        continue
                    services = {"Windows Update": ("wuauserv","BITS","UsoSvc"),
                                "Delivery Optimization": ("DoSvc",)}.get(rule.name, ())
                    if services and not services_idle(services):
                        log(rule.name+" skipped: service running or unknown")
                        continue
                    if rule.processes and (active is None or active.intersection(rule.processes.split())):
                        log(rule.name+" skipped: application running")
                        continue
                    if rule.name == "GH failed assembly":
                        # Restrict the exception to this exact generated filename.
                        jobs.append((rule,pool.submit(assembly_scan,rule,stop,now)))
                    else:
                        jobs.append((rule,pool.submit(scan,rule,roots,stop,now)))
                for rule,job in jobs:
                    files, issues = job.result()
                    if stop.is_set():
                        break
                    try:
                        blocked = files and rule.processes and processes().intersection(rule.processes.split())
                    except (OSError, subprocess.TimeoutExpired) as exc:
                        log(str(exc))
                        blocked = True
                    if blocked:
                        log(rule.name+" skipped: application started")
                        skipped += len(files)
                        continue
                    removed = size = 0
                    for path,info in files:
                        if stop.is_set():
                            break
                        if path in seen:
                            continue
                        seen.add(path)
                        try:
                            if rule.name == "GH failed assembly":
                                safe = (rule in obsolete_assemblies(failed) and path == rule.root/"assembled"
                                        and path not in guards())
                            else:
                                safe = not protected(path,guards())
                            if not safe or not plain_path(path.parent):
                                issues.append("protected path")
                                continue
                            delete_verified(path,[info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns])
                            removed += 1
                            size += info.st_size
                        except (OSError,ValueError) as exc:
                            issues.append(str(exc))
                    count += removed
                    skipped += len(issues)
                    log(f"{rule.name}: {removed} files, {size:,} bytes, skipped {len(issues)} "+ " | ".join(issues[:3]))
            free = shutil.disk_usage(drive).free
            elapsed = time.monotonic()-start
            log(f"cancelled={stop.is_set()} deleted={count} skipped={skipped} C: delta={free-before:+} free={free} seconds={elapsed:.2f}")
        return count,skipped,free-before,free,elapsed,report
