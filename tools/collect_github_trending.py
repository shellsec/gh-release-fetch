"""Add GitHub's public weekly Trending list to a rankings asset."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup


URL = "https://github.com/trending?since=weekly"


def parse_trending(html):
    projects = {}
    for item in BeautifulSoup(html, "html.parser").select("article.Box-row"):
        link = item.select_one("h2 a[href]")
        stars = item.select_one("span.float-sm-right")
        if not link or not stars:
            continue
        repo = link["href"].strip("/")
        count = re.search(r"([\d,]+)\s+stars?\s+this week", stars.get_text(" ", strip=True), re.I)
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII) or not count:
            continue
        intro = item.select_one("p")
        language = item.select_one('[itemprop="programmingLanguage"]')
        projects.setdefault(repo.lower(), {
            "repo": repo,
            "intro": " ".join(intro.stripped_strings) if intro else "",
            "language": language.get_text(strip=True) if language else "",
            "gain": int(count[1].replace(",", "")),
        })
    if not projects:
        raise ValueError("No weekly Trending projects found")
    return list(projects.values())


def main():
    path = Path(sys.argv[1])
    data = json.loads(path.read_text("utf-8"))
    previous = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    try:
        request = Request(URL, headers={"User-Agent": "GHReleaseFetch-rankings", "Accept-Language": "en"})
        with urlopen(request, timeout=20) as response:
            rows = parse_trending(response.read(2 * 1024 * 1024))
        data["trending"] = {"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "rows": rows}
    except (OSError, ValueError) as error:
        if not previous or not previous.exists():
            raise
        trending = json.loads(previous.read_text("utf-8")).get("trending")
        if trending:
            data["trending"] = trending
        print(f"GitHub Trending refresh failed: {error}")
    raw = (json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    path.write_bytes(raw)
    path.with_suffix(".json.sha256").write_text(
        f"{hashlib.sha256(raw).hexdigest()}  {path.name}\n", encoding="ascii"
    )
    print(f"Trending rows: {len(data.get('trending', {}).get('rows', []))}")


if __name__ == "__main__":
    main()
