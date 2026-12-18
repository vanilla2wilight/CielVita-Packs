#!/usr/bin/env python3
"""Validate all nutrition packs and index.json integrity + Atwater energy consistency."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

VALID_CATEGORIES = {"food", "drink"}
VALID_BASIS_UNITS = {"serving", "100g", "100ml"}
VALID_BEVERAGE_KINDS = {"water", "electrolyte", "tea", "coffee", "milk", "soup", "soda", "juice", "other"}
VALID_PACK_CATEGORIES = {"fast-food", "chinese-dining", "coffee-tea", "convenience", "bakery", "grocery", "other"}


def validate_pack(path: Path) -> tuple[list[str], list[str], dict]:
    errors: list[str] = []
    warnings: list[str] = []
    raw_bytes = path.read_bytes()
    data = json.loads(raw_bytes.decode("utf-8"))

    if data.get("schemaVersion") != 1:
        errors.append(f"{path.name}: schemaVersion must be 1")
    for req in ("id", "name", "brandAliases", "region", "language", "category", "version", "sourceUpdatedAt", "sourceAttribution", "sourceURL", "items"):
        if req not in data or data[req] in (None, "", []):
            errors.append(f"{path.name}: missing required top-level field '{req}'")

    if data.get("category") not in VALID_PACK_CATEGORIES:
        errors.append(f"{path.name}: invalid pack category {data.get('category')!r}")

    seen_ids: set[str] = set()
    items = data.get("items") or []
    for idx, item in enumerate(items):
        iid = item.get("id", f"<missing@{idx}>")
        if iid in seen_ids:
            errors.append(f"{path.name}: duplicate item id {iid!r}")
        seen_ids.add(iid)

        name = (item.get("name") or "").strip()
        if not name:
            errors.append(f"{path.name}: item {iid} has empty name")

        if item.get("category") not in VALID_CATEGORIES:
            errors.append(f"{path.name}: item {iid} invalid category {item.get('category')!r}")
        if item.get("basisUnit") not in VALID_BASIS_UNITS:
            errors.append(f"{path.name}: item {iid} invalid basisUnit {item.get('basisUnit')!r}")
        if item.get("beverageKind") is not None and item.get("beverageKind") not in VALID_BEVERAGE_KINDS:
            errors.append(f"{path.name}: item {iid} invalid beverageKind {item.get('beverageKind')!r}")

        kcal = item.get("caloriesKcal")
        p = item.get("proteinG")
        c = item.get("carbsG")
        f = item.get("fatG")
        for fname, val in (("caloriesKcal", kcal), ("proteinG", p), ("carbsG", c), ("fatG", f)):
            if not isinstance(val, (int, float)) or val < 0:
                errors.append(f"{path.name}: item {iid} ({name}) invalid {fname}={val!r}")

        if all(isinstance(v, (int, float)) for v in (kcal, p, c, f)):
            # Sanity bounds
            if item.get("basisUnit") in ("100g", "100ml") and kcal > 950:
                errors.append(f"{path.name}: item {iid} ({name}) impossible per-100g kcal={kcal}")
            atwater = 4.0 * p + 4.0 * c + 9.0 * f
            diff = abs(kcal - atwater)
            rel = diff / max(atwater, 1.0)
            # Flag noticeable Atwater divergence (>25 kcal AND >20% relative) as warning for human audit
            if diff > 25 and rel > 0.20:
                warnings.append(
                    f"{path.name}: Atwater diff on {iid} ({name}): reported={kcal} kcal vs 4P+4C+9F={atwater:.1f} "
                    f"(P={p}, C={c}, F={f})"
                )

    stats = {
        "id": data.get("id"),
        "itemCount": len(items),
        "sizeBytes": len(raw_bytes),
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
    }
    return errors, warnings, stats


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args()

    packs_dir = args.root / "packs"
    index_path = args.root / "index.json"
    all_errors: list[str] = []
    all_warnings: list[str] = []
    pack_stats: dict[str, dict] = {}

    for pf in sorted(packs_dir.glob("*.json")):
        errs, warns, st = validate_pack(pf)
        all_errors.extend(errs)
        all_warnings.extend(warns)
        pack_stats[st["id"]] = st
        print(f"[PACK] {pf.name}: {st['itemCount']} items, {st['sizeBytes']:,} bytes, sha256={st['sha256'][:12]}...")

    if not index_path.exists():
        all_errors.append("index.json missing")
    else:
        idx = json.loads(index_path.read_text(encoding="utf-8"))
        if idx.get("schemaVersion") != 1:
            all_errors.append("index.json: schemaVersion must be 1")
        for entry in idx.get("packs") or []:
            pid = entry.get("id")
            st = pack_stats.get(pid)
            if not st:
                all_errors.append(f"index.json: references missing pack '{pid}'")
                continue
            for field in ("itemCount", "sizeBytes", "sha256"):
                if entry.get(field) != st[field]:
                    all_errors.append(f"index.json: mismatch on {pid}.{field}: index={entry.get(field)} disk={st[field]}")

    if all_warnings:
        print(f"\nWarnings ({len(all_warnings)}):")
        for w in all_warnings[:30]:
            print("  WARN:", w)
        if len(all_warnings) > 30:
            print(f"  ... and {len(all_warnings) - 30} more warnings")

    if all_errors:
        print(f"\nERRORS ({len(all_errors)}):", file=sys.stderr)
        for e in all_errors:
            print("  ERROR:", e, file=sys.stderr)
        return 1

    print("\nALL VALIDATIONS PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
