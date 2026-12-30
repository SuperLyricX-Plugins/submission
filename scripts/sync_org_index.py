#!/usr/bin/env python3
# Copyright (c) 2026 HChenX
#
# Licensed under the MIT License. See LICENSE in the project root for details.
#
# SPDX-License-Identifier: MIT
"""Zero-PR Organization crawler: scans SuperLyricX-Plugins org repos' latest Releases -> index.json."""

import datetime
import hashlib
import io
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
import zipfile

MAX_ARCHIVE_BYTES = 20 * 1024 * 1024
MAX_ICON_BYTES = 256 * 1024
MAX_CHANGELOG_CHARS = 4000
MAX_API_VERSION = 1
PLUGIN_ID_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$")
ALLOWED_KINDS = {"APP_HOOK", "RESOLVER", "HYBRID"}
HOOK_ONLY_PERMISSIONS = {"HOOK_TARGET_APP", "DEXKIT"}
META_REPOS = {"submission", "plugins", ".github", "template", "superlyricx-plugin-template"}
DELISTED_TOPIC = "slx-delisted"
DISCLAIMER = (
    "All third-party plugins execute third-party code outside SuperLyricX core control. "
    "Inspect source repositories and assess risks yourself before installing."
)


def is_safe_zip_path(name: str) -> bool:
    if not name or name.startswith("/") or name.startswith("\\") or "\\" in name or "\x00" in name:
        return False
    return all(part not in ("..", ".") for part in name.split("/"))


def detect_icon_ext(icon_bytes: bytes) -> str | None:
    if len(icon_bytes) >= 8 and icon_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(icon_bytes) >= 12 and icon_bytes[:4] == b"RIFF" and icon_bytes[8:12] == b"WEBP":
        return "webp"
    return None


def validate_slxp_bytes(raw: bytes, expected_repo_id: str) -> tuple[dict | None, str | None]:
    if not raw or len(raw) > MAX_ARCHIVE_BYTES:
        return None, f"archive size invalid ({len(raw)} bytes)"
    archive_sha = hashlib.sha256(raw).hexdigest()
    icon_bytes: bytes | None = None
    icon_ext: str | None = None
    bundled_changelog = ""

    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            names = zf.namelist()
            for n in names:
                if not is_safe_zip_path(n):
                    return None, f"unsafe zip entry '{n}'"
            if "manifest.json" not in names:
                return None, "missing manifest.json"
            if "classes.dex" not in names:
                return None, "missing classes.dex"

            if "META-INF/SHA256SUMS" in names:
                checksums = zf.read("META-INF/SHA256SUMS").decode("utf-8")
                for line in checksums.splitlines():
                    stripped = line.strip()
                    if not stripped or stripped.startswith("#"):
                        continue
                    parts = stripped.split(None, 1)
                    if len(parts) != 2:
                        return None, "malformed META-INF/SHA256SUMS"
                    exp_hash, entry_path = parts[0].lower(), parts[1].lstrip("*").strip()
                    if entry_path == "META-INF/SHA256SUMS":
                        continue
                    if entry_path not in names:
                        return None, f"checksum entry missing: {entry_path}"
                    act_hash = hashlib.sha256(zf.read(entry_path)).hexdigest()
                    if act_hash != exp_hash:
                        return None, f"checksum mismatch for {entry_path}"

            for candidate_icon in ("icon.webp", "icon.png"):
                if candidate_icon in names:
                    raw_icon = zf.read(candidate_icon)
                    if len(raw_icon) > MAX_ICON_BYTES:
                        return None, f"icon exceeds {MAX_ICON_BYTES // 1024} KB limit"
                    detected = detect_icon_ext(raw_icon)
                    if not detected:
                        return None, f"invalid icon format in {candidate_icon}"
                    icon_bytes = raw_icon
                    icon_ext = detected
                    break

            for candidate_log in ("changelog.md", "changelog.txt"):
                if candidate_log in names:
                    raw_log = zf.read(candidate_log).decode("utf-8", errors="replace").strip()
                    if raw_log:
                        bundled_changelog = raw_log[:MAX_CHANGELOG_CHARS]
                        break

            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
    except Exception as exc:
        return None, f"zip/manifest error: {exc}"

    pid = str(manifest.get("id", "")).strip()
    if not PLUGIN_ID_RE.match(pid):
        return None, f"invalid manifest id '{pid}'"
    if pid != expected_repo_id:
        return None, f"manifest.id '{pid}' does not match repository name '{expected_repo_id}'"

    kind = str(manifest.get("kind", "")).upper()
    if kind not in ALLOWED_KINDS:
        return None, f"unsupported kind '{kind}'"

    api_ver = int(manifest.get("apiVersion", 0))
    if api_ver < 1 or api_ver > MAX_API_VERSION:
        return None, f"incompatible apiVersion {api_ver}"

    targets = [str(t).strip() for t in manifest.get("targetPackages", []) if str(t).strip()]
    if not targets:
        return None, "manifest.targetPackages must not be empty"
    if kind in ("APP_HOOK", "HYBRID"):
        concrete = [t for t in targets if t != "*"]
        if not concrete or any(t in ("android", "system", "com.hchen.superlyricx") for t in concrete):
            return None, "APP_HOOK/HYBRID plugin must declare valid concrete targetPackages"

    entries = manifest.get("entries") or {}
    if not isinstance(entries, dict):
        return None, "manifest.entries must be an object"
    perms = [str(p).strip() for p in manifest.get("permissions", []) if str(p).strip()]
    if kind == "RESOLVER":
        if str(entries.get("appHook", "")).strip():
            return None, "RESOLVER plugin must not declare entries.appHook"
        if manifest.get("appHookPolicy") is not None:
            return None, "RESOLVER plugin must not declare appHookPolicy"
        forbidden_perms = [p for p in perms if p.upper() in HOOK_ONLY_PERMISSIONS]
        if forbidden_perms:
            return None, f"RESOLVER plugin cannot request hook-only permissions: {', '.join(forbidden_perms)}"
    if kind == "APP_HOOK":
        if str(entries.get("resolver", "")).strip():
            return None, "APP_HOOK plugin must not declare entries.resolver"

    result = {
        "id": pid,
        "name": str(manifest.get("name", pid)).strip(),
        "version": str(manifest.get("version", "1.0.0")).strip(),
        "versionCode": int(manifest.get("versionCode", 1)),
        "apiVersion": api_ver,
        "minHostVersionCode": int(manifest.get("minHostVersionCode", 100)),
        "kind": kind,
        "targetPackages": targets,
        "author": str(manifest.get("author", "")).strip(),
        "description": str(manifest.get("description", "")).strip(),
        "permissions": perms,
        "sha256": archive_sha,
        "sizeBytes": len(raw),
    }
    if icon_bytes is not None and icon_ext is not None:
        result["_iconBytes"] = icon_bytes
        result["_iconExt"] = icon_ext
    if bundled_changelog:
        result["_changelog"] = bundled_changelog
    return result, None


