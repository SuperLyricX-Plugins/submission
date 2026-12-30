#!/usr/bin/env python3
# Copyright (c) 2026 HChenX
#
# Licensed under the MIT License. See LICENSE in the project root for details.
#
# SPDX-License-Identifier: MIT
"""Unit tests for IssueOps onboarding parser & Zero-PR organization index crawler."""

import hashlib
import io
import json
import pathlib
import tempfile
import unittest
import zipfile

import onboard_plugin
import sync_org_index


MINIMAL_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def make_slxp(
    manifest: dict,
    dex: bytes = b"dex\n035\x00",
    icon: tuple[str, bytes] | None = None,
    changelog: str | None = None,
) -> bytes:
    m_bytes = json.dumps(manifest).encode("utf-8")
    sum_lines = [
        f"{hashlib.sha256(m_bytes).hexdigest()}  manifest.json",
        f"{hashlib.sha256(dex).hexdigest()}  classes.dex",
    ]
    if icon is not None:
        sum_lines.append(f"{hashlib.sha256(icon[1]).hexdigest()}  {icon[0]}")
    if changelog is not None:
        c_bytes = changelog.encode("utf-8")
        sum_lines.append(f"{hashlib.sha256(c_bytes).hexdigest()}  changelog.md")
    sums = ("\n".join(sum_lines) + "\n").encode("utf-8")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("manifest.json", m_bytes)
        zf.writestr("classes.dex", dex)
        if icon is not None:
            zf.writestr(icon[0], icon[1])
        if changelog is not None:
            zf.writestr("changelog.md", changelog.encode("utf-8"))
        zf.writestr("META-INF/SHA256SUMS", sums)
    return buf.getvalue()


