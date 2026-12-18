#!/usr/bin/env python3
"""Rebuild index.json deterministically from packs/*.json."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

DEFAULT_BASE_URL = "https://raw.githubusercontent.com/vanilla2wilight/CielVita-Packs/main/packs"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    args = parser.parse_args()

    packs_dir = args.root / "packs"
    pack_files = sorted(packs_dir.glob("*.json"))
    manifests = []

    for pf in pack_files:
        raw_bytes = pf.read_bytes()
        data = json.loads(raw_bytes.decode("utf-8"))
        pack_id = data["id"]
        manifests.append({
            "id": pack_id,
            "name": data["name"],
            "localizedNames": data.get("localizedNames", {}),
            "brandAliases": data.get("brandAliases", []),
            "region": data["region"],
            "language": data["language"],
            "category": data["category"],
            "version": data["version"],
            "sourceUpdatedAt": data["sourceUpdatedAt"],
            "sourceAttribution": data["sourceAttribution"],
            "sourceURL": data["sourceURL"],
            "itemCount": len(data["items"]),
            "sizeBytes": len(raw_bytes),
            "sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "downloadURL": f"{args.base_url.rstrip('/')}/{pf.name}",
        })

    index_payload = {
        "schemaVersion": 1,
        "catalogId": "cielvita-official",
        "catalogName": "Ciel Vita Public Nutrition Packs",
        "updatedAt": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "packs": manifests,
    }

    out = args.root / "index.json"
    out.write_text(json.dumps(index_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Rebuilt {out} with {len(manifests)} packs.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
