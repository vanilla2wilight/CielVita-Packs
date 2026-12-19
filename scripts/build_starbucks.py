#!/usr/bin/env python3
"""Build packs/starbucks.json from extracted Starbucks 2026-11 Core Beverage & Food JSON."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

PACK_ID = "starbucks"
BEV_SOURCE_URL = "https://www.starbucks.co.uk/sites/starbucks-uk-pwa/files/2026-11/HOL_26_UK_AllergenBook_CORE_BEVERAGE_v04.pdf"
FOOD_SOURCE_URL = "https://www.starbucks.co.uk/sites/starbucks-uk-pwa/files/2026-11/HOL26_UK_AllergenBook_CORE_FOOD_v04.pdf"
SOURCE_DATE = "2026-11-26"

# Standard Starbucks cup volumes in ml
CUP_VOLUME_ML: dict[str, int] = {
    "Short": 236,
    "Tall": 355,
    "Grande": 473,
    "Venti": 591,
    "Solo": 30,
    "Doppio": 60,
    "Single": 30,
    "Double": 60,
}

SIZE_ZH: dict[str, str] = {
    "Short": "小杯",
    "Tall": "中杯",
    "Grande": "大杯",
    "Venti": "超大杯",
    "Solo": "单份",
    "Doppio": "双份",
    "Single": "单份",
    "Double": "双份",
}

SIZE_VARIANT: dict[str, str] = {
    "Short": "小",
    "Tall": "中",
    "Grande": "大",
    "Venti": "超大",
}

GROUP_ZH: dict[str, str] = {
    "Espresso": "浓缩咖啡",
    "Iced Coffee": "冰咖啡",
    "Mocha & Chocolate": "摩卡与巧克力",
    "Hot Teas": "热茶饮",
    "Iced Teas & Starbucks Refresha® Drink": "冰茶与星沁爽",
    "Frappuccino® Blended Beverage": "星冰乐",
    "Protein Beverages": "高蛋白饮品",
}

# Canonical Simplified Chinese mapping for core Starbucks drink bases
DRINK_BASE_ZH: dict[str, tuple[str, list[str]]] = {
    "Americano": ("美式咖啡", ["热美式", "美式", "Caffe Americano"]),
    "Iced Americano": ("冰美式咖啡", ["冰美式"]),
    "Caffe Latte": ("拿铁", ["热拿铁", "咖啡拿铁", "Caffè Latte", "Latte"]),
    "Iced Caffe Latte": ("冰拿铁", ["冰咖啡拿铁", "Iced Latte"]),
    "Cappuccino": ("卡布奇诺", ["热卡布奇诺"]),
    "Iced Cappuccino": ("冰卡布奇诺", []),
    "Flat White": ("馥芮白", ["澳白", "平白咖啡"]),
    "Iced Flat White": ("冰馥芮白", ["冰澳白"]),
    "Caramel Macchiato": ("焦糖玛奇朵", ["热焦糖玛奇朵"]),
    "Iced Caramel Macchiato": ("冰焦糖玛奇朵", []),
    "Caffe Mocha": ("摩卡", ["热摩卡", "咖啡摩卡"]),
    "Iced Caffe Mocha": ("冰摩卡", ["冰咖啡摩卡"]),
    "White Chocolate Mocha": ("白巧克力摩卡", ["白摩卡"]),
    "Iced White Chocolate Mocha": ("冰白巧克力摩卡", ["冰白摩卡"]),
    "Classic Hot Chocolate": ("经典热巧克力", ["热巧克力", "热可可"]),
    "Signature Hot Chocolate": ("经典热巧克力", ["热巧克力"]),
    "Cold Brew": ("冷萃咖啡", ["冷萃", "冰冷萃"]),
    "Cold Brew Coffee": ("冷萃咖啡", ["冷萃"]),
    "Vanilla Sweet Cream Cold Brew": ("香草甜奶油冷萃", ["甜奶油冷萃"]),
    "Matcha Green Tea Latte": ("抹茶拿铁", ["热抹茶拿铁"]),
    "Iced Matcha Green Tea Latte": ("冰抹茶拿铁", []),
    "Chai Tea Latte": ("红茶拿铁", ["印度红茶拿铁", "柴茶拿铁"]),
    "Iced Chai Tea Latte": ("冰红茶拿铁", []),
    "Espresso": ("浓缩咖啡", ["意式浓缩"]),
    "Espresso Macchiato": ("浓缩玛奇朵", []),
    "Cortado": ("可塔朵", []),
    "Caramel Frappuccino®": ("焦糖星冰乐", ["焦糖咖啡星冰乐"]),
    "Coffee Frappuccino®": ("咖啡星冰乐", []),
    "Java Chip Frappuccino®": ("摩卡可可碎片星冰乐", ["可可碎片星冰乐"]),
    "Mocha Frappuccino®": ("摩卡星冰乐", []),
    "Matcha Green Tea Cream Frappuccino®": ("抹茶星冰乐", ["抹茶可可星冰乐"]),
    "Vanilla Cream Frappuccino®": ("香草风味星冰乐", ["香草星冰乐"]),
    "Strawberries & Cream Frappuccino®": ("草莓风味星冰乐", ["草莓星冰乐"]),
    "Cookies & Cream Frappuccino®": ("奥利奥星冰乐", ["曲奇星冰乐"]),
    "White Chocolate Cream Frappuccino®": ("白巧克力星冰乐", []),
    "Chocolate Cream Frappuccino®": ("巧克力星冰乐", []),
    "Iced Brown Sugar Oat Shaken Espresso": ("冰震浓缩燕麦拿铁", ["黑糖燕麦冰震浓缩"]),
    "Iced Shaken Espresso": ("冰震浓缩", []),
    "Mango Dragonfruit Starbucks Refresha® Drink": ("芒果火龙果星沁爽", ["火龙果星沁爽"]),
    "Strawberry Acai Starbucks Refresha® Drink": ("草莓巴西莓星沁爽", ["草莓星沁爽"]),
    "Pink Coconut Starbucks Refresha® Drink": ("粉粉生椰星沁爽", ["粉色星沁爽"]),
    "Dragon Coconut Starbucks Refresha® Drink": ("火龙果生椰星沁爽", []),
}

# Milk build filter: keep clean core milk options (Standard/Whole, Oat, Skimmed)
KEEP_MILK_SUFFIXES: dict[str, tuple[str, str]] = {
    "whole milk": ("", "全脂奶"),
    "oat drink": ("燕麦", "燕麦奶"),
    "skimmed milk": ("脱脂", "脱脂奶"),
}


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:56] or "item"


def infer_beverage_kind(section: str, base_name: str) -> str:
    low = base_name.lower()
    if any(k in low for k in ("tea", "matcha", "chai", "earl grey", "chamomile", "mint", "hibiscus")):
        return "tea"
    if "hot chocolate" in low or ("chocolate" in low and "mocha" not in low and "espresso" not in low and "coffee" not in low and "java" not in low):
        return "milk"
    if "refresha" in low or "lemonade" in low:
        return "juice"
    if "cream frappuccino" in low:
        return "milk"
    if section in ("Espresso", "Iced Coffee", "Mocha & Chocolate", "Protein Beverages") or any(k in low for k in ("coffee", "espresso", "latte", "americano", "cappuccino", "mocha", "macchiato", "flat white", "brew", "frappuccino", "cortado", "aerocano")):
        return "coffee"
    return "other"


def split_milk_variant(raw_product: str) -> tuple[str, str | None]:
    # Strip trailing "(Standard Build)" noise
    cleaned = re.sub(r"\s*\(Standard Build\)\s*", "", raw_product, flags=re.I).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if " - " in cleaned:
        base, milk = cleaned.rsplit(" - ", 1)
        return base.strip(), milk.strip().lower()
    return cleaned, None


def build_pack(raw_bundle: dict[str, Any]) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for row in raw_bundle.get("beverages", []):
        section = row["section"]
        if section == "Seasonal":
            continue
        size = row["size"]
        if size not in ("Tall", "Grande", "Venti", "Short", "Solo", "Doppio"):
            continue

        base_name, milk = split_milk_variant(row["product"])
        if milk is not None and milk not in KEEP_MILK_SUFFIXES:
            continue
        # Only keep Tall/Grande/Venti for milk variants (Short only for non-milk or whole milk classics)
        if size == "Short" and milk not in (None, "whole milk"):
            continue
        # Skip obscure milk permutations for non-classic drinks (keep oat/skimmed for major classics, whole for all)
        is_major_classic = base_name in DRINK_BASE_ZH
        if milk in ("oat drink", "skimmed milk") and not is_major_classic:
            continue

        kcal = float(row["kcal"])
        protein = float(row["proteinG"])
        carbs = float(row["carbsG"])
        fat = float(row["fatG"])
        fibre = float(row["fibreG"])
        sugars = float(row["sugarsG"])
        salt_g = float(row["saltG"])
        caffeine = int(round(float(row["caffeineMg"])))
        sodium_mg = int(round(salt_g * 393.4))

        # Sanity guard
        if kcal < 0 or protein < 0 or carbs < 0 or fat < 0:
            continue

        size_zh = SIZE_ZH.get(size, size)
        vol_ml = CUP_VOLUME_ML.get(size, 355)
        milk_prefix, milk_note = KEEP_MILK_SUFFIXES.get(milk, ("", "")) if milk else ("", "")

        if base_name in DRINK_BASE_ZH:
            zh_base, extra_aliases = DRINK_BASE_ZH[base_name]
            zh_with_milk = f"{milk_prefix}{zh_base}" if (milk_prefix and milk_prefix not in zh_base) else zh_base
            display_name = f"{zh_with_milk} ({size_zh})"
        else:
            en_with_milk = f"{base_name} ({milk_note})" if milk_note and milk != "whole milk" else base_name
            display_name = f"{en_with_milk} ({size_zh})"
            extra_aliases = []

        item_id = f"{PACK_ID}:bev:{slugify(base_name)}:{slugify(milk or 'std')}:{size.lower()}"
        if item_id in seen_ids:
            continue
        seen_ids.add(item_id)

        aliases: list[str] = []
        def add_alias(a: str) -> None:
            a = a.strip()
            if a and a != display_name and a not in aliases:
                aliases.append(a)

        if milk_prefix:
            en_milk_tag = "Oat" if milk == "oat drink" else "Skimmed"
            add_alias(f"{en_milk_tag} {base_name} {size}")
            if base_name in DRINK_BASE_ZH:
                zh_base = DRINK_BASE_ZH[base_name][0]
                add_alias(f"{milk_prefix}{zh_base}{size_zh}")
                add_alias(f"{size_zh}{milk_prefix}{zh_base}")
        else:
            add_alias(f"{base_name} {size}")
            add_alias(f"{base_name} ({size})")
            if base_name in DRINK_BASE_ZH:
                zh_base = DRINK_BASE_ZH[base_name][0]
                add_alias(f"{zh_base}{size_zh}")
                add_alias(f"{size_zh}{zh_base}")
                for ex in extra_aliases:
                    add_alias(f"{ex} ({size_zh})")
                    add_alias(f"{ex}{size_zh}")
                    add_alias(f"{size_zh}{ex}")

        scale = 100.0 / float(vol_ml)
        note_parts = ["星巴克 2026-11 官方核心饮品表"]
        if milk_note:
            note_parts.append(milk_note)
        if caffeine > 0:
            note_parts.append(f"咖啡因约 {caffeine}mg")

        item: dict[str, Any] = {
            "id": item_id,
            "name": display_name,
            "category": "drink",
            "group": GROUP_ZH.get(section, section),
            "basisUnit": "serving",
            "servingDescription": f"{size_zh}/{size} (约{vol_ml}ml)",
            "servingAmount": float(vol_ml),
            "servingUnit": "ml",
            "caloriesKcal": int(round(kcal)),
            "proteinG": round(protein, 1),
            "carbsG": round(carbs, 1),
            "fatG": round(fat, 1),
            "sodiumMg": sodium_mg,
            "fiberG": round(fibre, 1),
            "sugarG": round(sugars, 1),
            "per100CaloriesKcal": round(kcal * scale, 1),
            "per100ProteinG": round(protein * scale, 1),
            "per100CarbsG": round(carbs * scale, 1),
            "per100FatG": round(fat * scale, 1),
            "beverageKind": infer_beverage_kind(section, base_name),
            "caffeineMg": caffeine,
            "notes": " · ".join(note_parts),
            "sourceRef": f"bev-pdf:page-{row['page']}",
        }
        if size in SIZE_VARIANT:
            item["variant"] = SIZE_VARIANT[size]
        if aliases:
            item["aliases"] = aliases
        items.append(item)

    # Also add clean core Bakery/Breakfast food items
    FOOD_ZH: dict[str, str] = {
        "Butter Croissant": "黄油可颂",
        "All-Butter Croissant (Freshly Baked)": "法式黄油可颂",
        "Almond Croissant": "杏仁可颂",
        "Pain au Chocolat": "巧克力丹麦酥",
        "Blueberry Muffin": "蓝莓马芬",
        "Triple Chocolate Muffin": "三重巧克力马芬",
        "Cinnamon Swirl": "肉桂卷",
        "Banana Bread": "香蕉蛋糕",
        "Lemon Loaf Cake": "柠檬磅蛋糕",
        "Carrot Cake": "胡萝卜蛋糕",
        "Cookies & Cream Brownie": "奥利奥布朗尼",
    }
    for frow in raw_bundle.get("foods", []):
        if frow["section"] == "Seasonal Menu":
            continue
        raw_name = frow["product"]
        # Strip trailing " Y N ..." / "(at selected stores)" noise
        clean_name = re.sub(r"\s+[YN]\s+[YN].*$", "", raw_name).strip()
        clean_name = re.sub(r"^Croissants and Morning Pastries\s+", "", clean_name).strip()
        clean_name = re.sub(r"\s*\(at selected stores\)\s*", "", clean_name, flags=re.I).strip()
        if not clean_name or len(clean_name) > 55:
            continue
        item_id = f"{PACK_ID}:food:{slugify(clean_name)}"
        if item_id in seen_ids:
            continue
        kcal = float(frow["kcal"])
        protein = float(frow["proteinG"])
        carbs = float(frow["carbsG"])
        fat = float(frow["fatG"])
        atwater = 4 * protein + 4 * carbs + 9 * fat
        if kcal <= 0 or (abs(kcal - atwater) > 40 and abs(kcal - atwater) / max(atwater, 1.0) > 0.25):
            continue
        seen_ids.add(item_id)
        zh_name = FOOD_ZH.get(clean_name, clean_name)
        aliases = [clean_name] if zh_name != clean_name else []
        food_item: dict[str, Any] = {
            "id": item_id,
            "name": zh_name,
            "category": "food",
            "group": "烘焙与轻食",
            "basisUnit": "serving",
            "servingDescription": "1份",
            "caloriesKcal": int(round(kcal)),
            "proteinG": round(protein, 1),
            "carbsG": round(carbs, 1),
            "fatG": round(fat, 1),
            "sodiumMg": int(round(float(frow["saltG"]) * 393.4)),
            "fiberG": round(float(frow["fibreG"]), 1),
            "sugarG": round(float(frow["sugarsG"]), 1),
            "notes": "星巴克 2026-11 官方核心食品表",
            "sourceRef": f"food-pdf:page-{frow['page']}",
        }
        if aliases:
            food_item["aliases"] = aliases
        items.append(food_item)

    return {
        "schemaVersion": 1,
        "id": PACK_ID,
        "name": "星巴克",
        "localizedNames": {
            "zh-Hans": "星巴克",
            "zh-Hant": "星巴克",
            "en": "Starbucks",
        },
        "brandAliases": ["星巴克", "Starbucks", "SBUX", "星爸爸"],
        "region": "GLOBAL",
        "language": "zh-Hans",
        "category": "coffee-tea",
        "version": SOURCE_DATE.replace("-", "."),
        "sourceUpdatedAt": SOURCE_DATE,
        "sourceAttribution": "数据整理自 Starbucks 官方 2026-11 核心饮品与食品营养指南（含精确咖啡因含量，按全脂/燕麦/脱脂标准配方），仅供参考。",
        "sourceURL": BEV_SOURCE_URL,
        "items": items,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-json", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    raw_bundle = json.loads(args.input_json.read_text(encoding="utf-8"))
    pack = build_pack(raw_bundle)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(pack['items'])} items to {args.output} ({args.output.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
