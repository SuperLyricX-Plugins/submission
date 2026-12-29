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
import unittest
import zipfile

import onboard_plugin
import sync_org_index


def make_slxp(manifest: dict, dex: bytes = b"dex\n035\x00") -> bytes:
    m_bytes = json.dumps(manifest).encode("utf-8")
    sums = (
        f"{hashlib.sha256(m_bytes).hexdigest()}  manifest.json\n"
        f"{hashlib.sha256(dex).hexdigest()}  classes.dex\n"
    ).encode("utf-8")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("manifest.json", m_bytes)
        zf.writestr("classes.dex", dex)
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


if __name__ == "__main__":
    unittest.main()