def gh_get_json(url: str, token: str | None) -> object:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "SuperLyricX-Org-Indexer",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_bytes(url: str, token: str | None) -> bytes:
    headers = {"User-Agent": "SuperLyricX-Org-Indexer"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=45) as resp:
        return resp.read(MAX_ARCHIVE_BYTES + 1)


def build_org_index(
    repos: list[dict],
    previous_by_id: dict[str, dict],
    fetch_releases_fn,
    download_asset_fn,
    icons_dir: pathlib.Path | None = None,
    org: str = "SuperLyricX-Plugins",
) -> list[dict]:
    plugins: list[dict] = []
    active_icon_files: set[str] = set()

    for repo in repos:
        name = repo.get("name", "")
        if not name or name.lower() in META_REPOS:
            continue
        if repo.get("archived") or repo.get("disabled") or repo.get("private"):
            continue
        topics = {t.lower() for t in repo.get("topics", [])}
        if DELISTED_TOPIC in topics:
            continue
        if not PLUGIN_ID_RE.match(name):
            continue

        releases = fetch_releases_fn(name)
        chosen_release = None
        chosen_asset = None
        for rel in releases:
            if rel.get("draft") or rel.get("prerelease"):
                continue
            assets = [a for a in rel.get("assets", []) if str(a.get("name", "")).endswith(".slxp")]
            if assets:
                chosen_release = rel
                chosen_asset = assets[0]
                break

        if not chosen_release or not chosen_asset:
            continue

        asset_id = chosen_asset.get("id")
        asset_updated = chosen_asset.get("updated_at") or chosen_release.get("published_at") or ""
        release_body = str(chosen_release.get("body") or "").strip()[:MAX_CHANGELOG_CHARS]
        prev = previous_by_id.get(name)
        if prev and prev.get("assetId") == asset_id and prev.get("updatedAt") == asset_updated:
            # Incremental cache hit: keep verified entry without re-downloading, while still
            # picking up star count and edited GitHub Release notes.
            entry = dict(prev)
            entry["stars"] = int(repo.get("stargazers_count", prev.get("stars", 0)))
            if release_body:
                entry["changelog"] = release_body
            elif "changelog" not in entry:
                entry["changelog"] = ""
            prev_icon_url = str(entry.get("iconUrl", ""))
            if prev_icon_url:
                active_icon_files.add(prev_icon_url.rsplit("/", 1)[-1])
            plugins.append(entry)
            continue

        download_url = chosen_asset.get("browser_download_url", "")
        try:
            raw = download_asset_fn(download_url)
            validated, err = validate_slxp_bytes(raw, expected_repo_id=name)
        except Exception as exc:
            validated, err = None, str(exc)

        if err or not validated:
            print(f"WARN: Skipping invalid release for {name}: {err}", file=sys.stderr)
            if prev:
                prev_icon_url = str(prev.get("iconUrl", ""))
                if prev_icon_url:
                    active_icon_files.add(prev_icon_url.rsplit("/", 1)[-1])
                plugins.append(prev)
            continue

        icon_bytes = validated.pop("_iconBytes", None)
        icon_ext = validated.pop("_iconExt", None)
        bundled_changelog = validated.pop("_changelog", "")
        if isinstance(icon_bytes, (bytes, bytearray)) and isinstance(icon_ext, str):
            icon_filename = f"{name}.{icon_ext}"
            active_icon_files.add(icon_filename)
            if icons_dir is not None:
                icons_dir.mkdir(parents=True, exist_ok=True)
                (icons_dir / icon_filename).write_bytes(icon_bytes)
            validated["iconUrl"] = (
                f"https://raw.githubusercontent.com/{org}/submission/main/icons/{icon_filename}"
            )

        validated["changelog"] = bundled_changelog or release_body
        validated["repoUrl"] = repo.get("html_url", f"https://github.com/{repo.get('full_name', name)}")
        validated["downloadUrl"] = download_url
        validated["updatedAt"] = asset_updated
        validated["assetId"] = asset_id
        validated["stars"] = int(repo.get("stargazers_count", 0))
        if not validated["author"]:
            validated["author"] = (chosen_release.get("author") or {}).get("login", "")
        plugins.append(validated)

    if icons_dir is not None and icons_dir.is_dir():
        for existing in icons_dir.iterdir():
            if existing.is_file() and existing.name not in active_icon_files:
                existing.unlink(missing_ok=True)

    plugins.sort(key=lambda p: (p.get("name", "").lower(), p.get("id", "")))
    return plugins


