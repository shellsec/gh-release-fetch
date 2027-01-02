"""Public-link extraction and conversion. No downloads or implicit page opening."""
from urllib.parse import quote, urlsplit

from tools.download_engine import ROUTES
from tools.gui_tasks import extract_links
from tools.link_formats import (HF_MIRROR, MS_HOSTS, direct_only, github_file,
                                model_file, model_location, original_url, public_url)


def public_links(text):
    if not isinstance(text, str) or len(text) > 250_000:
        raise ValueError("Expected up to 250000 characters.")
    seen = set()
    for value in extract_links(text, preserve_urls=True):
        try:
            if model_location(value):
                _, key = normalize(value)
            else:
                key = github_file(value)
                public_url(key)
        except ValueError:
            continue
        if key not in seen:
            seen.add(key)
            yield value


def github_kind(url):
    address = urlsplit(url)
    if address.hostname in ("raw.githubusercontent.com", "codeload.github.com", "gist.githubusercontent.com"):
        return "file"
    parts = address.path.strip("/").split("/")[2:]
    if address.hostname == "github.com" and (
        len(parts) >= 4 and parts[:2] == ["releases", "download"]
        or len(parts) == 4 and parts[:3] == ["releases", "latest", "download"]
        or len(parts) >= 2 and parts[0] in ("archive", "raw")
    ):
        return "file"
    return "page"


def normalize(value):
    """Use official file addresses as keys, keeping the input for display."""
    loc = model_location(value)
    if loc:
        target = model_file(value, False, allow_page=True)
        if target:
            return "model_file", target.split("?", 1)[0]
        source, repo, rev, _, folder = loc
        ms = source == "modelscope"
        root = "https://modelscope.cn/models/" if ms else "https://huggingface.co/"
        ref = "" if not folder and rev == ("master" if ms else "main") else "/tree/" + rev
        return "model_repo", root + repo + ref + ("/" + quote(folder.rstrip("/")) if folder else "")
    url = github_file(original_url(value))
    public_url(url)
    return github_kind(url), url


def convert_batch(args, choose):
    """At most one GitHub probe per host and resource type. Skip unsafe input."""
    text, urls = args.get("text"), args.get("urls")
    if (text is None) == (urls is None):
        raise ValueError("Provide either text or urls.")
    if urls is not None:
        if not isinstance(urls, list) or not 1 <= len(urls) <= 100 or not all(isinstance(x, str) for x in urls):
            raise ValueError("Provide 1..100 URLs.")
        candidates = urls
    else:
        if not isinstance(text, str) or len(text) > 250_000:
            raise ValueError("Expected up to 250000 characters.")
        candidates = extract_links(text, preserve_urls=True)
    model_route = args.get("model_route", "auto")
    if model_route not in ("auto", "direct", HF_MIRROR):
        raise ValueError("Unknown model route.")
    entries = {}
    skipped = duplicates = 0
    for value in candidates:
        try:
            kind, key = normalize(value.strip())
        except ValueError:
            skipped += 1
            continue
        if key in entries:
            duplicates += 1
            continue
        if len(entries) == 100:
            raise ValueError("Split into batches of up to 100 different links.")
        entries[key] = dict(original=value.strip(), kind=kind, direct_url=key)
    routes = {}
    for url, row in entries.items():
        host = urlsplit(url).hostname
        if row["kind"] == "model_repo":
            row.update(route=None, url=None)
        elif row["kind"] == "model_file":
            mirror = host not in MS_HOSTS and model_route != "direct"
            row.update(route=HF_MIRROR if mirror else "direct", url=model_file(url, mirror))
        elif direct_only(url):
            row.update(route="direct", url=url)
        else:
            key = (host, row["kind"])
            if key not in routes:
                routes[key] = choose(url)[0]
            route = routes[key]
            row.update(route=route, url=dict(ROUTES)[route] + url)
    return dict(items=list(entries.values()), duplicates=duplicates, skipped=skipped)
