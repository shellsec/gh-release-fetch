"""Bounded route probing and resumable, validated HTTP downloads."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import threading
import time
from urllib.parse import urlsplit

import requests
from tools.download_checks import PARALLEL_THRESHOLD, require_space
from tools.gui_language import tr

# Candidate services, not a promise of availability. Direct is always included.
ROUTES = (
    ("direct", ""), ("gh-proxy.com", "https://gh-proxy.com/"),
    ("cdn.gh-proxy.com", "https://cdn.gh-proxy.com/"),
    ("ghfast.top", "https://ghfast.top/"),
    ("cors.isteed.cc", "https://cors.isteed.cc/"),
    ("gh.monlor.com", "https://gh.monlor.com/"),
    ("tvv.tw", "https://tvv.tw/"),
    ("gh.acmsz.top", "https://gh.acmsz.top/"),
    ("github.tbap.top", "https://github.tbap.top/"),
)
RETIRED_ROUTES = {"ghproxy.net", "gh.llkk.cc", "gh.api.99988866.xyz", "mirror.ghproxy.com"}


def normalize_route(route):
    return "auto" if route in RETIRED_ROUTES else route
HEADERS = {"User-Agent": "GH-Release-Fetch", "Accept-Encoding": "identity"}
_route_cache = {}
_route_lock = threading.Lock()
_history_lock = threading.Lock()


class RouteHistory:
    """Remember recent successful transfers without persisting URLs or credentials."""

    def __init__(self, path):
        self.path = Path(path)

    def read(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def preferred(self, source, candidates):
        with _history_lock:
            saved = self.read().get(urlsplit(source).hostname)
        if not isinstance(saved, dict) or not isinstance(saved.get("at"), (int, float)):
            return None
        return saved.get("route") if 0 <= time.time() - saved["at"] < 86400 and saved.get("route") in candidates else None

    def record(self, source, route):
        host = urlsplit(source).hostname
        if not host:
            return
        with _history_lock:
            data = self.read()
            data.pop(host, None)
            data[host] = {"route": route, "at": time.time()}
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                atomic_json(self.path, dict(list(data.items())[-128:]))
            except OSError:
                pass


def failure_details(exc):
    response = getattr(exc, "response", None)
    if response is not None:
        retry_after = response.headers.get("Retry-After", "")
        return {"reason": "http", "http_status": response.status_code,
                "retry_after": retry_after if retry_after.isascii() and
                re.fullmatch(r"[A-Za-z0-9 ,:\-]{1,40}", retry_after) else None}
    if isinstance(exc, (requests.Timeout, TimeoutError)):
        return {"reason": "timeout"}
    if isinstance(exc, requests.exceptions.SSLError):
        return {"reason": "tls"}
    if isinstance(exc, requests.ConnectionError):
        return {"reason": "dns" if re.search(r"NameResolutionError|Failed to resolve|getaddrinfo", str(exc), re.I)
                else "connection"}
    if isinstance(exc, ValueError):
        return {"reason": "validation"}
    if isinstance(exc, OSError) and exc.errno == errno.ENOSPC:
        return {"reason": "space"}
    if isinstance(exc, OSError):
        return {"reason": "storage"}
    return {"reason": "other"}


class RangeUnavailable(ValueError):
    pass


class DownloadPaused(Exception):
    pass


def check_pause(cancelled):
    if cancelled and cancelled():
        raise DownloadPaused("已暂停，分片已保留")


def available_target(path, *, extract=False):
    """Keep existing files, extraction directories and other tasks' partial downloads intact."""
    path = Path(path)
    candidate = path
    counter = 1
    while (os.path.lexists(candidate) or os.path.lexists(candidate.with_name(candidate.name + ".parts"))
           or (extract and os.path.lexists(candidate.with_suffix("")))):
        counter += 1
        candidate = path.with_name(f"{path.stem} ({counter}){path.suffix}")
    return candidate


def atomic_json(path, data):
    path = Path(path)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)


def probe(url):
    start = time.monotonic()
    with requests.get(url, headers={**HEADERS, "Range": "bytes=0-262143"},
                      stream=True, timeout=(4, 4)) as response:
        response.raise_for_status()
        if "text/html" in response.headers.get("Content-Type", "").lower():
            raise ValueError("线路返回网页")
        count = 0
        for chunk in response.iter_content(32768):
            count += len(chunk)
            if count >= 262144 or time.monotonic() - start >= 3:
                break
        if not count:
            raise ValueError("线路返回空文件")
    return count / max(time.monotonic() - start, .001)


