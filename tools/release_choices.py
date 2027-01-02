"""GitHub release pages and conservative attachment recommendations for UI + MCP."""
from __future__ import annotations

import json
from pathlib import Path
import re
from threading import RLock
from urllib.parse import quote

from tools import repository_download as github
from tools.device_info import cpu_arch, local_platform
from tools.download_checks import sha256_value
from tools.download_engine import atomic_json
from tools.gui_language import tr

PLATFORMS = ["windows", "darwin", "linux", "android", "android_tv", "ios", "switch", "ps4", "ps5",
             "vita", "xbox", "linux_handheld"]
ARCHITECTURES = {
    "x64": r"x86[-_]64|x64|amd64|x86_64h|win64|64bit",
    "arm64": r"aarch64|arm64(?:-v8a|ec)?|armv8(?:a)?",
    "x86": r"x86(?![-_]64)|i[3-6]86|win32|ia32|32bit",
    "arm": r"arm(?:hf|el|v[567](?:l|a)?)?|armeabi(?:-v7a)?",
    "universal": r"universal2?|noarch",
    "riscv64": r"riscv64",
    "ppc64le": r"ppc64le",
    "s390x": r"s390x",
    "loong64": r"loong64|loongarch64",
}
PACKAGE_TYPES = ("tar.gz", "tar.xz", "tar.zst", "tar.bz2", "tgz", "appimage", "msix", "msixbundle",
                 "exe", "msi", "dmg", "pkg", "zip", "7z", "deb", "rpm", "apk", "ipa", "nro")
PLATFORM_HINTS = {
    "windows": r"windows?(?:32|64)?|win(?:32|64)?|mingw(?:32|64)?|msvc",
    "darwin": r"darwin|macosx?|osx|mac",
    "linux": r"linux|ubuntu|debian|fedora|appimage",
    "android": r"android",
    "ios": r"ios|ipadOS",
    "switch": r"switch",
    "ps4": r"ps4", "ps5": r"ps5", "vita": r"vita|psvita", "xbox": r"xbox",
    "other": r"freebsd|netbsd|openbsd|sunos|solaris|illumos|wasi|aix",
}
IMPLIED = {"exe": "windows", "msi": "windows", "msix": "windows", "msixbundle": "windows",
           "dmg": "darwin", "pkg": "darwin", "deb": "linux", "rpm": "linux", "appimage": "linux",
           "apk": "android", "ipa": "ios", "nro": "switch"}
PREFERENCE_LOCK = RLock()


def _token(name, regex):
    return re.search(rf"(?<![a-z0-9])(?:{regex})(?![a-z0-9])", name, re.I)


def asset_details(asset):
    name = asset["name"].casefold()
    package = next((ext for ext in PACKAGE_TYPES if name.endswith("." + ext)), None)
    platforms = [key for key, pattern in PLATFORM_HINTS.items() if _token(name, pattern)]
    platform = platforms[0] if len(platforms) == 1 else IMPLIED.get(package) if not platforms else None
    arches = [key for key, pattern in ARCHITECTURES.items() if _token(name, pattern)]
    if "universal" in arches:
        arches = ["universal"]
    # Many Electron builders use win32 as a platform identifier, even on ARM64.
    if len(arches) > 1 and "x86" in arches and _token(name, "win32") and not _token(name, "x86(?![-_]64)|ia32"):
        arches.remove("x86")
    arch = arches[0] if len(arches) == 1 else None
    flavor = ("portable" if _token(name, "portable|standalone|noinstall") else
              "installer" if package in ("msi", "msix", "pkg") or _token(name, "install(?:er)?|setup") else
              "archive" if package in ("zip", "7z", "tgz") or (package or "").startswith("tar.") else None)
    sidecar = (_token(name, r"debug|symbols?|pdb|source|src|checksums?|sha\d+|signature|sbom|updater|delta|test")
               or name.endswith((".app.tar.gz", ".exe.zip", ".msi.zip", ".appimage.tar.gz")))
    ambiguous = (len(arches) > 1 or len(platforms) > 1 or
                 bool(platforms and package in IMPLIED and package != "pkg" and IMPLIED[package] != platform))
    return dict(name=asset["name"], url=asset["browser_download_url"], size=asset.get("size"),
                platform=platform, architecture=arch, package_type=package, flavor=flavor,
                sha256=sha256_value(asset.get("digest")), eligible=bool(package and not sidecar and not ambiguous))


def target_platform(platform=None):
    return local_platform() if not platform or platform == "repository" else platform


def target_arch(platform, architecture=None):
    return architecture or (cpu_arch() if target_platform(platform) == local_platform() else None)


def _signature(name, tag):
    """Keep flavor, platform, architecture and extension intact. No user-supplied regex."""
    name = name.casefold()
    version = str(tag or "").rsplit("/", 1)[-1].casefold()
    version = re.sub(r"^(?:release[-_])?v?(?=\d)", "", version)
    if re.match(r"\d", version):
        replaced = re.sub(r"(?<!\d)" + re.escape(version) + r"(?!\d)", "{v}", name, count=1)
        if replaced != name:
            return replaced
    return re.sub(r"(?<!\d)\d+\.\d+(?:\.\d+)+(?!\d)", "{v}", name, count=1)


