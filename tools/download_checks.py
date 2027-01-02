"""Destination-volume sizing and local file verification for the desktop queue."""
from __future__ import annotations

import errno
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
from urllib.parse import urlsplit

from tools.gui_language import tr

PARALLEL_THRESHOLD = 4 * 1024 * 1024


def format_bytes(size):
    if size is None:
        return "—"
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":
            return f"{size:,} B" if unit == "B" else f"{size:,.2f} {unit}"
        size /= 1024


def disk_free(directory):
    """The configured output directory need not have been created yet."""
    path = Path(directory).expanduser().absolute()
    while not path.exists() and path != path.parent:
        path = path.parent
    if not path.is_dir():
        raise NotADirectoryError(os.fspath(path))
    return shutil.disk_usage(path).free


def _sizes(size, threads, resumed=0, parallel_threshold=PARALLEL_THRESHOLD):
    if size is not None and (type(size) is not int or size < 0):
        raise ValueError("Expected a non-negative file size in bytes.")
    if size is None:
        return None, None, None
    remaining = size - min(size, max(0, resumed))
    staging = size if threads > 1 and size >= parallel_threshold else 0
    return remaining, staging, remaining + staging


def queue_peak(sizes, threads):
    """Estimate a serial batch with concurrent ranges, retaining previously completed files."""
    retained = peak = 0
    for size in sizes:
        remaining, _, required = _sizes(size, threads)
        if required is None:
            return None
        peak = max(peak, retained + required)
        retained += remaining
    return peak


def space_plan(directory, size, *, threads=1, resumed=0, parallel_threshold=PARALLEL_THRESHOLD):
    """Single streams move in place. Parallel transfers retain parts during assembly."""
    remaining, staging, required = _sizes(size, threads, resumed, parallel_threshold)
    free = disk_free(directory)
    sufficient = free >= required if required is not None else None
    return dict(free_bytes=free, size_bytes=size, remaining_bytes=remaining,
                assembly_bytes=staging, required_bytes=required, sufficient=sufficient)


class InsufficientSpace(OSError):
    def __init__(self, plan):
        self.plan = plan
        super().__init__(errno.ENOSPC, tr("目标盘空间不足，需要 {need}，可用 {free}。释放空间后可继续。").format(
            need=format_bytes(plan["required_bytes"]), free=format_bytes(plan["free_bytes"])))


def require_space(directory, size, *, on_status=None, **kwargs):
    plan = space_plan(directory, size, **kwargs)
    if on_status:
        on_status("space", plan)
    if plan["sufficient"] is False:
        raise InsufficientSpace(plan)
    return plan


def sha256_value(value):
    value = str(value or "").lower().removeprefix("sha256:")
    return value if re.fullmatch(r"[a-f0-9]{64}", value) else None


def _fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _regular(path):
    try:
        info = path.lstat()
        if stat.S_ISREG(info.st_mode) and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            return info
    except OSError:
        pass
    return None


def _verified(path, digest, size, check):
    info = _regular(path)
    if not info or not info.st_size or (size is not None and info.st_size != size):
        return False
    try:
        sha = hashlib.sha256()
        with path.open("rb") as stream:
            if not os.path.samestat(info, os.fstat(stream.fileno())):
                return False
            while chunk := stream.read(1024 * 1024):
                check()
                sha.update(chunk)
        current = _regular(path)
        return (current is not None and os.path.samestat(info, current)
                and info.st_mtime_ns == current.st_mtime_ns and info.st_size == current.st_size
                and sha.hexdigest() == digest)
    except OSError:
        return False


class FileCheck:
    """One queue job. Only reuse verified bytes in the requested destination.

    Store a bounded index of local receipts, never credentials, URLs or full paths.
    Without an upstream SHA-256, require a fresh matching strong ETag on the same
    URL, a matching size AND a re-hash against the previous local receipt.
    """
    def __init__(self, profile, *, force=False, size=None, extract=False):
        self.index = Path(profile) / "catalog_downloads" / "file-checks.json"
        self.force = force
        self.extract = extract
        self.size = size
        self.requested = None
        self.checked_digest = None

    def _load(self):
        try:
            data = json.loads(self.index.read_text("utf8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _key(self):
        return _fingerprint(os.path.normcase(os.path.abspath(self.requested)))

    @staticmethod
    def _validator(url, etag):
        address = urlsplit(url)
        if address.query or address.username is not None or not re.fullmatch(r'"[^"]+"', etag or ""):
            return None
        return _fingerprint(url + "\n" + etag)

    def record(self, destination, url, etag, size, digest):
        if self.requested is None:
            return
        from tools.download_engine import atomic_json
        rows = self._load()
        key = self._key()
        rows.pop(key, None)
        rows[key] = dict(name=destination.name, size=size, digest=digest,
                         validator=self._validator(url, etag))
        self.index.parent.mkdir(exist_ok=True, parents=True)
        atomic_json(self.index, dict(list(rows.items())[-1024:]))

    def candidates(self, row):
        name = row.get("name")
        path = self.requested
        # The index cannot expand the lookup to other directories or arbitrary files.
        if isinstance(name, str) and re.fullmatch(
                re.escape(path.stem) + r" \([0-9]+\)" + re.escape(path.suffix), name):
            yield path.with_name(name)
        yield path

    def has_candidate(self):
        row = self._load().get(self._key())
        return any(_regular(path) for path in self.candidates(row if isinstance(row, dict) else {}))

    def inspect(self, digest=None):
        """Read-only check. A matching name, size or partial file is not verification."""
        if self.requested is None:
            raise ValueError("Missing destination.")
        match = self.existing(digest, lambda: None)
        if match:
            return dict(state="verified", filename=match[0].name, verified_by=match[1])
        if os.path.lexists(self.requested):
            state = "same_name"
        elif os.path.lexists(self.requested.with_name(self.requested.name + ".parts")):
            state = "partial"
        else:
            state = "missing"
        return dict(state=state, filename=self.requested.name, verified_by=None)

    def existing(self, digest, check, *, url="", etag="", size=None):
        if self.force or self.requested is None:
            return None
        row = self._load().get(self._key())
        if not isinstance(row, dict):
            row = {}
        if digest:
            sha = sha256_value(digest)
            reason = "sha256"
        else:
            validator = self._validator(url, etag)
            if not validator or row.get("validator") != validator or not size or row.get("size") != size:
                return None
            sha = sha256_value(row.get("digest"))
            reason = "etag_sha256"
        if not sha or sha == self.checked_digest:
            return None
        self.checked_digest = sha
        for path in self.candidates(row):
            if self.extract and os.path.lexists(path.with_suffix("")):
                continue
            if _verified(path, sha, size if size is not None else self.size, check):
                return path, reason
        return None
