#!/usr/bin/env python3
"""Build packs/matsuya.json from extracted Matsuya 2026-12-15 official nutrition PDF JSON."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

PACK_ID = "matsuya"
SOURCE_URL = "https://www.matsuyafoods.co.jp/matsuya/pdf/261215_nutritional_matsuya.pdf"
SOURCE_DATE = "2026-12-15"

# Clean Simplified Chinese aliases for popular Matsuya staples
ZH_ALIASES: list[tuple[str, str]] = [
    ("牛めし(小盛)", "牛肉饭 (小份)"),
    ("牛めし(並盛)", "牛肉饭 (中份)"),
    ("牛めし(あたま大盛)", "牛肉饭 (多肉)"),
    ("牛めし(大盛)", "牛肉饭 (大份)"),
    ("牛めし(特盛)", "牛肉饭 (特大份)"),
    ("ねぎたま牛めし", "葱花温泉蛋牛肉饭"),
    ("鬼おろしポン酢牛めし", "萝卜泥柚子醋牛肉饭"),
    ("チーズ牛めし", "芝士牛肉饭"),
    ("キムチ牛めし", "泡菜牛肉饭"),
    ("創業ビーフカレー", "创业牛肉咖喱"),
    ("チーズ創業ビーフカレー", "芝士牛肉咖喱"),
    ("創業ビーフカレギュウ", "牛肉咖喱双拼饭"),
    ("ハンバーグ創業ビーフカレー", "汉堡排牛肉咖喱"),
    ("キムカル丼", "泡菜烤肉饭"),
    ("牛ビビン丼", "牛肉石锅拌饭"),
    ("松屋の牛焼肉丼", "松屋牛烧肉饭"),
    ("豚ロースネギ塩丼", "葱盐猪排饭"),
    ("牛焼肉定食", "牛烧肉定食"),
    ("カルビ焼肉定食", "牛五花烧肉定食"),
    ("ブラウンソースハンバーグ定食", "浓汁汉堡排定食"),
    ("ブラウンソースエッグハンバーグ定食", "煎蛋浓汁汉堡排定食"),
    ("豚汁", "猪肉味噌汤"),
    ("みそ汁", "味噌汤"),
]


def infer_group(name: str) -> str:
    if "朝" in name or "ソーセージエッグ" in name or "玉子かけ" in name or "焼鮭" in name:
        return "早餐"
    if "定食" in name:
        return "定食"
    if "カレー" in name:
        return "咖喱"
    if "牛めし" in name or "丼" in name:
        return "盖饭"
    if "汁" in name or "スープ" in name:
        return "汤品"
    return "单品与配菜"


def infer_category(name: str) -> tuple[str, str | None]:
    if name in ("みそ汁", "豚汁", "豆腐入り味噌汁"):
        return "drink", "soup"
    if "ビール" in name or "ハイボール" in name or "お茶" in name or "オレンジ" in name or "コーラ" in name:
        return "drink", "other"
    return "food", None


def infer_variant(name: str) -> str | None:
    for v in ("小盛", "並盛", "あたま大盛", "大盛", "特盛", "MEGA盛り", "ダブル", "トリプル"):
        if v in name:
            return v
    return None


def build_pack(raw_rows: list[dict[str, Any]]) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    seen_names: set[str] = set()

    for idx, row in enumerate(raw_rows):
        name = row["name"].strip()
        # Exclude Okinawa regional duplicates to keep nationwide standard menu clean
        if "沖縄" in name:
            continue
        norm_key = re.sub(r"[（()）\s]", "", name)
        if norm_key in seen_names:
            continue
        seen_names.add(norm_key)

        kcal = float(row["kcal"])
        protein = float(row["proteinG"])
        fat = float(row["fatG"])
        carbs = float(row["carbsG"])
        salt_g = float(row["saltG"])
        sodium_mg = int(round(salt_g * 393.4))

        # Skip pure zero-cal condiments/water or malformed rows
        if kcal < 0 or protein < 0 or fat < 0 or carbs < 0:
            continue

        cat, bev_kind = infer_category(name)
        variant = infer_variant(name)

        aliases: list[str] = []
        for jp_key, zh_name in ZH_ALIASES:
            if name == jp_key:
                aliases.append(zh_name)
                break
            if jp_key in ("豚汁", "みそ汁") and ("定食" in name or "セット" in name):
                continue
            if jp_key in name and "(" not in jp_key:
                suffix = f" ({variant})" if variant else ""
                aliases.append(f"{zh_name}{suffix}")
                break

        item: dict[str, Any] = {
            "id": f"{PACK_ID}:p{row['page']}:{idx + 1}",
            "name": name,
            "category": cat,
            "group": infer_group(name),
            "basisUnit": "serving",
            "servingDescription": f"1份 ({variant})" if variant else "1份",
            "caloriesKcal": int(round(kcal)),
            "proteinG": round(protein, 1),
            "carbsG": round(carbs, 1),
            "fatG": round(fat, 1),
            "sodiumMg": sodium_mg,
            "notes": f"松屋官方营养成分表（2026-12-15，食盐相当量 {salt_g}g）",
            "sourceRef": f"pdf:page-{row['page']}",
        }
        if variant:
            item["variant"] = variant
        if aliases:
            item["aliases"] = aliases
        if bev_kind:
            item["beverageKind"] = bev_kind
        items.append(item)

    return {
        "schemaVersion": 1,
        "id": PACK_ID,
        "name": "松屋",
        "localizedNames": {
            "zh-Hans": "松屋",
            "zh-Hant": "松屋",
            "en": "Matsuya",
        },
        "brandAliases": ["松屋", "Matsuya", "松屋フーズ"],
        "region": "JP",
        "language": "ja",
        "category": "fast-food",
        "version": SOURCE_DATE.replace("-", "."),
        "sourceUpdatedAt": SOURCE_DATE,
        "sourceAttribution": "数据整理自松屋官方公开营养成分表（2026年12月15日版），仅供参考。",
        "sourceURL": SOURCE_URL,
        "items": items,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-json", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    raw_rows = json.loads(args.input_json.read_text(encoding="utf-8"))
    pack = build_pack(raw_rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(pack['items'])} items to {args.output} ({args.output.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