class AssetPreferences:
    def __init__(self, profile):
        self.path = Path(profile) / "catalog_downloads" / "asset-preferences.json"

    def _read(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    @staticmethod
    def key(repo, platform, architecture=None, tag=""):
        channel = tag_channel(tag)
        return "|".join((repo.casefold(), target_platform(platform), target_arch(platform, architecture) or "*", channel))

    def get(self, repo, platform, architecture=None, tag=""):
        return self._read().get(self.key(repo, platform, architecture, tag)) if repo else None

    def set(self, repo, platform, asset=None, tag="", architecture=None):
        key = self.key(repo, platform, architecture, tag)
        with PREFERENCE_LOCK:
            values = self._read()
            values.pop(key, None)
            if asset is not None:
                values[key] = _signature(asset["name"], tag)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            atomic_json(self.path, dict(list(values.items())[-1024:]))


def recommend(assets, *, platform=None, architecture=None, tag="", preference=None, default_url=None,
              package_type=None):
    """Return (index, explanation key). Ties and unsafe guesses require a user choice."""
    platform = target_platform(platform)
    system = {"android_tv": "android", "linux_handheld": "linux"}.get(platform, platform)
    architecture = target_arch(platform, architecture)
    candidates = []
    preferred = []
    catalog = None
    for i, raw in enumerate(assets):
        entry = asset_details(raw)
        if package_type and entry["package_type"] != package_type:
            continue
        if entry["platform"] and entry["platform"] != system:
            continue
        arch = entry["architecture"]
        if architecture and arch and arch not in (architecture, "universal"):
            continue
        if not entry["eligible"]:
            if default_url == entry["url"] and not entry["package_type"]:
                catalog = i  # Explicit catalog entry for an uncommon package.
            continue
        if default_url and default_url == entry["url"]:
            catalog = i
        if preference and _signature(entry["name"], tag) == preference:
            preferred.append(i)
        if entry["platform"] != system:
            continue
        rank = 2 if arch and arch == architecture else 1 if arch == "universal" else 0
        candidates.append((rank, i))
    if len(preferred) == 1:
        return preferred[0], "preference"
    if catalog is not None:
        return catalog, "catalog"
    if default_url:
        # A catalog entry can refer to a specific target (e.g. macOS Intel).
        # A host mismatch must not select a different product by accident.
        return None, "manual"
    if not preference and candidates:
        highest = max(score for score, _ in candidates)
        best = [i for score, i in candidates if score == highest]
        if len(best) == 1:
            return best[0], "platform_arch" if highest else "platform"
    return None, "manual"


def tag_channel(tag):
    return tag[:tag.rfind("/") + 1] if tag else ""


def latest_release(repo, channel="", prereleases=False):
    """Bounded lookup shared by watches and replays of a particular release series."""
    repo = github.parse_repository(repo)["repo"]
    if not channel and not prereleases:
        row = github.api(f"{repo}/releases/latest")
        if isinstance(row, dict) and row.get("tag_name") and not row.get("draft") and not row.get("prerelease"):
            return row
    else:
        for page in range(1, 4):
            rows, more = release_page(repo, page, 30, prereleases=prereleases, channel=channel)
            if rows:
                return rows[0]
            if not more:
                break
        if channel and not prereleases:
            raise ValueError(tr("近期未找到该分支的正式版。可在历史版本中勾选「包含预发布版」后手动选择。"))
    raise ValueError(tr("没有符合条件的发布。"))


def latest_matching_asset(source):
    previous = github.parse_repository(source)
    if not previous["asset"]:
        raise ValueError(tr("历史缺少原附件名，请在链接下载中重新选择"))
    release = latest_release(previous["repo"], tag_channel(previous["ref"]))
    signature = _signature(previous["asset"], previous["ref"])
    matches = [a for a in release.get("assets") or [] if a.get("name") and a.get("browser_download_url")
               and _signature(a["name"], release["tag_name"]) == signature]
    if len(matches) != 1:
        raise ValueError(tr("最新版没有唯一对应附件，请在链接下载中重新选择"))
    return matches[0]


def get_release(repository, tag="", *, fetch=None):
    source = github.parse_repository(repository)
    if source["kind"] == "source":
        raise ValueError(tr("请输入仓库或 Release 地址。"))
    if source["ref"] and tag and source["ref"] != tag and source["asset"]:
        raise ValueError(tr("指定标签与附件链接不一致。"))
    tag = tag or source["ref"]
    if tag and (len(tag) > 256 or any(p in ("", ".", "..") for p in tag.split("/"))
                or re.search(r"[\x00-\x20\\?#]", tag)):
        raise ValueError(tr("无效的版本标签。"))
    release = (fetch or github.api)(source["repo"] + "/releases/" + ("tags/" + quote(tag, safe="") if tag else "latest"))
    if not isinstance(release, dict) or not release.get("tag_name") or release.get("draft"):
        raise ValueError(tr("没有符合条件的发布。"))
    if tag and release["tag_name"] != tag:
        raise ValueError(tr("返回的版本与指定标签不一致。"))
    assets = [asset for asset in release.get("assets") or [] if asset.get("name") and asset.get("browser_download_url")
              and (not source["asset"] or asset["name"] == source["asset"])]
    return release["tag_name"], assets


def release_page(repository, page=1, page_size=20, *, prereleases=False, channel="", fetch=None):
    repo = github.parse_repository(repository)["repo"]
    if (type(page) is not int or not 1 <= page <= 10000 or
            type(page_size) is not int or not 1 <= page_size <= 100):
        raise ValueError(tr("页码或每页数量无效。"))
    raw = (fetch or github.api)(f"{repo}/releases?per_page={page_size}&page={page}")
    if not isinstance(raw, list):
        raise ValueError(tr("无法读取 GitHub 发行列表。"))
    releases = [item for item in raw if item.get("tag_name") and not item.get("draft")
                and (prereleases or not item.get("prerelease")) and item["tag_name"].startswith(channel)]
    return releases, len(raw) == page_size
