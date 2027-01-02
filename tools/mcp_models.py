"""Public model metadata and safe file routing for the desktop MCP worker."""
import re
from urllib.parse import quote

import requests

from tools.link_formats import HF_MIRROR, REPO, model_file, model_location, public_url

PAGE = {"type": "integer", "minimum": 1}
SIZE = dict(PAGE, maximum=100)
PROVIDER = {"type": "string", "enum": ["huggingface", "modelscope"]}
ROUTE = {"type": "string", "enum": ["auto", "direct", HF_MIRROR]}
HF = "https://huggingface.co"
MS = "https://modelscope.cn"
QUANT = re.compile(r"(?i)(?<![a-z0-9])(?:i?q[0-9](?:_[a-z0-9]+)*|[bf]?f(?:16|32)|int[48]|fp[48]|awq|gptq)(?![a-z0-9])")


def paging(args):
    page, size = args.get("page", 1), args.get("page_size", 20)
    if type(page) is not int or type(size) is not int or page < 1 or not 1 <= size <= 100:
        raise ValueError("Use page >= 1 and page_size 1..100.")
    return page, size


def paginate(items, args):
    page, size = paging(args)
    end = page * size
    return dict(page=page, page_size=size, total=len(items), has_more=end < len(items),
                items=items[end-size:end])


def metadata(url, **kwargs):
    try:
        response = requests.request("PUT" if "json" in kwargs else "GET", url, timeout=(4, 12),
                                    allow_redirects=False, **kwargs)
        if response.status_code != 200:
            raise ValueError
        data = response.json()
        if url.startswith(MS):
            data = data["Data"]
        if not isinstance(data, (list, dict)):
            raise ValueError
        return data
    except (requests.RequestException, ValueError, KeyError, TypeError):
        raise ValueError("Model service unavailable or model not public. Check provider and ID.") from None


def provider(args):
    value = args.get("provider", "huggingface")
    if value not in PROVIDER["enum"]:
        raise ValueError("Unknown model provider.")
    return value


def search(args):
    source = provider(args)
    page, size = paging(args)
    query = args["query"].strip()
    if not 1 <= len(query) <= 128 or "://" in query:
        raise ValueError("Enter a model name (1..128 characters).")
    if source == "modelscope":
        data = metadata(MS + "/api/v1/models", json=dict(Name=query, PageNumber=page, PageSize=size))
        total = data["TotalCount"]
        items = [dict(id=r["Path"] + "/" + r["Name"], downloads=r.get("Downloads"),
                      updated=r.get("LastUpdatedTime")) for r in data["Models"]]
        more = total > page * size
    else:
        end = page * size
        if end > 1000:
            raise ValueError("Refine your search to the first 1000 results.")
        rows = metadata(HF + "/api/models", params=dict(search=query, limit=min(1000, end+1),
                                                       sort="downloads", direction=-1))
        more = len(rows) > end and end < 1000
        total = None
        items = [dict(id=r["id"], downloads=r.get("downloads"), updated=r.get("lastModified"),
                      gated=r.get("gated")) for r in rows[end-size:end]]
    for item in items:
        item["url"] = (MS + "/models/" if source == "modelscope" else HF + "/") + quote(item["id"])
    return dict(provider=source, page=page, page_size=size, total=total, has_more=more, items=items)


def files(source, repo, revision=None):
    if not REPO.fullmatch(repo) or ".." in repo:
        raise ValueError("Use owner/model.")
    if source == "modelscope":
        revision = revision or "master"
        data = metadata(f"{MS}/api/v1/models/{repo}/repo/files",
                        params=dict(Recursive="true", Revision=revision))
        base = f"{MS}/models/{repo}/resolve/{revision}/"
        rows = ((r["Path"], r.get("Size"), r.get("Sha256")) for r in data["Files"] if r["Type"] == "blob")
    else:
        suffix = "/revision/" + revision if revision and revision != "main" else ""
        data = metadata(f"{HF}/api/models/{repo}{suffix}", params={"blobs": "true"})
        if data.get("private") or data.get("gated"):
            raise ValueError("Restricted model. Use the official site.")
        base = f"{HF}/{repo}/resolve/{data['sha']}/"
        rows = ((r["rfilename"], r.get("size"), (r.get("lfs") or {}).get("sha256")) for r in data["siblings"])
    result = {}
    for path, size, digest in rows:
        if any(p in ("", ".", "..") for p in path.split("/")) or any(c in path for c in "\\?#"):
            continue
        try:
            model_location(base + quote(path))
        except ValueError:
            continue
        match = QUANT.search(path)
        result[path] = dict(path=path, size_bytes=size, sha256=digest, url=base + quote(path),
                            quantization=match[0].upper() if match else None)
    return result


def repository_files(url):
    loc = model_location(url)
    if not loc or loc[3]:
        raise ValueError("Use a Hugging Face or ModelScope model repository URL.")
    source, repo, revision, _, prefix = loc
    entries = files(source, repo, revision)
    return source, repo, {p: item for p, item in entries.items() if p.startswith(prefix)}


def preview(args):
    paging(args)
    query = args.get("filter", "").casefold()
    url = args.get("url")
    if url:
        if "model_id" in args or "provider" in args:
            raise ValueError("Use url alone or provider and model_id.")
        source, repo, items = repository_files(url)
    else:
        source, repo = provider(args), args.get("model_id")
        if not isinstance(repo, str):
            raise ValueError("Provide url or model_id.")
        items = files(source, repo)
    return dict(provider=source, model_id=repo,
                **paginate([items[p] for p in sorted(items) if query in p.casefold()], args))


def model_target(url, route, cache):
    public_url(url)
    if route not in ROUTE["enum"]:
        raise ValueError("Unknown model route.")
    loc = model_location(url)
    if not loc:
        if route == HF_MIRROR:
            raise ValueError("Mirror supports Hugging Face model files only.")
        return None
    source, repo, revision, path, _ = loc
    if not path:
        raise ValueError("Select a specific model file.")
    if source == "modelscope" and route == HF_MIRROR:
        raise ValueError("ModelScope supports direct download only.")
    key = (source, repo, revision)
    if key not in cache:
        cache[key] = files(*key)
    item = cache[key].get(path)
    if not item:
        raise ValueError("Model file not found.")
    official = item["url"]
    mirror = source == "huggingface" and route != "direct"
    return dict(original=official, route=HF_MIRROR if mirror else "direct",
                url=model_file(official) if mirror else official, sha256=item["sha256"], size_bytes=item["size_bytes"])

