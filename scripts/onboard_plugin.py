#!/usr/bin/env python3
# Copyright (c) 2026 HChenX
#
# Licensed under the MIT License. See LICENSE in the project root for details.
#
# SPDX-License-Identifier: MIT
"""IssueOps onboarding script: creates Org/<plugin-id> from template and grants developer maintain access."""

import json
import os
import re
import sys
import urllib.error
import urllib.request

PLUGIN_ID_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$")
GH_USER_RE = re.compile(r"^[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?$")
RESERVED_REPOS = {"submission", "plugins", ".github", "template", "superlyricx-plugin-template"}


def parse_issue_form(body: str) -> dict[str, str]:
    """Parses GitHub Issue Form markdown (`### Heading\\n\\nValue`) into a dict."""
    fields: dict[str, str] = {}
    current_key: str | None = None
    buf: list[str] = []

    for line in body.splitlines():
        if line.startswith("### "):
            if current_key is not None:
                fields[current_key] = "\n".join(buf).strip()
            current_key = line[4:].strip()
            buf = []
        elif current_key is not None:
            buf.append(line)

    if current_key is not None:
        fields[current_key] = "\n".join(buf).strip()
    return fields


def _first_field(fields: dict[str, str], keys: tuple[str, ...], default: str = "") -> str:
    for key in keys:
        val = fields.get(key)
        if val is not None and val.strip():
            return val.strip()
    return default


def extract_submission(body: str, fallback_user: str) -> dict[str, str]:
    fields = parse_issue_form(body)
    plugin_id = _first_field(
        fields,
        (
            "插件 ID（仓库名）/ Plugin ID (Repository Name)",
            "Plugin ID (Repository Name)",
        ),
    ).strip("`")
    plugin_name = _first_field(
        fields,
        (
            "插件显示名称 / Plugin Display Name",
            "Plugin Display Name",
        ),
    )
    plugin_kind = _first_field(
        fields,
        (
            "插件类型 / Plugin Kind",
            "Plugin Kind",
        ),
        default="RESOLVER",
    ).upper()
    targets = _first_field(
        fields,
        (
            "目标作用域（包名，逗号分隔）/ Declared Target Scopes (comma-separated)",
            "Declared Target Scopes (comma-separated)",
        ),
    )
    dev_user = _first_field(
        fields,
        (
            "开发者 GitHub 用户名 / Developer GitHub Username",
            "Developer GitHub Username",
        ),
        default=fallback_user,
    ).lstrip("@")
    raw_desc = _first_field(
        fields,
        (
            "插件简介 / Brief Description",
            "Brief Description",
        ),
    )
    description = raw_desc.splitlines()[0].strip() if raw_desc else ""

    if not PLUGIN_ID_RE.match(plugin_id) or plugin_id.lower() in RESERVED_REPOS:
        raise ValueError(f"Invalid or reserved Plugin ID: '{plugin_id}'")
    if not GH_USER_RE.match(dev_user):
        raise ValueError(f"Invalid GitHub username: '{dev_user}'")
    if plugin_kind not in ("APP_HOOK", "RESOLVER", "HYBRID"):
        raise ValueError(f"Invalid plugin kind: '{plugin_kind}'")

    return {
        "plugin_id": plugin_id,
        "plugin_name": plugin_name or plugin_id,
        "plugin_kind": plugin_kind,
        "targets": targets,
        "developer": dev_user,
        "description": description[:200],
    }


def gh_request(method: str, url: str, token: str, payload: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "SuperLyricX-Org-Onboarder",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub API {method} {url} failed ({err.code}): {raw}") from err


def main() -> int:
    token = os.environ.get("ORG_ADMIN_TOKEN", "").strip()
    org = os.environ.get("ORG_NAME", "SuperLyricX-Plugins").strip()
    template_owner = os.environ.get("TEMPLATE_OWNER", "HChenX").strip()
    template_repo = os.environ.get("TEMPLATE_REPO", "SuperLyricX-Plugin-Template").strip()
    hub_repo = os.environ.get("GITHUB_REPOSITORY", f"{org}/submission").strip()
    issue_number = os.environ.get("ISSUE_NUMBER", "").strip()
    issue_body = os.environ.get("ISSUE_BODY", "")
    issue_author = os.environ.get("ISSUE_AUTHOR", "")

    if not token or not issue_number:
        print("ORG_ADMIN_TOKEN and ISSUE_NUMBER are required.", file=sys.stderr)
        return 1

    try:
        sub = extract_submission(issue_body, issue_author)
    except ValueError as exc:
        gh_request(
            "POST",
            f"https://api.github.com/repos/{hub_repo}/issues/{issue_number}/comments",
            token,
            {"body": f"Onboarding rejected automatically: {exc}"},
        )
        return 1

    repo_name = sub["plugin_id"]
    desc = f"[SuperLyricX {sub['plugin_kind']}] {sub['plugin_name']} - {sub['description']}".strip(" -")

    # 1. Create repository under Org from official template (fallback to empty repo if template flag isn't enabled)
    try:
        gh_request(
            "POST",
            f"https://api.github.com/repos/{template_owner}/{template_repo}/generate",
            token,
            {
                "owner": org,
                "name": repo_name,
                "description": desc[:250],
                "private": False,
                "include_all_branches": False,
            },
        )
    except RuntimeError:
        gh_request(
            "POST",
            f"https://api.github.com/orgs/{org}/repos",
            token,
            {
                "name": repo_name,
                "description": desc[:250],
                "private": False,
                "has_issues": True,
                "auto_init": True,
            },
        )

    # 2. Tag with discovery topics
    gh_request(
        "PUT",
        f"https://api.github.com/repos/{org}/{repo_name}/topics",
        token,
        {"names": ["superlyricx-plugin", f"slx-{sub['plugin_kind'].lower().replace('_', '-')}"]},
    )

    # 3. Grant submitting developer `maintain` access (can push, tag, publish releases; cannot delete repo)
    gh_request(
        "PUT",
        f"https://api.github.com/repos/{org}/{repo_name}/collaborators/{sub['developer']}",
        token,
        {"permission": "maintain"},
    )

    # 4. Comment onboarding details & close issue
    comment = (
        f"Repository created: https://github.com/{org}/{repo_name}\n\n"
        f"@{sub['developer']} has been invited with **`maintain`** permission.\n\n"
        f"### Next Steps\n"
        f"1. Accept the GitHub repository invitation.\n"
        f"2. Update `slxp-plugin-manifest.json` so `\"id\": \"{repo_name}\"` matches the repository name.\n"
        f"3. Push a version tag (e.g. `v1.0.0`) or publish a GitHub Release containing the `.slxp` asset.\n"
        f"4. Your release will be validated and published to `index.json` automatically—no PR required!"
    )
    gh_request(
        "POST",
        f"https://api.github.com/repos/{hub_repo}/issues/{issue_number}/comments",
        token,
        {"body": comment},
    )
    gh_request(
        "PATCH",
        f"https://api.github.com/repos/{hub_repo}/issues/{issue_number}",
        token,
        {"state": "closed"},
    )
    print(f"Onboarded {org}/{repo_name} for @{sub['developer']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
