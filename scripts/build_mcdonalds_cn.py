#!/usr/bin/env python3
"""Build packs/mcdonalds-cn.json from McDonald's China official nutrition calculator HTML."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any

SOURCE_URL = "https://www.mcdonalds.com.cn/nutrition_calculator"
PACK_ID = "mcdonalds-cn"

DRINK_CATEGORIES = {"饮品", "McCafé 饮品及其他"}

# Products inside McCafé category that are food/bakery items rather than drinks
MCCAFE_FOOD_KEYWORDS = (
    "蛋糕", "可颂", "牛角", "派", "巴斯克", "慕斯", "提拉米苏",
    "司康", "马芬", "曲奇", "三明治", "贝果", "卷", "吐司", "碱水", "面包",
)

# Products inside Breakfast / Happy Meal that are actually drinks
DRINK_NAME_KEYWORDS = (
    "豆浆", "牛奶", "咖啡", "美式", "拿铁", "奶铁", "红茶", "绿茶",
    "可乐", "雪碧", "芬达", "果汁", "橙汁", "苹果汁", "纯悦", "优品豆浆",
    "鲜煮咖啡", "热朱古力", "热巧克力", "柠檬茶", "怡泉", "麦炫酷",
)


def fetch_html(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            )
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_float(val: Any) -> float | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s in ("-", "/", "N/A"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def round1(v: float) -> float:
    return round(v, 1)


def clean_title(raw: str) -> str:
    text = raw.strip()
    text = re.sub(r"\s+", " ", text)
    return text


def infer_category_and_beverage_kind(cat_name: str, title: str) -> tuple[str, str | None]:
    is_drink = False
    if cat_name in DRINK_CATEGORIES:
        is_drink = not any(k in title for k in MCCAFE_FOOD_KEYWORDS)
    elif any(k in title for k in DRINK_NAME_KEYWORDS):
        is_drink = True

    if not is_drink:
        return "food", None

    t = title.lower()
    if any(k in t for k in ("纯悦", "矿泉水", "饮用水")):
        return "drink", "water"
    if any(k in t for k in ("美式", "拿铁", "奶铁", "咖啡", "卡布奇诺", "摩卡", "玛奇朵", "澳白", "馥芮白", "浓缩", "冷萃")):
        return "drink", "coffee"
    if any(k in t for k in ("红茶", "绿茶", "乌龙", "抹茶", "茶", "奶茶")):
        return "drink", "tea"
    if any(k in t for k in ("牛奶", "燕麦奶", "豆浆", "朱古力", "巧克力", "黑巧", "可可")):
        return "drink", "milk"
    if any(k in t for k in ("可乐", "雪碧", "芬达", "怡泉", "汽水", "麦炫酷")):
        return "drink", "soda"
    if any(k in t for k in ("橙汁", "苹果汁", "黄金橙", "果汁", "美汁源")):
        return "drink", "juice"
    return "drink", "other"


def generate_aliases(name: str, variant: str | None, cat_name: str) -> list[str]:
    aliases: list[str] = []

    def add(alias: str) -> None:
        a = alias.strip()
        if a and a != name and a not in aliases:
            aliases.append(a)

    # Normalize full-width / half-width parentheses and quotes
    simplified = (
        name.replace("（", "(")
        .replace("）", ")")
        .replace("【", "")
        .replace("】", "")
        .replace("“", "")
        .replace("”", "")
        .strip()
    )
    if simplified != name:
        add(simplified)

    # Strip parenthetical suffixes like "麦乐鸡 (5块)" -> "麦乐鸡" when variant is separate
    no_paren = re.sub(r"[（(][^）)]*[）)]", "", name).strip()
    if no_paren and no_paren != name:
        add(no_paren)

    # Size prefix/suffix variants for common ordering receipt phrasing (e.g. "中薯条", "可乐中杯")
    if variant in ("迷你", "小", "中", "大"):
        if name == "薯条":
            add(f"{variant}薯条")
            add(f"{variant}薯")
        elif "可口可乐" in name:
            short = "无糖可乐" if "无糖" in name else "可乐"
            add(f"{short}{variant}杯")
            add(f"{variant}杯{short}")
            add(f"{name}({variant}杯)")
            add(f"{name}{variant}杯")
        else:
            add(f"{name}{variant}杯")
            add(f"{variant}杯{name}")
            add(f"{name}({variant})")

    # Common shorthand aliases
    if name == "麦辣鸡腿汉堡":
        add("麦辣鸡腿堡")
    elif name == "双层深海鳕鱼堡":
        add("风味双层深海鳕鱼堡")
    elif name == "麦乐鸡 (5块)":
        add("麦乐鸡5块")
        add("麦乐鸡（5块）")
    elif name == "麦乐鸡（4块）":
        add("麦乐鸡4块")
        add("麦乐鸡 (4块)")
    elif name == "冰奶铁":
        add("冰拿铁")
    elif name == "热奶铁":
        add("热拿铁")
    elif name == "冰燕麦奶铁":
        add("冰燕麦拿铁")
    elif name == "热燕麦奶铁":
        add("热燕麦拿铁")
    elif name == "冰美式":
        add("冰美式咖啡")
    elif name == "热美式":
        add("热美式咖啡")
    elif name == "脆薯饼":
        add("薯饼")

    return aliases


def build_pack(html: str, source_date: str) -> dict[str, Any]:
    match = re.search(r"var\s+raw_data\s*=\s*(\{.*?\});", html, re.S)
    if not match:
        raise RuntimeError("Could not locate `var raw_data = {...};` in HTML.")
    raw = json.loads(match.group(1))
    products: dict[str, Any] = raw.get("Product") or {}
    product_types: dict[str, Any] = raw.get("ProductType") or {}
    categories: list[dict[str, Any]] = raw.get("category_list") or []

    items: list[dict[str, Any]] = []
    # Deduplicate identical items repeated across categories (e.g. Happy Meal repeats Hamburger / Mini Fries / Apple Slices)
    seen_signatures: dict[tuple[str, str, int, float, float, float], dict[str, Any]] = {}

    for cat_obj in categories:
        cat_name = clean_title(cat_obj["ProductCategory"]["title"])
        for pid in cat_obj.get("Product", []):
            prod = products.get(str(pid))
            if not prod:
                continue
            title = clean_title(prod.get("title", ""))
            if not title:
                continue
            type_ids = prod.get("ProductType") or []
            for tid in type_ids:
                pt = product_types.get(str(tid))
                if not pt:
                    continue
                nut = pt.get("nutrition") or []
                if len(nut) < 6:
                    continue

                weight = parse_float(nut[0])
                kj = parse_float(nut[1])
                protein = parse_float(nut[2])
                fat = parse_float(nut[3])
                carbs = parse_float(nut[4])
                sodium = parse_float(nut[5])
                calcium = parse_float(nut[13]) if len(nut) > 13 else None

                if kj is None or protein is None or fat is None or carbs is None:
                    continue

                kcal = round(kj / 4.184)
                raw_variant = clean_title(pt.get("title", ""))
                variant = None if raw_variant in ("", "默认", title) else raw_variant

                category, beverage_kind = infer_category_and_beverage_kind(cat_name, title)
                unit_label = "ml" if category == "drink" else "g"
                serving_parts: list[str] = []
                if variant:
                    if variant in ("迷你", "小", "中", "大"):
                        serving_parts.append(f"{variant}杯" if category == "drink" else f"{variant}份")
                    else:
                        serving_parts.append(variant)
                else:
                    serving_parts.append("1份")
                if weight and weight > 0:
                    serving_parts.append(f"(约{int(round(weight))}{unit_label})")
                serving_desc = " ".join(serving_parts)

                # Build canonical display name when a product has multiple size variants
                display_name = title
                if len(type_ids) > 1 and variant:
                    if variant in ("迷你", "小", "中", "大"):
                        suffix = f"{variant}杯" if category == "drink" else f"{variant}份"
                        display_name = f"{title} ({suffix})"
                    else:
                        display_name = f"{title} ({variant})"

                sig = (
                    re.sub(r"[（()）\s]", "", title),
                    variant or "",
                    kcal,
                    round1(protein),
                    round1(carbs),
                    round1(fat),
                )
                if sig in seen_signatures:
                    # Merge any extra alias into the primary item and skip duplicate
                    existing_item = seen_signatures[sig]
                    if display_name != existing_item["name"] and display_name not in existing_item.get("aliases", []):
                        existing_item.setdefault("aliases", []).append(display_name)
                    continue

                aliases = generate_aliases(title, variant, cat_name)
                if display_name != title and title not in aliases and len(type_ids) == 1:
                    aliases.append(title)

                item: dict[str, Any] = {
                    "id": f"{PACK_ID}:{pid}:{tid}",
                    "name": display_name,
                    "category": category,
                    "group": cat_name,
                    "basisUnit": "serving",
                    "servingDescription": serving_desc,
                    "caloriesKcal": kcal,
                    "proteinG": round1(protein),
                    "carbsG": round1(carbs),
                    "fatG": round1(fat),
                    "notes": "麦当劳中国官方营养计算器（饮品按净重约 1g≈1ml 折算）" if category == "drink" else "麦当劳中国官方营养计算器",
                    "sourceRef": f"product:{pid}/type:{tid}",
                }
                if aliases:
                    item["aliases"] = aliases
                if variant:
                    item["variant"] = variant
                if weight and weight > 0:
                    item["servingAmount"] = round1(weight)
                    item["servingUnit"] = unit_label
                    scale = 100.0 / weight
                    item["per100CaloriesKcal"] = round1((kj / 4.184) * scale)
                    item["per100ProteinG"] = round1(protein * scale)
                    item["per100CarbsG"] = round1(carbs * scale)
                    item["per100FatG"] = round1(fat * scale)
                    if sodium is not None:
                        item["per100SodiumMg"] = round1(sodium * scale)
                if sodium is not None:
                    item["sodiumMg"] = int(round(sodium))
                if calcium is not None and calcium > 0:
                    item["calciumMg"] = int(round(calcium))
                if beverage_kind is not None:
                    item["beverageKind"] = beverage_kind

                seen_signatures[sig] = item
                items.append(item)

    return {
        "schemaVersion": 1,
        "id": PACK_ID,
        "name": "麦当劳中国",
        "localizedNames": {
            "zh-Hans": "麦当劳中国",
            "zh-Hant": "麥當勞中國",
            "en": "McDonald's China",
        },
        "brandAliases": [
            "麦当劳",
            "麦记",
            "金拱门",
            "M记",
            "McDonald's",
            "McDonalds",
            "McCafe",
            "McCafé",
            "麦咖啡",
        ],
        "region": "CN",
        "language": "zh-Hans",
        "category": "fast-food",
        "version": source_date.replace("-", "."),
        "sourceUpdatedAt": source_date,
        "sourceAttribution": "数据整理自麦当劳中国官网公开营养计算器，仅供参考。",
        "sourceURL": SOURCE_URL,
        "items": items,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-html", type=Path, help="Local HTML snapshot path (fetches live if omitted)")
    parser.add_argument("--output", type=Path, required=True, help="Output pack JSON path")
    parser.add_argument("--source-date", default=dt.date.today().isoformat(), help="YYYY-MM-DD snapshot date")
    args = parser.parse_args()

    html = args.input_html.read_text(encoding="utf-8", errors="replace") if args.input_html else fetch_html(SOURCE_URL)
    pack = build_pack(html, args.source_date)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(pack['items'])} items to {args.output} ({args.output.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