def ranked_routes(url, route="auto", report=print):
    route = normalize_route(route)
    address = urlsplit(url)
    if address.query or address.username is not None:
        return [("direct", url)]
    candidates = [(name, prefix + url) for name, prefix in ROUTES]
    if route != "auto":
        return [next((item for item in candidates if item[0] == route), None)] if route in dict(ROUTES) else []
    with _route_lock:
        cached = _route_cache.get(address.hostname)
    if cached and time.monotonic() - cached[0] < 300:
        order = cached[1]
        return sorted(candidates, key=lambda item: order.index(item[0]))
    def check(item):
        name, target = item
        try:
            speed = probe(target)
            report(f"{name}: {speed / 1048576:.2f} MiB/s")
            return speed, item
        except (requests.RequestException, ValueError) as exc:
            report(f"{name}: 不可用 ({exc})")
            return -1, item
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(check, candidates))
    # Retain failed probes as last-resort candidates (e.g. transient failures).
    ordered = [item for _, item in sorted(results, key=lambda row: row[0], reverse=True)]
    if any(speed > 0 for speed, _ in results):
        with _route_lock:
            _route_cache[address.hostname] = (time.monotonic(), [name for name, _ in ordered])
    return ordered


def _range_info(response, start, end=None, total=None):
    match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
    if response.status_code != 206 or not match:
        raise ValueError("服务器未正确支持分段下载")
    a, b, size = map(int, match.groups())
    if a != start or (end is not None and b != end) or (total is not None and size != total):
        raise ValueError("服务器分段范围不一致")
    return size


def _publish(source, destination, *, preserve):
    """Make the completed file visible without overwriting a late arrival."""
    if not preserve:
        os.replace(source, destination)
        return
    try:
        if os.name == "nt":
            os.rename(source, destination)  # Windows refuses an existing destination.
        else:
            try:
                os.link(source, destination)
            except FileExistsError:
                raise
            except OSError as exc:
                if exc.errno not in (errno.EPERM, errno.EOPNOTSUPP, errno.ENOSYS):
                    raise
                # FAT and some network drives cannot create hard links.
                with destination.open("xb"):
                    pass
                os.replace(source, destination)
            else:
                source.unlink()
    except FileExistsError as exc:
        raise FileExistsError(tr("目标文件已出现，已保留原文件。请重试。")) from exc


def _reuse(guard, digest, validator, report, cancelled, on_status, **metadata):
    if guard is None:
        return None
    match = guard.existing(digest, lambda: check_pause(cancelled), **metadata)
    if not match:
        return None
    path, reason = match
    if validator:
        validator(path)
    check_pause(cancelled)
    if on_status:
        on_status("reused", reason, path.stat().st_size)
    report(tr("已校验并复用本地文件：{name}").format(name=path.name))
    return path


