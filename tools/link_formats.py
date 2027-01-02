"""URL parsing shared by desktop and MCP, without UI or network calls."""
import re
from urllib.parse import quote, unquote, urlsplit

from tools.download_engine import ROUTES
from tools.gui_language import tr


GITHUB_HOSTS = {
    "github.com", "raw.githubusercontent.com", "gist.github.com",
    "gist.githubusercontent.com", "codeload.github.com",
    "release-assets.githubusercontent.com", "objects.githubusercontent.com",
}


HF_MIRROR = "hf-mirror.com"
HF_HOSTS = {"huggingface.co", HF_MIRROR}
MS_HOSTS = {"modelscope.cn", "www.modelscope.cn"}
MODEL_HOSTS = HF_HOSTS | MS_HOSTS
REPO = re.compile(r"[\w-][\w.-]*/[\w-][\w.-]*")


def checked_parts(path):
    for part in path.split("/"):
        decoded = unquote(unquote(part))
        if (decoded in ("", ".", "..") or any(c in decoded for c in "/\\?#")
                or any(ord(c) < 32 for c in decoded)):
            raise ValueError(tr("文件路径无效。"))


def model_location(value):
    """Return provider, model ID, revision, file, directory (None for a file)."""
    raw = value.strip()
    parsed = urlsplit(raw)
    if parsed.hostname not in MODEL_HOSTS:
        return None
    ms = parsed.hostname in MS_HOSTS
    version = None
    if ms and re.fullmatch(r"version=[\w-][\w.-]*", parsed.query):
        version = parsed.query.split("=", 1)[1]
        public_url(parsed._replace(query="").geturl())
    else:
        public_url(raw)
    prefix = "/models/" if ms else "/"
    if parsed.netloc.lower() != parsed.hostname or not parsed.path.startswith(prefix):
        raise ValueError(tr("模型文件路径无效。"))
    path = parsed.path[len(prefix):].removesuffix("/")
    checked_parts(path)
    parts = path.split("/")
    repo = "/".join(parts[:2])
    if not REPO.fullmatch(repo) or ".." in repo or (not ms and parts[0] in ("datasets", "spaces", "models")):
        raise ValueError(tr("模型文件路径无效。"))
    source = "modelscope" if ms else "huggingface"
    if len(parts) == 2 or (ms and parts[2:] == ["files"]):
        return source, repo, version or ("master" if ms else "main"), None, ""
    if version:
        raise ValueError(tr("模型文件路径无效。"))
    if len(parts) >= 4 and re.fullmatch(r"[\w-][\w.-]*", parts[3]):
        tail = unquote("/".join(parts[4:]))
        if parts[2] == "tree":
            return source, repo, parts[3], None, tail + "/" if tail else ""
        if parts[2] in ("blob", "resolve") and tail and not parsed.path.endswith("/"):
            return source, repo, parts[3], tail, None
    raise ValueError(tr("模型文件路径无效。"))


def model_file(value, mirror=True, *, allow_page=False):
    loc = model_location(value)
    if not loc:
        return None
    source, repo, revision, filename, _ = loc
    if not filename:
        if allow_page:
            return ""
        raise ValueError(tr("请先选择模型文件。"))
    parsed = urlsplit(value.strip())
    if source == "modelscope":
        host = "modelscope.cn"
        repo = "models/" + repo
    else:
        host = HF_MIRROR if mirror else "huggingface.co"
    path = f"/{repo}/resolve/{revision}/{quote(filename, safe='/+@-._~')}"
    return parsed._replace(netloc=host, path=path).geturl()


def github_file(url):
    """Keep page URLs intact except explicit public GitHub file views."""
    parsed = urlsplit(url)
    parts = parsed.path.lstrip("/").split("/")
    if parsed.hostname != "github.com" or len(parts) < 3 or parts[2] != "blob":
        return url
    if parsed.fragment and re.fullmatch(r"L\d+(?:-L?\d+)?", parsed.fragment):
        parsed = parsed._replace(fragment="")
    if parsed.query in ("raw=true", "raw=1", "download=true", "download=1"):
        parsed = parsed._replace(query="")
    if parsed.netloc.lower() not in ("github.com", "github.com:443"):
        raise ValueError(tr("文件路径无效。"))
    public_url(parsed.geturl())
    if len(parts) < 5 or not REPO.fullmatch("/".join(parts[:2])):
        raise ValueError(tr("文件路径无效。"))
    checked_parts(parsed.path[1:])
    return "https://raw.githubusercontent.com/" + "/".join(parts[:2] + parts[3:])


def original_url(value):
    url = value.strip()
    for _, prefix in ROUTES:
        if prefix and url.startswith(prefix):
            url = url[len(prefix):]
            break
    if not url or len(url) > 8192 or any(c.isspace() or ord(c) < 32 for c in url) or "\\" in url:
        raise ValueError(tr("请输入 GitHub、Hugging Face 或魔搭的 HTTPS 链接。"))
    try:
        address = urlsplit(url)
        valid = (address.scheme == "https" and address.hostname in GITHUB_HOSTS
                 and address.username is None and address.port in (None, 443))
    except ValueError:
        valid = False
    if not valid:
        raise ValueError(tr("请输入 GitHub、Hugging Face 或魔搭的 HTTPS 链接。"))
    return url


def direct_only(url):
    # Queries can carry access tokens or signed credentials.
    return bool(urlsplit(url).query) or urlsplit(url).hostname in {
        "release-assets.githubusercontent.com", "objects.githubusercontent.com",
    }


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
