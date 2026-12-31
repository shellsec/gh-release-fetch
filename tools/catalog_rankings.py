"""Fetch and cache the independently published project rankings."""

import hashlib
import json
import re
import time
from pathlib import Path

from tools.catalog_update import RELEASE, fetch
from tools.download_engine import atomic_json


ASSET = "rankings.json"
REPOSITORY = re.compile(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+")
DAY = 86400


def read_cache(profile):
    try:
        cache = json.loads((Path(profile) / "rankings-cache.json").read_text("utf-8"))
        if isinstance(cache, dict) and isinstance(cache.get("data"), dict) and isinstance(cache.get("checked_at"), (float, int)):
            return cache
    except (ValueError, OSError):
        pass
    return {}


BOARDS = ("trending_daily", "trending", "trending_monthly")


def validate_board(trending):
    if (not isinstance(trending, dict) or not isinstance(trending.get("updated"), str)
        or not isinstance(trending.get("rows"), list)):
        raise ValueError("Invalid Trending data")
    repos = set()
    for row in trending["rows"]:
        if (not isinstance(row, dict)
            or not all(isinstance(row.get(key), str) for key in ("repo", "intro", "language"))
            or not isinstance(row.get("zh", ""), str)
            or not REPOSITORY.fullmatch(row["repo"])
            or type(row.get("gain")) is not int or row["gain"] < 0
            or type(row.get("total", 0)) is not int or row.get("total", 0) < 0
            or row["repo"].lower() in repos):
            raise ValueError("Invalid Trending entry")
        repos.add(row["repo"].lower())


def load(profile, *, fetch_bytes=fetch, now=None, force=False):
    now = time.time() if now is None else now
    cached = read_cache(profile)
    previous = cached.get("data", {})
    complete = all(isinstance(previous.get(k), dict) and previous[k].get("rows") for k in BOARDS)
    ttl = DAY if complete and cached.get("sha256") else 900
    if not force and (complete or cached.get("partial_v2")) and 0 <= now - cached["checked_at"] < ttl:
        return previous
    digest = fetch_bytes(RELEASE + ASSET + ".sha256", 4096).decode("ascii").strip()
    match = re.fullmatch(r"([a-fA-F0-9]{64})[ \t]+\*?rankings\.json", digest)
    if not match:
        raise ValueError("Invalid rankings checksum")
    sha = match[1].lower()
    if complete and sha == cached.get("sha256"):
        data = cached["data"]
    else:
        raw = fetch_bytes(RELEASE + ASSET, 2 * 1024 * 1024)
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError("Rankings SHA-256 mismatch")
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("projects"), dict):
            raise ValueError("Invalid rankings data")
        for repo, row in data["projects"].items():
            if (not REPOSITORY.fullmatch(repo) or not isinstance(row, dict)
                or not isinstance(row.get("released", ""), str)
                or type(row.get("gain", 0)) is not int):
                raise ValueError("Invalid rankings entry")
        for key in BOARDS:
            board = data.get(key, {"updated": "", "rows": []})
            validate_board(board)
            old = previous.get(key)
            if not board["rows"] and isinstance(old, dict) and old.get("rows"):
                validate_board(old)
                data[key] = old
                sha = ""
    atomic_json(Path(profile) / "rankings-cache.json", {"checked_at": now, "sha256": sha, "data": data,
                                                       "partial_v2": True})
    return data
