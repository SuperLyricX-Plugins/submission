#!/usr/bin/env python3
"""Aggregates plugins/*/plugin.json into the root index.json file."""

import datetime
import json
import pathlib


DISCLAIMER = (
    "All third-party plugins execute third-party code outside SuperLyricX core control. "
    "Inspect source repositories and assess risks yourself before installing."
)


def main() -> int:
    root = pathlib.Path(__file__).resolve().parent.parent
    plugins_dir = root / "plugins"
    items = []
    if plugins_dir.is_dir():
        for plugin_json in sorted(plugins_dir.glob("*/plugin.json")):
            data = json.loads(plugin_json.read_text(encoding="utf-8"))
            items.append(data)

    items.sort(key=lambda item: (item.get("name", "").lower(), item.get("id", "")))
    index = {
        "schemaVersion": 1,
        "generatedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "disclaimer": DISCLAIMER,
        "plugins": items,
    }
    (root / "index.json").write_text(
        json.dumps(index, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Generated index.json with {len(items)} plugin(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