def download_url(url, destination, *, threads=4, digest=None, validator=None, report=print,
                 request=None, min_parallel_size=PARALLEL_THRESHOLD, cancelled=None, _stream=False,
                 work_dir=None, on_status=None, guard=None):
    """Resume only against the same URL, size and strong ETag; never mix routes."""
    check_pause(cancelled)
    if digest and (existing := _reuse(guard, digest, validator, report, cancelled, on_status)):
        return existing
    request = request or requests.get
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    work = Path(work_dir) if work_dir else destination.with_name(destination.name + ".parts")
    meta_path = work / "state.json"
    with request(url, headers=HEADERS if _stream else {**HEADERS, "Range": "bytes=0-0"},
                      stream=True, timeout=(8, 20)) as response:
        response.raise_for_status()
        if "text/html" in response.headers.get("Content-Type", "").lower():
            raise ValueError("下载地址返回了网页")
        ranged = response.status_code == 206 and not _stream
        total = _range_info(response, 0, 0) if ranged else int(response.headers.get("Content-Length", 0))
        # Some ModelScope endpoints return 200 with a one-byte range probe.
        # Keep single-stream mode, but validate against the full object length.
        if not ranged and response.headers.get("Content-Range"):
            probe = re.fullmatch(r"bytes 0-0/(\d+)", response.headers["Content-Range"])
            if probe:
                total = int(probe[1])
        etag = response.headers.get("ETag", "")
    if not digest and (existing := _reuse(guard, None, validator, report, cancelled, on_status,
                                         url=url, etag=etag, size=total)):
        return existing
    strong = bool(re.fullmatch(r'"[^"]+"', etag))
    count = min(max(1, threads), 8, total) if ranged and total >= min_parallel_size else 1
    state = dict(url=url, total=total, etag=etag, count=count)
    old = None
    try:
        old = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    resume = ranged and strong and old == state
    if not resume:
        for part in work.glob("[0-7].part"):
            part.unlink()
    progress_lock = threading.Lock()
    progress = {"parts": [0] * count, "last": 0.0}
    if resume:
        for index in range(count):
            part = work / f"{index}.part"
            length = total * (index + 1) // count - total * index // count
            if part.exists() and part.stat().st_size > length:
                part.unlink()
            progress["parts"][index] = part.stat().st_size if part.exists() else 0
    started = time.monotonic()
    resumed_bytes = sum(progress["parts"])
    # Recheck the destination, not the system drive. Never charge for valid
    # partial bytes twice. Unknown-length streams are checked as they grow.
    require_space(work, total or (guard.size if guard else None), threads=count,
                  parallel_threshold=min_parallel_size, resumed=resumed_bytes, on_status=on_status)
    work.mkdir(parents=True, exist_ok=True)
    atomic_json(meta_path, state)
    report(f"下载：{count} 连接；" + ("恢复已有进度" if resume else "新任务"))
    if on_status:
        on_status("resume", resumed_bytes)

    def transfer(index):
        start = total * index // count
        end = total * (index + 1) // count - 1
        part = work / f"{index}.part"
        offset = part.stat().st_size if resume and part.exists() else 0
        length = end - start + 1
        if ranged and offset == length:
            return part
        if ranged and offset > length:
            part.unlink()
            offset = 0
        error = None
        for attempt in range(3):
            check_pause(cancelled)
            # Persisted bytes are trusted only when guarded by a strong validator.
            offset = part.stat().st_size if ranged and strong and part.exists() else 0
            if ranged and offset == length:
                return part
            headers = dict(HEADERS)
            if ranged:
                headers["Range"] = f"bytes={start + offset}-{end}"
                if strong:
                    headers["If-Range"] = etag
            try:
                with request(url, headers=headers, stream=True, timeout=(8, 20)) as response:
                    if ranged and response.status_code in (200, 416):
                        raise RangeUnavailable("分段能力已变化，改用单连接重新下载")
                    response.raise_for_status()
                    if "text/html" in response.headers.get("Content-Type", "").lower():
                        raise ValueError("下载地址返回网页")
                    if ranged:
                        _range_info(response, start + offset, end, total)
                        if strong and response.headers.get("ETag") != etag:
                            raise ValueError("文件已变化，请重新下载")
                    with part.open("ab" if offset else "wb") as output:
                        next_check = 0
                        for chunk in response.iter_content(65536):
                            check_pause(cancelled)
                            if not total and output.tell() >= next_check:
                                require_space(work, len(chunk))
                                next_check = output.tell() + 8 * 1024 * 1024
                            output.write(chunk)
                            with progress_lock:
                                progress["parts"][index] = output.tell()
                                now = time.monotonic()
                                if now - progress["last"] >= .5:
                                    done = sum(progress["parts"]) / 1048576
                                    size = f" / {total / 1048576:.2f}" if total else ""
                                    speed = max(0, done - resumed_bytes / 1048576) / max(now - started, .01)
                                    report(f"下载进度：{done:.2f}{size} MiB，{speed:.2f} MiB/s")
                                    if on_status:
                                        on_status("progress", sum(progress["parts"]), total, speed)
                                    progress["last"] = now
                if total and part.stat().st_size != length:
                    raise requests.ConnectionError("文件长度不完整")
                return part
            except requests.RequestException as exc:
                error = exc
        raise error

    try:
        with ThreadPoolExecutor(max_workers=count) as pool:
            parts = list(pool.map(transfer, range(count)))
    except RangeUnavailable as exc:
        report(str(exc))
        return download_url(url, destination, threads=1, digest=digest,
                            validator=validator, report=report, request=request,
                            min_parallel_size=min_parallel_size, cancelled=cancelled, _stream=True,
                            work_dir=work, on_status=on_status, guard=guard)
    if on_status:
        on_status("verify")
    assembled = work / "assembled" if count > 1 else parts[0]
    sha = hashlib.sha256()
    if count > 1:
        require_space(work, total)
    try:
        with (assembled.open("wb") if count > 1 else nullcontext()) as output:
            for part in parts:
                with part.open("rb") as source:
                    while chunk := source.read(1048576):
                        check_pause(cancelled)
                        sha.update(chunk)
                        if output is not None:
                            output.write(chunk)
        if not assembled.stat().st_size:
            raise ValueError("空文件")
        if digest and sha.hexdigest() != digest.removeprefix("sha256:").lower():
            # A bad completed part must not be reused indefinitely.
            for part in parts:
                part.unlink()
            raise ValueError("SHA256 校验失败，已清理损坏分片")
        if validator:
            try:
                validator(assembled)
            except (ValueError, OSError) as exc:
                if isinstance(exc, OSError) and exc.errno == errno.ENOSPC:
                    raise
                for part in parts:
                    part.unlink()
                raise ValueError(f"文件内容校验失败：{exc}") from exc
        check_pause(cancelled)
        _publish(assembled, destination, preserve=guard is not None)
    finally:
        # A merge is reproducible from the parts. Keep only the resumable bytes
        # on cancellation, failed integrity checks or disk-full errors.
        if count > 1:
            assembled.unlink(missing_ok=True)
    if guard:
        try:
            guard.record(destination, url, etag, destination.stat().st_size, sha.hexdigest())
        except OSError:
            report(tr("文件已保存，未能写入本地校验记录。"))
    for part in parts:
        if part != assembled:
            part.unlink()
    meta_path.unlink()
    if not any(work.iterdir()):
        work.rmdir()
    return destination


