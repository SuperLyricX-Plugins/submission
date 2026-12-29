#!/usr/bin/env python3
# Copyright (c) 2026 HChenX
#
# Licensed under the MIT License. See LICENSE in the project root for details.
#
# SPDX-License-Identifier: MIT
"""Automatically apply or verify SPDX copyright headers on Python scripts."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

CANONICAL_HEADER = (
    "# Copyright (c) 2026 HChenX\n"
    "#\n"
    "# Licensed under the MIT License. See LICENSE in the project root for details.\n"
    "#\n"
    "# SPDX-License-Identifier: MIT\n"
)

EXISTING_HEADER_RE = re.compile(
    r"\A(?:#[^\n]*\n)*(?:#[^\n]*(?:SPDX-License-Identifier|Copyright\s*\([cC]\))[^\n]*\n)(?:#[^\n]*\n)*\n*"
)


def process_file(path: Path, apply_changes: bool) -> bool:
    """Return True if file already matches (or was updated when apply_changes=True)."""
    raw = path.read_text(encoding="utf-8")
    line_sep = "\r\n" if "\r\n" in raw else "\n"
    normalized = raw.lstrip("\ufeff").replace("\r\n", "\n")

    shebang = ""
    rest = normalized
    if rest.startswith("#!"):
        nl = rest.find("\n")
        if nl != -1:
            shebang = rest[: nl + 1]
            rest = rest[nl + 1 :]
        else:
            shebang = rest + "\n"
            rest = ""

    if rest.startswith(CANONICAL_HEADER):
        return True

    if not apply_changes:
        return False

    body = EXISTING_HEADER_RE.sub("", rest, count=1).lstrip("\n")
    updated = f"{shebang}{CANONICAL_HEADER}{body}".replace("\n", line_sep)
    path.write_text(updated, encoding="utf-8")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply or check SPDX copyright headers on Python files.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--apply", action="store_true", help="Insert or update missing/mismatched headers.")
    mode.add_argument("--check", action="store_true", help="Exit non-zero if any Python file lacks the header.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Repository root directory (default: parent of scripts/).",
    )
    args = parser.parse_args()

    scripts_dir = args.root / "scripts"
    py_files = sorted(
        p for p in scripts_dir.rglob("*.py")
        if "__pycache__" not in p.parts
    )

    if args.apply:
        updated = 0
        for p in py_files:
            before = p.read_text(encoding="utf-8")
            process_file(p, apply_changes=True)
            if p.read_text(encoding="utf-8") != before:
                updated += 1
        print(f"Updated license headers on {updated} / {len(py_files)} Python file(s).")
        return 0

    violations = [p for p in py_files if not process_file(p, apply_changes=False)]
    if violations:
        print("Missing or mismatched license header in:", file=sys.stderr)
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        print("Run 'python scripts/license_headers.py --apply' to fix automatically.", file=sys.stderr)
        return 1

    print(f"Verified license headers on {len(py_files)} Python file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
