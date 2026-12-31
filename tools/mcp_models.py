"""Public model metadata and safe file routing for the desktop MCP worker."""
import re
from urllib.parse import quote, unquote, urlsplit

import requests

from tools.gui_link_converter import HF_MIRROR, direct_only, model_file

PAGE = {"type": "integer", "minimum": 1}
SIZE = dict(PAGE, maximum=100)
PROVIDER = {"type": "string", "enum": ["huggingface", "modelscope"]}
ROUTE = {"type": "string", "enum": ["auto", "direct", HF_MIRROR]}
HF = "https://huggingface.co"
MS = "https://modelscope.cn"
REPO = re.compile(r"[\w-][\w.-]*/[\w-][\w.-]*")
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


def public_url(url):
    if not isinstance(url, str) or len(url) > 8192:
        raise ValueError("Expected a public HTTPS URL.")
    parsed = urlsplit(url)
    decoded = unquote(unquote(url))
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.fragment or "\\" in decoded or any(c.isspace() for c in url)
            or any(ord(c) < 32 for c in decoded)
            or re.search(r"(?i)(?:hf_|gh[pousr]_|github_pat_)[a-z0-9_]{12,}|https?://[^/]*@", decoded)
            or "?" in unquote(unquote(parsed.path)) or "#" in unquote(unquote(parsed.path))
            or parsed.query not in ("", "download=true", "download=1")
            or direct_only(parsed._replace(query="").geturl())):
        raise ValueError("Only public links without credentials, signatures or extra parameters are accepted.")
    return parsed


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
        match = QUANT.search(path)
        result[path] = dict(path=path, size_bytes=size, sha256=digest, url=base + quote(path),
                            quantization=match[0].upper() if match else None)
    return result


def preview(args):
    source = provider(args)
    paging(args)
    query = args.get("filter", "").casefold()
    items = files(source, args["model_id"])
    return dict(provider=source, model_id=args["model_id"],
                **paginate([items[p] for p in sorted(items) if query in p.casefold()], args))


def model_target(url, route, cache):
    address = public_url(url)
    if route not in ROUTE["enum"]:
        raise ValueError("Unknown model route.")
    if address.hostname == "modelscope.cn":
        if address.netloc != "modelscope.cn" or not address.path.startswith("/models/") or route == HF_MIRROR:
            raise ValueError("Use a ModelScope resolve file URL and direct route.")
        source, path = "modelscope", address.path[len("/models/"):]
    elif model_file(url, False) is not None:
        source, path = "huggingface", address.path[1:]
    else:
        if route == HF_MIRROR:
            raise ValueError("Mirror supports Hugging Face model files only.")
        return None
    parts = path.split("/", 4)
    if (len(parts) != 5 or parts[2] not in ("resolve", "blob")
            or not re.fullmatch(r"[\w-][\w.-]*", parts[3])):
        raise ValueError("Select a specific model file.")
    key = (source, "/".join(parts[:2]), parts[3])
    if key not in cache:
        cache[key] = files(*key)
    item = cache[key].get(unquote(parts[4]))
    if not item:
        raise ValueError("Model file not found.")
    official = item["url"]
    mirror = source == "huggingface" and route != "direct"
    return dict(original=official, route=HF_MIRROR if mirror else "direct",
                url=model_file(official) if mirror else official, sha256=item["sha256"], size_bytes=item["size_bytes"])