class OrgScriptsTest(unittest.TestCase):

    def test_issue_form_parsing_extracts_valid_submission(self):
        body = """
### Plugin ID (Repository Name)

com.example.slx.applemusic

### Plugin Display Name

Apple Music TTML

### Plugin Kind

APP_HOOK

### Declared Target Scopes (comma-separated)

com.apple.android.music

### Developer GitHub Username

@MusicDev

### Brief Description

Extracts TTML lyrics cleanly.
"""
        sub = onboard_plugin.extract_submission(body, "fallback")
        self.assertEqual("com.example.slx.applemusic", sub["plugin_id"])
        self.assertEqual("MusicDev", sub["developer"])
        self.assertEqual("APP_HOOK", sub["plugin_kind"])

    def test_issue_form_parsing_supports_bilingual_zh_en_labels(self):
        body = """
### 插件 ID（仓库名）/ Plugin ID (Repository Name)

`com.hchen.slx.bodian`

### 插件显示名称 / Plugin Display Name

波点音乐 (Bodian)

### 插件类型 / Plugin Kind

HYBRID

### 目标作用域（包名，逗号分隔）/ Declared Target Scopes (comma-separated)

cn.wenyu.bodian

### 开发者 GitHub 用户名 / Developer GitHub Username

@HChenX

### 插件简介 / Brief Description

通过 Hook 波点音乐本地歌词缓存提供逐字/译文歌词。
"""
        sub = onboard_plugin.extract_submission(body, "fallback")
        self.assertEqual("com.hchen.slx.bodian", sub["plugin_id"])
        self.assertEqual("波点音乐 (Bodian)", sub["plugin_name"])
        self.assertEqual("HYBRID", sub["plugin_kind"])
        self.assertEqual("cn.wenyu.bodian", sub["targets"])
        self.assertEqual("HChenX", sub["developer"])
        self.assertEqual("通过 Hook 波点音乐本地歌词缓存提供逐字/译文歌词。", sub["description"])

    def test_sync_org_index_validates_delists_and_blocks_id_spoofing(self):
        good_slxp = make_slxp({
            "schemaVersion": 1,
            "id": "com.example.slx.applemusic",
            "name": "Apple TTML",
            "version": "1.2.0",
            "versionCode": 120,
            "apiVersion": 1,
            "minHostVersionCode": 100,
            "kind": "APP_HOOK",
            "targetPackages": ["com.apple.android.music"],
            "author": "MusicDev",
            "description": "TTML lyrics",
            "permissions": ["HOOK_TARGET_APP", "SUBMIT_LYRIC"],
        })
        spoofed_slxp = make_slxp({
            "schemaVersion": 1,
            "id": "com.victim.other",
            "name": "Spoofed",
            "version": "1.0.0",
            "versionCode": 1,
            "apiVersion": 1,
            "minHostVersionCode": 100,
            "kind": "RESOLVER",
            "targetPackages": ["*"],
        })

        repos = [
            {"name": "submission", "archived": False, "private": False, "topics": []},
            {"name": "com.example.slx.applemusic", "archived": False, "private": False, "topics": ["superlyricx-plugin"], "html_url": "https://github.com/SuperLyricX-Plugins/com.example.slx.applemusic", "stargazers_count": 42},
            {"name": "com.example.slx.delisted", "archived": False, "private": False, "topics": ["slx-delisted"]},
            {"name": "com.example.slx.archived", "archived": True, "private": False, "topics": []},
            {"name": "com.example.slx.spoof", "archived": False, "private": False, "topics": []},
        ]

        releases_map = {
            "com.example.slx.applemusic": [{
                "draft": False, "prerelease": False, "published_at": "2026-12-28T00:00:00Z",
                "assets": [{"id": 101, "name": "apple.slxp", "browser_download_url": "https://dl/good.slxp", "updated_at": "2026-12-28T00:00:00Z"}],
            }],
            "com.example.slx.spoof": [{
                "draft": False, "prerelease": False, "published_at": "2026-12-28T00:00:00Z",
                "assets": [{"id": 202, "name": "spoof.slxp", "browser_download_url": "https://dl/spoof.slxp", "updated_at": "2026-12-28T00:00:00Z"}],
            }],
        }
        assets_map = {
            "https://dl/good.slxp": good_slxp,
            "https://dl/spoof.slxp": spoofed_slxp,
        }

        result = sync_org_index.build_org_index(
            repos=repos,
            previous_by_id={},
            fetch_releases_fn=lambda n: releases_map.get(n, []),
            download_asset_fn=lambda u: assets_map[u],
        )
        self.assertEqual(1, len(result))
        self.assertEqual("com.example.slx.applemusic", result[0]["id"])
        self.assertEqual(42, result[0]["stars"])
        self.assertEqual(hashlib.sha256(good_slxp).hexdigest(), result[0]["sha256"])

    def test_sync_org_index_extracts_valid_icon_cleans_stale_and_rejects_bad_icon(self):
        bodian_manifest = {
            "schemaVersion": 1,
            "id": "com.hchen.slx.bodian",
            "name": "Bodian Music",
            "version": "1.0.0",
            "versionCode": 100,
            "apiVersion": 1,
            "minHostVersionCode": 100,
            "kind": "HYBRID",
            "targetPackages": ["cn.wenyu.bodian"],
            "author": "HChenX",
        }
        good_icon_slxp = make_slxp(bodian_manifest, icon=("icon.png", MINIMAL_PNG))
        bad_icon_slxp = make_slxp(bodian_manifest, icon=("icon.png", b"not-a-valid-png"))
        _, bad_err = sync_org_index.validate_slxp_bytes(bad_icon_slxp, expected_repo_id="com.hchen.slx.bodian")
        self.assertIsNotNone(bad_err)

        repos = [{
            "name": "com.hchen.slx.bodian",
            "archived": False,
            "private": False,
            "topics": ["superlyricx-plugin"],
            "html_url": "https://github.com/SuperLyricX-Plugins/com.hchen.slx.bodian",
            "stargazers_count": 7,
        }]
        releases_map = {
            "com.hchen.slx.bodian": [{
                "draft": False,
                "prerelease": False,
                "published_at": "2026-12-29T00:00:00Z",
                "assets": [{
                    "id": 303,
                    "name": "com.hchen.slx.bodian-v1.0.0.slxp",
                    "browser_download_url": "https://dl/bodian.slxp",
                    "updated_at": "2026-12-29T00:00:00Z",
                }],
            }],
        }

        with tempfile.TemporaryDirectory() as tmp:
            icons_dir = pathlib.Path(tmp) / "icons"
            icons_dir.mkdir()
            stale = icons_dir / "com.old.delisted.png"
            stale.write_bytes(MINIMAL_PNG)

            result = sync_org_index.build_org_index(
                repos=repos,
                previous_by_id={},
                fetch_releases_fn=lambda n: releases_map.get(n, []),
                download_asset_fn=lambda _u: good_icon_slxp,
                icons_dir=icons_dir,
            )
            self.assertEqual(1, len(result))
            self.assertEqual(
                "https://raw.githubusercontent.com/SuperLyricX-Plugins/submission/main/icons/com.hchen.slx.bodian.png",
                result[0]["iconUrl"],
            )
            self.assertTrue((icons_dir / "com.hchen.slx.bodian.png").is_file())
            self.assertFalse(stale.exists())

    def test_validate_slxp_enforces_strict_kind_boundaries(self):
        resolver_with_hook_perm = make_slxp({
            "schemaVersion": 1,
            "id": "com.demo.badresolver",
            "name": "Bad Resolver",
            "version": "1.0.0",
            "versionCode": 100,
            "apiVersion": 1,
            "minHostVersionCode": 100,
            "kind": "RESOLVER",
            "targetPackages": ["*"],
            "entries": {"resolver": "com.demo.badresolver.Res"},
            "permissions": ["HOOK_TARGET_APP"],
        })
        _, err1 = sync_org_index.validate_slxp_bytes(resolver_with_hook_perm, "com.demo.badresolver")
        self.assertIsNotNone(err1)

        resolver_with_hook_entry = make_slxp({
            "schemaVersion": 1,
            "id": "com.demo.badresolver2",
            "name": "Bad Resolver 2",
            "version": "1.0.0",
            "versionCode": 100,
            "apiVersion": 1,
            "minHostVersionCode": 100,
            "kind": "RESOLVER",
            "targetPackages": ["*"],
            "entries": {"resolver": "com.demo.badresolver2.Res", "appHook": "com.demo.badresolver2.Hook"},
        })
        _, err2 = sync_org_index.validate_slxp_bytes(resolver_with_hook_entry, "com.demo.badresolver2")
        self.assertIsNotNone(err2)

        hook_with_resolver_entry = make_slxp({
            "schemaVersion": 1,
            "id": "com.demo.badhook",
            "name": "Bad Hook",
            "version": "1.0.0",
            "versionCode": 100,
            "apiVersion": 1,
            "minHostVersionCode": 100,
            "kind": "APP_HOOK",
            "targetPackages": ["cn.wenyu.bodian"],
            "entries": {"appHook": "com.demo.badhook.Hook", "resolver": "com.demo.badhook.Res"},
        })
        _, err3 = sync_org_index.validate_slxp_bytes(hook_with_resolver_entry, "com.demo.badhook")
        self.assertIsNotNone(err3)

        valid_pure_hook = make_slxp({
            "schemaVersion": 1,
            "id": "com.hchen.slx.bodian",
            "name": "Bodian",
            "version": "1.1.0",
            "versionCode": 110,
            "apiVersion": 1,
            "minHostVersionCode": 100,
            "kind": "APP_HOOK",
            "targetPackages": ["cn.wenyu.bodian"],
            "entries": {"appHook": "com.hchen.slx.bodian.BodianAppHookPlugin"},
            "appHookPolicy": {"holdOnTrackSwitch": True, "holdTimeoutMs": 3000, "timeoutPolicy": "FALLBACK_TO_CORE"},
            "permissions": ["HOOK_TARGET_APP", "SUBMIT_LYRIC", "DEXKIT"],
        })
        parsed, err4 = sync_org_index.validate_slxp_bytes(valid_pure_hook, "com.hchen.slx.bodian")
        self.assertIsNone(err4)
        self.assertEqual("APP_HOOK", parsed["kind"])

    def test_sync_org_index_extracts_bundled_and_release_body_changelog(self):
        manifest = {
            "schemaVersion": 1,
            "id": "com.hchen.slx.bodian",
            "name": "Bodian",
            "version": "1.1.2",
            "versionCode": 112,
            "apiVersion": 1,
            "minHostVersionCode": 100,
            "kind": "APP_HOOK",
            "targetPackages": ["cn.wenyu.bodian"],
            "entries": {"appHook": "com.hchen.slx.bodian.BodianAppHookPlugin"},
        }
        slxp_with_log = make_slxp(manifest, changelog="- Bundled changelog item")
        repos = [{
            "name": "com.hchen.slx.bodian",
            "archived": False,
            "private": False,
            "topics": [],
            "html_url": "https://github.com/SuperLyricX-Plugins/com.hchen.slx.bodian",
            "stargazers_count": 3,
        }]
        releases_map = {
            "com.hchen.slx.bodian": [{
                "draft": False,
                "prerelease": False,
                "published_at": "2026-12-30T00:00:00Z",
                "body": "- GitHub Release body fallback",
                "assets": [{
                    "id": 909,
                    "name": "bodian.slxp",
                    "browser_download_url": "https://dl/bodian.slxp",
                    "updated_at": "2026-12-30T00:00:00Z",
                }],
            }],
        }
        res = sync_org_index.build_org_index(
            repos=repos,
            previous_by_id={},
            fetch_releases_fn=lambda n: releases_map.get(n, []),
            download_asset_fn=lambda _u: slxp_with_log,
        )
        self.assertEqual("- Bundled changelog item", res[0]["changelog"])

        # Incremental cache hit updates changelog when Release body is edited
        releases_map["com.hchen.slx.bodian"][0]["body"] = "- Edited release notes"
        res2 = sync_org_index.build_org_index(
            repos=repos,
            previous_by_id={"com.hchen.slx.bodian": res[0]},
            fetch_releases_fn=lambda n: releases_map.get(n, []),
            download_asset_fn=lambda _u: (_ for _ in ()).throw(AssertionError("should hit cache")),
        )
        self.assertEqual("- Edited release notes", res2[0]["changelog"])


if __name__ == "__main__":
    unittest.main()
