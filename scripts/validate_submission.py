#!/usr/bin/env python3
"""Validates plugin submission JSON files and their referenced .slxp archives."""

import hashlib
import io
import json
import os
import pathlib
import re
import sys
import urllib.request
import zipfile

MAX_ARCHIVE_BYTES = 20 * 1024 * 1024
PLUGIN_ID_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
ALLOWED_KINDS = {"APP_HOOK", "RESOLVER", "HYBRID"}
ALLOWED_PERMS = {
    "HOOK_TARGET_APP",
    "SUBMIT_LYRIC",
    "CORE_ONLINE_FETCH",
    "NETWORK",
    "DEXKIT",
    "READ_LOCAL_FILES",
}


def is_safe_zip_path(name: str) -> bool:
    if not name or name.startswith("/") or name.startswith("\\") or "\\" in name or "\x00" in name:
        return False
    parts = name.split("/")
    return all(p not in ("..", ".") for p in parts)


def validate_submission(path: pathlib.Path, download_archives: bool) -> list[str]:
    errors: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"{path}: invalid JSON: {exc}"]

    expected_dir = path.parent.name
    plugin_id = data.get("id", "")
    if not PLUGIN_ID_RE.match(plugin_id):
        errors.append(f"{path}: invalid plugin id '{plugin_id}'")
    if plugin_id != expected_dir:
        errors.append(f"{path}: directory name '{expected_dir}' must match id '{plugin_id}'")

    kind = data.get("kind", "")
    if kind not in ALLOWED_KINDS:
        errors.append(f"{path}: invalid kind '{kind}'")

    sha_expected = data.get("sha256", "")
    if not SHA256_RE.match(sha_expected):
        errors.append(f"{path}: sha256 must be 64 lowercase hex characters")

    dl_url = data.get("downloadUrl", "")
    if not dl_url.startswith("https://") or not dl_url.endswith(".slxp"):
        errors.append(f"{path}: downloadUrl must be an HTTPS .slxp URL")

    repo_url = data.get("repoUrl", "")
    if not repo_url.startswith("https://"):
        errors.append(f"{path}: repoUrl must be an HTTPS URL")

    for perm in data.get("permissions", []):
        if perm not in ALLOWED_PERMS:
            errors.append(f"{path}: unknown permission '{perm}'")

    targets = data.get("targetPackages", [])
    if kind in ("APP_HOOK", "HYBRID"):
        concrete = [t for t in targets if t != "*"]
        if not concrete:
            errors.append(f"{path}: {kind} plugin must declare at least one concrete targetPackage")
        if any(t in ("android", "com.hchen.superlyricx") for t in concrete):
            errors.append(f"{path}: APP_HOOK plugin cannot target android or com.hchen.superlyricx")

    if errors or not download_archives:
        return errors

    try:
        req = urllib.request.Request(dl_url, headers={"User-Agent": "SuperLyricX-Registry-CI"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read(MAX_ARCHIVE_BYTES + 1)
    except Exception as exc:
        return [f"{path}: failed to download {dl_url}: {exc}"]

    if len(raw) > MAX_ARCHIVE_BYTES:
        return [f"{path}: archive exceeds 20 MB limit"]

    actual_sha = hashlib.sha256(raw).hexdigest()
    if actual_sha != sha_expected:
        return [f"{path}: SHA-256 mismatch (expected {sha_expected}, got {actual_sha})"]

    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            names = zf.namelist()
            for name in names:
                if not is_safe_zip_path(name):
                    errors.append(f"{path}: unsafe zip entry '{name}'")
            if "manifest.json" not in names:
                errors.append(f"{path}: archive missing manifest.json")
            if "classes.dex" not in names:
                errors.append(f"{path}: archive missing classes.dex")
            if "manifest.json" in names:
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                for field in ("id", "version", "versionCode", "apiVersion", "kind"):
                    if manifest.get(field) != data.get(field):
                        errors.append(
                            f"{path}: manifest.{field}={manifest.get(field)!r} != plugin.json {field}={data.get(field)!r}"
                        )
    except Exception as exc:
        errors.append(f"{path}: failed to inspect .slxp zip: {exc}")

    return errors


def main() -> int:
    root = pathlib.Path(__file__).resolve().parent.parent
    plugins_dir = root / "plugins"
    download_archives = os.environ.get("SLX_VALIDATE_DOWNLOAD", "1") != "0"

    all_errors: list[str] = []
    seen_ids: set[str] = set()

    if plugins_dir.is_dir():
        for plugin_json in sorted(plugins_dir.glob("*/plugin.json")):
            errs = validate_submission(plugin_json, download_archives)
            all_errors.extend(errs)
            pid = plugin_json.parent.name
            if pid in seen_ids:
                all_errors.append(f"Duplicate plugin id: {pid}")
            seen_ids.add(pid)

    if all_errors:
        for err in all_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print(f"Validated {len(seen_ids)} plugin submission(s) successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
