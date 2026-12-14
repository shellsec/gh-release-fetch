"""Build the public rankings asset from a bounded cohort of catalog repositories."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZipFile


MAX_PROJECTS = 120
REPO = re.compile(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+")


def cohort(archive, maximum):
    by_group = defaultdict(set)
    groups = defaultdict(set)
    with ZipFile(archive) as catalog:
        for name in catalog.namelist():
            if not name.startswith("apps") or not name.endswith(".json") or name.endswith("/root.json"):
                continue
            for row in json.loads(catalog.read(name)):
                repo = (row.get("repo_path") or "").lower()
                if REPO.fullmatch(repo):
                    group = (name.split("/")[1], row.get("分类") == "Agent Skills")
                    groups[repo].add(group)
                    by_group[group].add(repo)
    queues = [iter(sorted(by_group[key], key=lambda repo: (-len(groups[repo]), repo)))
              for key in sorted(by_group)]
    chosen = {}
    while queues and len(chosen) < maximum:
        remaining = []
        for queue in queues:
            if (repo := next(queue, None)) is not None:
                chosen[repo] = None
                remaining.append(queue)
                if len(chosen) == maximum:
                    break
        queues = remaining
    return list(chosen)


def collect(repo):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "GHReleaseFetch-rankings"}
    if token := os.environ.get("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + token

    def get(suffix):
        request = Request(f"https://api.github.com/repos/{repo}{suffix}", headers=headers)
        try:
            with urlopen(request, timeout=15) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code == 404:
                return {}
            raise

    try:
        metadata = get("")
        if not metadata or metadata.get("disabled"):
            return repo, None, None
        release = get("/releases/latest")
        return repo, metadata["stargazers_count"], release.get("published_at", "")
    except (OSError, ValueError, KeyError) as error:
        print(f"{repo}: {error}")
        return repo, None, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("catalog", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--limit", type=int, choices=range(1, MAX_PROJECTS + 1), default=MAX_PROJECTS)
    args = parser.parse_args()
    previous = json.loads(args.previous.read_text("utf-8")) if args.previous and args.previous.exists() else {}
    today = date.today()
    oldest = (today - timedelta(days=14)).isoformat()
    baseline = (today - timedelta(days=7)).isoformat()
    projects = {}
    successes = 0
    repos = cohort(args.catalog, args.limit)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for repo, stars, released in pool.map(collect, repos):
            old = previous.get("projects", {}).get(repo, {})
            samples = {day: count for day, count in old.get("samples", {}).items() if day >= oldest}
            if stars is None:
                if old:
                    projects[repo] = old
                continue
            successes += 1
            samples[today.isoformat()] = stars
            row = {"released": released or "", "samples": samples}
            if baseline in samples:
                row["gain"] = stars - samples[baseline]
            projects[repo] = row
    if not successes:
        raise SystemExit("No repositories verified; retaining existing rankings")
    raw = (json.dumps({"version": 1, "date": today.isoformat(), "projects": projects},
                      sort_keys=True, separators=(",", ":")) + "\n").encode()
    args.output.write_bytes(raw)
    args.output.with_suffix(".json.sha256").write_text(
        f"{hashlib.sha256(raw).hexdigest()}  {args.output.name}\n", encoding="ascii"
    )
    print(f"Verified {successes}/{len(repos)} projects")


if __name__ == "__main__":
    main()
