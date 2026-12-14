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


def load(profile, *, fetch_bytes=fetch, now=None):
    now = time.time() if now is None else now
    cached = read_cache(profile)
    if cached.get("checked_at", 0) + DAY > now and "data" in cached:
        return cached["data"]
    digest = fetch_bytes(RELEASE + ASSET + ".sha256", 4096).decode("ascii").strip()
    match = re.fullmatch(r"([a-fA-F0-9]{64})[ \t]+\*?rankings\.json", digest)
    if not match:
        raise ValueError("Invalid rankings checksum")
    sha = match[1].lower()
    if sha == cached.get("sha256") and "data" in cached:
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
        trending = data.get("trending", {"updated": "", "rows": []})
        if (not isinstance(trending, dict) or not isinstance(trending.get("updated"), str)
            or not isinstance(trending.get("rows"), list)):
            raise ValueError("Invalid Trending data")
        repos = set()
        for row in trending["rows"]:
            if (not isinstance(row, dict)
                or not all(isinstance(row.get(key), str) for key in ("repo", "intro", "language"))
                or not REPOSITORY.fullmatch(row["repo"])
                or type(row.get("gain")) is not int or row["gain"] < 0
                or row["repo"].lower() in repos):
                raise ValueError("Invalid Trending entry")
            repos.add(row["repo"].lower())
    atomic_json(Path(profile) / "rankings-cache.json", {"checked_at": now, "sha256": sha, "data": data})
    return data
