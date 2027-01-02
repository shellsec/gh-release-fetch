"""Read-only planning for MCP. No filesystem paths or digests are accepted from a client."""
from pathlib import Path
from urllib.parse import unquote

from tools import mcp_models as models
from tools.download_checks import FileCheck, space_plan
from tools.release_choices import (ARCHITECTURES, PACKAGE_TYPES, PLATFORMS, AssetPreferences,
                                   asset_details, get_release, recommend, release_page,
                                   target_arch, target_platform)
from tools.repository_download import parse_repository, safe_name

PLATFORM = {"type": "string", "enum": PLATFORMS}
CRITERIA = dict(platform=PLATFORM, architecture={"type": "string", "enum": list(ARCHITECTURES)},
                package_type={"type": "string", "enum": list(PACKAGE_TYPES)})


def validate_options(args):
    for key, field in CRITERIA.items():
        if key in args and args[key] not in field["enum"]:
            raise ValueError(f"Unknown {key}.")
    for field in ("force_download", "remember_preference", "prereleases", "refresh"):
        if field in args and type(args[field]) is not bool:
            raise ValueError(f"Expected boolean {field}.")
    for key in ("repository", "asset_name", "tag", "channel"):
        if key in args and (not isinstance(args[key], str) or len(args[key]) > 1024):
            raise ValueError(f"Invalid {key}.")
    if "repository" in args:
        address = args["repository"]
        models.public_url(address if "://" in address else "https://github.com/" + address)
        parse_repository(address)


def versions(args, *, fetch=None):
    page, size = models.paging(args)
    releases, more = release_page(args["repository"], page, size,
                                  prereleases=args.get("prereleases", False), channel=args.get("channel", ""),
                                  fetch=fetch)
    return dict(page=page, page_size=size, has_more=more, items=[
        dict(tag=r["tag_name"], title=r.get("name"), published_at=r.get("published_at"),
             prerelease=bool(r.get("prerelease")), asset_count=len(r.get("assets") or []),
             url=r.get("html_url")) for r in releases])


def release_assets(repository, *, profile=None, tag="", platform=None, architecture=None,
                   package_type=None, fetch=None):
    repo = parse_repository(repository)["repo"]
    version, assets = get_release(repository, tag, fetch=fetch)
    preference = AssetPreferences(profile).get(repo, platform, architecture, version) if profile else None
    selected, reason = recommend(assets, platform=platform, architecture=architecture, tag=version,
                                 preference=preference, package_type=package_type)
    return dict(repository=repo, version=version, platform=target_platform(platform),
                architecture=target_arch(platform, architecture),
                recommended=assets[selected]["name"] if selected is not None else None,
                reason=reason, assets=[asset_details(a) for a in assets])


def select_release(args, release):
    criteria = {key: args.get(key) for key in CRITERIA}
    name = args.get("asset_name")
    matches = [a for a in release["assets"] if (not name or a["name"] == name)
               and all(not val or a[key] == val or (name and key == "platform" and not a[key])
                       for key, val in criteria.items())]
    if len(matches) == 1 and (name or all(criteria.values()) and matches[0]["eligible"]):
        return matches[0], None
    return None, dict(state="select_attachment", version=release["version"], matching=matches,
                      recommended=release["recommended"], assets=matches or release["assets"])


def inspect_download(profile, snapshot, args, *, fetch=None):
    """Only a basename in the configured destination may be checked, never an arbitrary local path."""
    folder, threads, queued = snapshot
    if not folder.strip():
        raise ValueError("No download folder is configured.")
    platform = args.get("platform")
    if platform is not None and platform not in PLATFORMS:
        raise ValueError("Unknown platform.")
    folder = Path(folder).expanduser().absolute()
    if platform:
        folder /= platform
    url = args.get("url")
    size = args.get("size_bytes")
    if url is None:
        return space_plan(folder, size, threads=threads)
    if size is not None:
        raise ValueError("Provide either a URL or a size.")
    address = models.public_url(url)
    digest = None
    if address.netloc == "github.com" and "/releases/" in address.path:
        if not parse_repository(url)["asset"]:
            raise ValueError("Select a GitHub release attachment URL first.")
        _, assets = get_release(url, fetch=fetch)
        if len(assets) != 1:
            raise ValueError("Attachment not found.")
        asset = assets[0]
        size, digest = asset.get("size"), asset.get("digest")
        url = asset["browser_download_url"]
    else:
        info = models.model_target(url, "direct", {})
        if info:
            size, digest, url = info["size_bytes"], info["sha256"], info["url"]
    filename = safe_name(unquote(address.path.rsplit("/", 1)[-1]) or "download")
    guard = FileCheck(profile, size=size)
    guard.requested = folder / filename
    result = guard.inspect(digest)
    result["queued"] = any(source in (args["url"], url) and Path(output) == folder for source, output in queued)
    plan = space_plan(folder, size, threads=threads)
    if result["state"] == "verified" and not args.get("force_download"):
        plan.update(remaining_bytes=0, required_bytes=0, assembly_bytes=0, sufficient=True)
    result["space"] = plan
    return result
