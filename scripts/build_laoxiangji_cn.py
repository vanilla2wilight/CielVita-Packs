#!/usr/bin/env python3
"""Build packs/laoxiangji-cn.json from extracted Laoxiangji Traceability Report 2.0 JSON."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

PACK_ID = "laoxiangji-cn"
SOURCE_URL = "https://lxjchina.com.cn/upload/2026-05/177828991193340300.pdf"
SOURCE_DATE = "2026-04-30"

# Documented upstream PDF errata (page 96 omits the dish title box; verified against Chapter 2
# dish index on p35 between 胡萝卜炒肉丝 [p95] and 砂锅老坛酸菜鱼 [p97], and steamed fish ingredients).
PDF_TITLE_ERRATA: dict[int, str] = {
    96: "豉汁鱼块",
}


def parse_num(val: Any) -> float | None:
    if val is None:
        return None
    s = str(val).strip().replace(",", "")
    if not s or s in ("/", "-"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def infer_category_and_beverage_kind(section: str, name: str) -> tuple[str, str | None]:
    if section == "饮品":
        if "酸奶" in name or "奶" in name or "豆浆" in name:
            return "drink", "milk"
        if "茶" in name:
            return "drink", "tea"
        if "汁" in name or "柠檬" in name:
            return "drink", "juice"
        return "drink", "other"
    if "豆浆" in name:
        return "drink", "milk"
    if "鸡汤" in name and "面" not in name and "馄饨" not in name and "娃娃菜" not in name:
        return "drink", "soup"
    return "food", None


def build_aliases(name: str) -> list[str]:
    aliases: list[str] = []

    def add(a: str) -> None:
        a = a.strip()
        if a and a != name and a not in aliases:
            aliases.append(a)

    normalized = name.replace("（", "(").replace("）", ")")
    if normalized != name:
        add(normalized)

    no_paren = re.sub(r"[（(][^）)]*[）)]", "", name).strip()
    if no_paren and no_paren != name:
        add(no_paren)

    return aliases


def build_pack(raw_dishes: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    items: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    used_ids: set[str] = set()

    for dish in raw_dishes:
        page = dish["page"]
        section = dish.get("section", "正餐菜品")
        name = (dish.get("title") or "").strip() or PDF_TITLE_ERRATA.get(page, "")
        kcal = parse_num(dish.get("caloriesPer100g"))
        protein = parse_num(dish.get("proteinPer100g"))
        fat = parse_num(dish.get("fatPer100g"))
        carbs = parse_num(dish.get("carbsPer100g"))
        sodium = parse_num(dish.get("sodiumPer100g"))

        if not name or kcal is None or protein is None or fat is None or carbs is None:
            skipped.append({
                "page": page,
                "title": name,
                "reason": "missing_official_nutrition",
                "rawTokens": dish.get("rawNutritionTokens", []),
            })
            continue

        item_id = f"{PACK_ID}:p{page}"
        if item_id in used_ids:
            skipped.append({"page": page, "title": name, "reason": "duplicate_page_id"})
            continue
        used_ids.add(item_id)

        category, beverage_kind = infer_category_and_beverage_kind(section, name)
        aliases = build_aliases(name)

        note_parts: list[str] = []
        prep = dish.get("prepGrade")
        flavor = dish.get("flavor")
        if prep:
            note_parts.append(prep)
        if flavor:
            note_parts.append(f"味型：{flavor}")
        ingredients = dish.get("ingredients")
        if ingredients:
            short_ing = ingredients if len(ingredients) <= 48 else ingredients[:48] + "…"
            note_parts.append(f"配料：{short_ing}")
        notes = " · ".join(note_parts) if note_parts else "老乡鸡菜品溯源报告 2.0"

        item: dict[str, Any] = {
            "id": item_id,
            "name": name,
            "category": category,
            "group": section,
            "basisUnit": "100g",
            "servingDescription": "每 100g",
            "servingAmount": 100.0,
            "servingUnit": "g",
            "caloriesKcal": round(kcal, 1),
            "proteinG": round(protein, 1),
            "carbsG": round(carbs, 1),
            "fatG": round(fat, 1),
            "per100CaloriesKcal": round(kcal, 1),
            "per100ProteinG": round(protein, 1),
            "per100CarbsG": round(carbs, 1),
            "per100FatG": round(fat, 1),
            "notes": notes,
            "sourceRef": f"pdf:page-{page}",
        }
        if aliases:
            item["aliases"] = aliases
        if sodium is not None:
            item["sodiumMg"] = int(round(sodium))
            item["per100SodiumMg"] = round(sodium, 1)
        if beverage_kind is not None:
            item["beverageKind"] = beverage_kind

        items.append(item)

    pack = {
        "schemaVersion": 1,
        "id": PACK_ID,
        "name": "老乡鸡",
        "localizedNames": {
            "zh-Hans": "老乡鸡",
            "zh-Hant": "老鄉雞",
            "en": "Laoxiangji",
        },
        "brandAliases": [
            "老乡鸡",
            "老鄉雞",
            "肥西老母鸡",
            "Laoxiangji",
            "LXJ",
        ],
        "region": "CN",
        "language": "zh-Hans",
        "category": "chinese-dining",
        "version": SOURCE_DATE.replace("-", "."),
        "sourceUpdatedAt": SOURCE_DATE,
        "sourceAttribution": "数据整理自《老乡鸡菜品溯源报告 2.0》（2026年4月30日发布），每 100g 营养成分仅供参考。",
        "sourceURL": SOURCE_URL,
        "items": items,
    }
    return pack, skipped


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-json", type=Path, required=True, help="Extracted raw PDF JSON path")
    parser.add_argument("--output", type=Path, required=True, help="Output pack JSON path")
    args = parser.parse_args()

    raw_dishes = json.loads(args.input_json.read_text(encoding="utf-8"))
    pack, skipped = build_pack(raw_dishes)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(pack['items'])} items to {args.output} ({args.output.stat().st_size} bytes)")
    if skipped:
        print(f"Skipped {len(skipped)} dishes (missing/unmeasured nutrition in source PDF):")
        for s in skipped:
            print(f"  - p{s['page']} {s['title']!r} ({s['reason']}, tokens={s.get('rawTokens')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
