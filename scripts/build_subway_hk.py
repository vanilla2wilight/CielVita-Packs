#!/usr/bin/env python3
"""Build packs/subway-hk.json from extracted Subway HK/Macau official per-serving JSON."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

PACK_ID = "subway-hk"
SOURCE_URL = "https://www.subway.com.hk/wp-content/uploads/2023/11/Hong-Kong-Macau-Nutritional-Webguide-Aug-2023.pdf"
SOURCE_DATE = "2023-08-31"

# Bilingual mapping from official English names to clean Simplified Chinese display names
ZH_BASE_NAMES: dict[str, str] = {
    "Chicken Chilli": "香辣鸡肉",
    "Chicken Teriyaki": "照烧鸡肉",
    "Ham": "火腿",
    "Oven Roasted Chicken Breast (patty)": "香烤鸡胸肉",
    "Roast Beef": "香烤牛肉",
    "Subway Club™ (with turkey, ham, roast beef)": "百味俱乐部",
    "Turkey Breast": "火鸡胸",
    "Turkey Breast & Ham": "火鸡胸火腿",
    "Veggie Delite": "鲜蔬",
    "Avocado": "牛油果",
    "BLT (with bacon, lettuce, tomatoes only)": "培根生菜番茄 (BLT)",
    "BLT (with bacon)": "培根生菜番茄 (BLT)",
    "Chicken Cutlet": "香脆鸡排",
    "Egg Mayo": "蛋黄酱鸡蛋",
    "Italian B.M.T.™ (with ham, salami, pepperoni)": "意式经典 (B.M.T.)",
    "Spicy Italian (with salami and pepperoni)": "香辣意式",
    "Steak (Diced Beef) & Cheese (cheddar style)": "香烤牛排芝士",
    "Subway Melt™ (with ham, turkey, bacon, cheddar style cheese)": "百味融芝",
    "Tuna & Mayo": "金枪鱼",
    "Vegan Supreme (patty)": "植物素肉排",
    "Bacon, Egg Mayo & Cheese": "培根鸡蛋芝士早餐",
    "Chicken Sausage Patty, Egg Mayo & Cheese": "鸡肉香肠鸡蛋芝士早餐",
    "Egg Mayo & Cheese": "鸡蛋芝士早餐",
    "Ham, Egg Mayo & Cheese": "火腿鸡蛋芝士早餐",
    "Potato Puff": "薯饼球",
    "Chocolate Chip Cookie": "巧克力曲奇",
    "Chocolate Chip Cookie with M&M'S ®": "M&M's 巧克力曲奇",
    "Double Chocolate Chip": "双倍巧克力曲奇",
    "Oatmeal Raisin Cookie": "燕麦提子曲奇",
    "White Chip Macadamia Nut Cookie": "白巧夏威夷果曲奇",
    "Hearty Italian": "意式家常面包 (6寸)",
    "Honey Oat": "蜂蜜燕麦面包 (6寸)",
    "Italian (White)": "白面包 (6寸)",
    "Parmesan Oregano": "巴马干酪面包 (6寸)",
    "Wheat": "全麦面包 (6寸)",
    "Flatbread": "烤饼面包 (6寸)",
    "BBQ": "烧烤酱",
    "Chipotle Southwest": "西南风味酱",
    "Honey Mustard": "蜂蜜芥末酱",
    "Jalapeno Cheese": "墨西哥辣椒芝士酱",
    "Mayonnaise": "蛋黄酱",
    "Roasted Sesame": "烘焙芝麻酱",
    "Sweet Onion": "甜葱酱",
    "Thousand Island": "千岛酱",
    "Yellow Mustard": "黄芥末酱",
    "Cheddar Style, Sliced": "车打芝士片",
    "Mozzarella, Shredded": "马苏里拉芝士丝",
    "Old English Style, Sliced": "英式芝士片",
    "Bacon": "培根加料",
    "Egg & Mayonnaise Mixture": "鸡蛋沙拉加料",
}

GROUP_ZH: dict[str, str] = {
    "Subway 6-Inch® Subs with 6 grams of fat or Less": "低脂6寸潜艇堡",
    "Subway 6-Inch® Subs": "经典6寸潜艇堡",
    "Salads": "沙拉",
    "Breakfast": "早餐",
    "Sides": "小食",
    "Cookies": "曲奇甜点",
    "Breads": "面包基底",
    "Sauces": "酱料",
    "Cheeses": "芝士",
    "Vegetables": "蔬菜",
    "Extras": "加料",
}


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:48] or "item"


def round1(v: float) -> float:
    return round(v, 1)


def build_pack(raw_rows: list[dict[str, Any]]) -> tuple[dict[str, Any], list[str]]:
    items: list[dict[str, Any]] = []
    skipped: list[str] = []
    seen_ids: set[str] = set()

    for row in raw_rows:
        section = row["section"]
        en_name = row["name"].strip()
        serving_g = float(row["servingG"])
        kcal = float(row["kcal"])
        protein = float(row["proteinG"])
        fat = float(row["fatG"])
        carbs = float(row["carbsG"])
        fiber = float(row["fiberG"])
        sugars = float(row["sugarsG"])
        sodium = float(row["sodiumMg"])

        # Skip raw vegetables already trivial or duplicated in Extras, and guard against upstream PDF typos
        if section == "Vegetables":
            continue
        if serving_g <= 0:
            skipped.append(f"{section}/{en_name}: non-positive serving size")
            continue

        # Upstream PDF sanity check: Subway HK Aug 2023 PDF has known typos on Egg Mayo (carbs=200.7/171.8g > serving)
        # and Potato Puff (kcal=889 per 100g). Skip obvious upstream print errors rather than shipping corrupt numbers.
        atwater = 4.0 * protein + 4.0 * carbs + 9.0 * fat
        if carbs > serving_g or (abs(kcal - atwater) > 60 and abs(kcal - atwater) / max(atwater, 1.0) > 0.35):
            skipped.append(
                f"{section}/{en_name}: upstream PDF anomaly (kcal={kcal}, P={protein}, C={carbs}, F={fat}, wt={serving_g}g)"
            )
            continue

        zh_base = ZH_BASE_NAMES.get(en_name)
        is_sub = section.startswith("Subway 6-Inch")
        is_salad = section == "Salads"

        if zh_base:
            if is_sub:
                display_name = f"{zh_base}6寸潜艇堡"
            elif is_salad:
                display_name = f"{zh_base}沙拉"
            else:
                display_name = zh_base
        else:
            display_name = f"{en_name} (6-Inch Sub)" if is_sub else (f"{en_name} Salad" if is_salad else en_name)

        group_zh = GROUP_ZH.get(section, section)
        item_id = f"{PACK_ID}:{slugify(section)}:{slugify(en_name)}"
        if item_id in seen_ids:
            continue
        seen_ids.add(item_id)

        aliases: list[str] = []
        def add_alias(a: str) -> None:
            a = a.strip()
            if a and a != display_name and a not in aliases:
                aliases.append(a)

        add_alias(en_name)
        en_clean = re.sub(r"[®™]", "", re.sub(r"\([^)]*\)", "", en_name)).strip()
        add_alias(en_clean)
        if is_sub:
            add_alias(f"{en_clean} 6-inch")
            if zh_base:
                add_alias(f"{zh_base}潜艇堡")
                add_alias(f"{zh_base}三明治")
                add_alias(f"{zh_base}6寸")
                add_alias(f"6寸{zh_base}")
        elif is_salad and zh_base:
            add_alias(f"{en_clean} salad")

        serving_desc = f"1份 (约{int(round(serving_g))}g)"
        if is_sub:
            serving_desc = f"6寸标准份 (约{int(round(serving_g))}g)"
        elif is_salad:
            serving_desc = f"1份沙拉 (约{int(round(serving_g))}g)"

        scale = 100.0 / serving_g
        item: dict[str, Any] = {
            "id": item_id,
            "name": display_name,
            "category": "food",
            "group": group_zh,
            "basisUnit": "serving",
            "servingDescription": serving_desc,
            "servingAmount": round1(serving_g),
            "servingUnit": "g",
            "caloriesKcal": int(round(kcal)),
            "proteinG": round1(protein),
            "carbsG": round1(carbs),
            "fatG": round1(fat),
            "sodiumMg": int(round(sodium)),
            "fiberG": round1(fiber),
            "sugarG": round1(sugars),
            "per100CaloriesKcal": round1(kcal * scale),
            "per100ProteinG": round1(protein * scale),
            "per100CarbsG": round1(carbs * scale),
            "per100FatG": round1(fat * scale),
            "per100SodiumMg": round1(sodium * scale),
            "notes": "赛百味港澳官方营养指南（6寸默认白面包+标准蔬菜，不含额外芝士酱料）" if is_sub else "赛百味港澳官方营养指南",
            "sourceRef": f"pdf:page-{row['page']}",
        }
        if aliases:
            item["aliases"] = aliases
        items.append(item)

    pack = {
        "schemaVersion": 1,
        "id": PACK_ID,
        "name": "赛百味",
        "localizedNames": {
            "zh-Hans": "赛百味",
            "zh-Hant": "賽百味",
            "en": "Subway (HK & Macau)",
        },
        "brandAliases": ["赛百味", "賽百味", "Subway", "SUBWAY"],
        "region": "HK",
        "language": "zh-Hans",
        "category": "fast-food",
        "version": SOURCE_DATE.replace("-", "."),
        "sourceUpdatedAt": SOURCE_DATE,
        "sourceAttribution": "数据整理自 Subway 香港及澳门官方公开营养指南（2023年8月版），仅供参考。",
        "sourceURL": SOURCE_URL,
        "items": items,
    }
    return pack, skipped


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-json", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    raw_rows = json.loads(args.input_json.read_text(encoding="utf-8"))
    pack, skipped = build_pack(raw_rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(pack['items'])} items to {args.output} ({args.output.stat().st_size} bytes)")
    if skipped:
        print(f"Skipped {len(skipped)} rows:")
        for s in skipped:
            print("  -", s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