def list_org_repos(org: str, token: str | None) -> list[dict]:
    repos: list[dict] = []
    page = 1
    while True:
        batch = gh_get_json(
            f"https://api.github.com/orgs/{org}/repos?type=public&per_page=100&page={page}",
            token,
        )
        if not isinstance(batch, list) or not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return repos


def main() -> int:
    root = pathlib.Path(__file__).resolve().parent.parent
    index_path = root / "index.json"
    org = os.environ.get("ORG_NAME", "SuperLyricX-Plugins").strip()
    token = os.environ.get("ORG_ADMIN_TOKEN") or os.environ.get("GITHUB_TOKEN")

    previous_by_id: dict[str, dict] = {}
    if index_path.is_file():
        try:
            prev_root = json.loads(index_path.read_text(encoding="utf-8"))
            for item in prev_root.get("plugins", []):
                if isinstance(item, dict) and item.get("id"):
                    previous_by_id[item["id"]] = item
        except Exception:
            pass

    repos = list_org_repos(org, token)

    def fetch_releases(repo_name: str) -> list[dict]:
        try:
            data = gh_get_json(
                f"https://api.github.com/repos/{org}/{repo_name}/releases?per_page=5",
                token,
            )
            return data if isinstance(data, list) else []
        except urllib.error.HTTPError:
            return []

    plugins = build_org_index(
        repos=repos,
        previous_by_id=previous_by_id,
        fetch_releases_fn=fetch_releases,
        download_asset_fn=lambda url: download_bytes(url, token),
        icons_dir=root / "icons",
        org=org,
    )

    out = {
        "schemaVersion": 1,
        "organization": org,
        "generatedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "disclaimer": DISCLAIMER,
        "plugins": plugins,
    }
    index_path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Synced {len(plugins)} plugin(s) from organization '{org}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
