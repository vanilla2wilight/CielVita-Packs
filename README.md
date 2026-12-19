# Ciel Vita Public Nutrition Packs

Official open catalog of chain-restaurant and beverage nutrition packs for **Ciel Vita (iOS)**.

## Catalog Subscription URL

```text
https://raw.githubusercontent.com/vanilla2wilight/CielVita-Packs/main/index.json
```

In **Ciel Vita**, open **Settings -> Public Nutrition Packs** to browse, subscribe, update, or import custom brand packs via [PROTOCOL.md](./PROTOCOL.md).

## Included Packs (5 Brands · 914 Items)

| Pack ID | Brand | Category | Basis | Items | Source |
|---|---|---|---|---:|---|
| `mcdonalds-cn` | 麦当劳中国 (McDonald's China) | Fast Food | Per serving + per 100g | 132 | [Official Nutrition Calculator](https://www.mcdonalds.com.cn/nutrition_calculator) |
| `laoxiangji-cn` | 老乡鸡 (Laoxiangji) | Chinese Dining | Per 100g | 148 | [Traceability Report 2.0 PDF (2026-04-30)](https://lxjchina.com.cn/upload/2026-05/177828991193340300.pdf) |
| `starbucks` | 星巴克 (Starbucks) | Coffee & Tea | Per serving (with caffeine mg) | 383 | [Official Core Beverage & Food PDF (2026-11)](https://www.starbucks.co.uk/nutrition) |
| `subway-hk` | 赛百味 (Subway HK & Macau) | Fast Food | Per serving + per 100g | 84 | [Official HK/Macau Nutrition PDF](https://www.subway.com.hk/wp-content/uploads/2023/11/Hong-Kong-Macau-Nutritional-Webguide-Aug-2023.pdf) |
| `matsuya` | 松屋 (Matsuya) | Fast Food | Per serving | 167 | [Official Nutrition Table PDF (2026-12-15)](https://www.matsuyafoods.co.jp/matsuya/pdf/261215_nutritional_matsuya.pdf) |

## Periodic Refresh & Source Registry

All upstream data sources and parser scripts are tracked in [`sources.json`](./sources.json):

```bash
# Refresh all live-http packs (e.g. McDonald's China)
python3 scripts/update_packs.py --live-only

# Refresh a specific PDF pack on macOS
python3 scripts/update_packs.py --pack matsuya

# Rebuild index.json and validate schema + Atwater consistency + SHA-256
python3 scripts/rebuild_index.py
python3 scripts/validate_packs.py
```

## Custom Brand Packs

See [`PROTOCOL.md`](./PROTOCOL.md), [`schemas/pack-v1.schema.json`](./schemas/pack-v1.schema.json), and [`templates/custom-brand-pack.template.json`](./templates/custom-brand-pack.template.json) to build and import your own brand packs via HTTPS URL, local `.json` file, clipboard paste, or `cielvita://subscribe-pack?url=...` deep link.

## Disclaimer

All packs contain factual nutritional data compiled solely from publicly available official brand disclosures, for personal dietary logging reference only. No brand logos or copyrighted media are redistributed.