def download(url, destination, *, route="auto", threads=4, digest=None, validator=None, report=print,
             cancelled=None, on_status=None, history=None, guard=None):
    check_pause(cancelled)
    if digest and (existing := _reuse(guard, digest, validator, report, cancelled, on_status)):
        return existing
    route = normalize_route(route)
    failures = []
    destination = Path(destination)
    primary = destination.with_name(destination.name + ".parts")
    previous = None
    if route == "auto":
        state = primary / "state.json"
        try:
            previous = json.loads(state.read_text(encoding="utf-8"))["url"]
        except (OSError, ValueError, KeyError, TypeError):
            previous = None
    preferred = next(((name, previous) for name, prefix in ROUTES if prefix + url == previous), None)
    learn = route == "auto" and history is not None and not urlsplit(url).query and urlsplit(url).username is None

    def candidates():
        tried = set()
        if preferred:
            tried.add(preferred[0])
            yield preferred
        if learn:
            remembered = history.preferred(url, dict(ROUTES))
            if remembered and remembered not in tried:
                tried.add(remembered)
                yield remembered, dict(ROUTES)[remembered] + url
        check_pause(cancelled)
        if on_status:
            on_status("probe")
        yield from (item for item in ranked_routes(url, route, report) if item[0] not in tried)

    if route != "auto" and route not in dict(ROUTES):
        raise ValueError("未知线路")
    for name, target in candidates():
        check_pause(cancelled)
        report(f"使用线路：{name}")
        if on_status:
            on_status("route", name)
        try:
            work = primary if not previous or target == previous else primary / ("route-" + name)
            result = download_url(target, destination, threads=threads, digest=digest, validator=validator,
                                  report=report, cancelled=cancelled, work_dir=work, on_status=on_status, guard=guard)
            if learn:
                history.record(url, name)
            return result
        except (requests.RequestException, ValueError) as exc:
            if (primary / "state.json").exists():
                previous = previous or target
            failures.append(f"{name}: {exc}")
            if on_status:
                on_status("route-error", failure_details(exc))
            report(f"线路失败，保留任务：{exc}")
    raise RuntimeError("所有线路下载失败；可重新执行继续。\n" + "\n".join(failures))
