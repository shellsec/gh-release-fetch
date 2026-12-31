"""Add GitHub's public Trending list to a rankings asset."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup


URL = "https://github.com/trending?since={}"


PERIODS = {"daily": "trending_daily", "weekly": "trending", "monthly": "trending_monthly"}


def parse_trending(html, period="weekly"):
    suffix = {"daily": "today", "weekly": "this week", "monthly": "this month"}[period]
    projects = {}
    for item in BeautifulSoup(html, "html.parser").select("article.Box-row"):
        link = item.select_one("h2 a[href]")
        stars = item.select_one("span.float-sm-right")
        if not link or not stars:
            continue
        repo = link["href"].strip("/")
        count = re.search(r"([\d,]+)\s+stars?\s+" + suffix, stars.get_text(" ", strip=True), re.I)
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII) or not count:
            continue
        total = item.select_one('a[href$="/stargazers"]')
        stars_text = total.get_text(strip=True).replace(",", "") if total else ""
        if not stars_text.isdecimal():
            continue
        intro = item.select_one("p")
        language = item.select_one('[itemprop="programmingLanguage"]')
        projects.setdefault(repo.lower(), {
            "repo": repo,
            "total": int(stars_text),
            "intro": " ".join(intro.stripped_strings) if intro else "",
            "language": language.get_text(strip=True) if language else "",
            "gain": int(count[1].replace(",", "")),
        })
    if not projects:
        raise ValueError("No Trending projects found")
    return list(projects.values())


def recent_history(old, data):
    # Store only repository names. A fallback keeps its original observation date.
    history = dict(old.get("trending_history", {}))
    for source in (old, data):
        for key in PERIODS.values():
            board = source.get(key, {})
            day = board.get("updated", "")[:10]
            if day and board.get("rows"):
                periods = history.setdefault(day, {})
                repos = {repo.lower(): repo for repo in periods.get(key, [])}
                repos.update((row["repo"].lower(), row["repo"]) for row in board["rows"])
                periods[key] = list(repos.values())
    return {day: history[day] for day in sorted(history)[-7:]}


def main():
    path = Path(sys.argv[1])
    data = json.loads(path.read_text("utf-8"))
    previous = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    old = json.loads(previous.read_text("utf-8")) if previous and previous.exists() else {}
    zh = json.loads(Path(__file__).with_name("trending_zh.json").read_text("utf-8"))
    for period, key in PERIODS.items():
        try:
            request = Request(URL.format(period), headers={"User-Agent": "GHReleaseFetch-rankings", "Accept-Language": "en"})
            with urlopen(request, timeout=20) as response:
                rows = parse_trending(response.read(2 * 1024 * 1024), period)
            for row in rows:
                if row["repo"].lower() in zh:
                    row["zh"] = zh[row["repo"].lower()]
            data[key] = {"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "rows": rows}
            print(period, len(rows))
        except (OSError, ValueError) as error:
            if old.get(key):
                data[key] = old[key]
            print(f"{period} Trending refresh failed: {error}")
    if not any(data.get(key, {}).get("rows") for key in PERIODS.values()):
        raise ValueError("No Trending data")
    data["trending_history"] = recent_history(old, data)
    raw = (json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    path.write_bytes(raw)
    path.with_suffix(".json.sha256").write_text(
        f"{hashlib.sha256(raw).hexdigest()}  {path.name}\n", encoding="ascii"
    )
    print(f"Trending rows: {len(data.get('trending', {}).get('rows', []))}")


if __name__ == "__main__":
    main()
