# Ciel Vita Public Nutrition Packs

Official open catalog of chain-restaurant and brand nutrition packs for **Ciel Vita (iOS)**.

## Catalog Subscription URL

```text
https://raw.githubusercontent.com/vanilla2wilight/CielVita-Packs/main/index.json
```

In **Ciel Vita**, open **Settings -> Public Nutrition Packs** to browse, subscribe, update, or add any custom catalog/pack URL following [SCHEMA.md](./SCHEMA.md).

## Included Packs

| Pack ID | Brand | Basis | Items | Source |
|---|---|---|---:|---|
| `mcdonalds-cn` | 麦当劳中国 (McDonald's China) | Per serving + per 100g | 132 | [Official Nutrition Calculator](https://www.mcdonalds.com.cn/nutrition_calculator) |
| `laoxiangji-cn` | 老乡鸡 (Laoxiangji) | Per 100g | 148 | [Traceability Report 2.0 PDF (2026-04-30)](https://lxjchina.com.cn/upload/2026-05/177828991193340300.pdf) |

## Periodic Refresh & Source Registry

All upstream data sources and their parser scripts are tracked in [`sources.json`](./sources.json):

```bash
# Refresh all live-http packs (e.g. McDonald's China)
python3 scripts/update_packs.py --live-only

# Refresh a specific pack (macOS required for PDFKit-based PDF extractors)
python3 scripts/update_packs.py --pack laoxiangji-cn

# Rebuild index.json and validate schema + Atwater consistency + SHA-256
python3 scripts/rebuild_index.py
python3 scripts/validate_packs.py
```

## Disclaimer

All packs contain factual nutritional data compiled solely from publicly available official brand disclosures, for personal dietary logging reference only. No brand logos or copyrighted media are redistributed.
