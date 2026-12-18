# Ciel Vita Public Nutrition Packs — Schema v1

This specification defines the open, static-JSON subscription format consumed by **Ciel Vita (iOS)** for brand and chain nutrition lookup.

## Design Goals

1. **Zero backend**: Hosted as plain static JSON (`index.json` + `packs/<id>.json`) on GitHub, CDN, or any HTTPS URL.
2. **Dual nutrition basis**: Supports both **per-serving** menus (e.g., McDonald's China, where every item/size has official serving weight and macros) and **per-100g / per-100ml** tables (e.g., Laoxiangji Traceability Report 2.0, where official density per 100g is published and combined with estimated portion weight).
3. **Deterministic matching**: Includes `brandAliases` (in both catalog index and pack) and item-level `aliases` + `variant` so the client can perform fast local pre-retrieval and post-recognition calibration without inflating LLM prompts.
4. **Clean legal & attribution boundary**: Packs contain factual nutritional values only — no brand logos or copyrighted imagery — with explicit `sourceAttribution`, `sourceURL`, and `sourceUpdatedAt`.

---

## 1. Catalog Index (`index.json`)

An index file lists one or more downloadable nutrition packs. Users can subscribe to the official catalog or add any third-party catalog / direct pack URL.

| Field | Type | Required | Description |
|---|---|---|---|
| `schemaVersion` | integer | Yes | Must be `1`. |
| `catalogId` | string | Yes | Unique slug for this catalog (e.g. `cielvita-official`). |
| `catalogName` | string | Yes | Display name of the catalog. |
| `updatedAt` | string (ISO-8601 UTC) | Yes | Last rebuild timestamp. |
| `packs` | array of `PackManifest` | Yes | Available packs. |

### `PackManifest`

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | string | Yes | Stable kebab-case pack ID (e.g. `mcdonalds-cn`, `laoxiangji-cn`). |
| `name` | string | Yes | Primary display name. |
| `localizedNames` | object (`zh-Hans`, `zh-Hant`, `en`) | No | Localized brand names. |
| `brandAliases` | array of string | Yes | Brand aliases used for local brand detection before downloading. |
| `region` | string | Yes | ISO-3166-1 alpha-2 region code (e.g. `CN`, `US`, `HK`). |
| `language` | string | Yes | Primary item language tag (e.g. `zh-Hans`, `en`). |
| `category` | string | Yes | One of `fast-food`, `chinese-dining`, `coffee-tea`, `convenience`, `bakery`, `grocery`, `other`. |
| `version` | string | Yes | Semver or date version (e.g. `2026.12.18`). |
| `sourceUpdatedAt` | string (`YYYY-MM-DD`) | Yes | Publication or snapshot date of the upstream source. |
| `sourceAttribution` | string | Yes | Human-readable attribution & disclaimer. |
| `sourceURL` | string (HTTPS URL) | Yes | Upstream public reference URL. |
| `itemCount` | integer | Yes | Exact number of entries in `pack.items`. |
| `sizeBytes` | integer | Yes | Exact UTF-8 byte length of the pack JSON file. |
| `sha256` | string (64 hex chars) | Yes | SHA-256 checksum of the pack JSON file for incremental updates. |
| `downloadURL` | string (HTTPS URL) | Yes | Direct URL to download `packs/<id>.json`. |

---

## 2. Nutrition Pack (`packs/<id>.json`)

Top-level fields mirror `PackManifest` (minus `itemCount`, `sizeBytes`, `sha256`, `downloadURL`), plus `schemaVersion: 1` and `items: [NutritionPackItem]`.

### `NutritionPackItem`

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | string | Yes | Stable unique ID within the pack (`<packId>:<upstreamId>`). |
| `name` | string | Yes | Canonical menu item name (e.g. `板烧鸡腿堡`, `西红柿炒鸡蛋`). |
| `aliases` | array of string | No | Common short names, order-receipt variants, or spelling variants. |
| `category` | string | Yes | `food` or `drink` (aligns with `FoodLibraryCategory`). |
| `group` | string | No | Brand menu section (e.g. `汉堡和卷`, `正餐菜品`, `McCafé 饮品及其他`). |
| `variant` | string | No | Size or portion spec (e.g. `小`, `中`, `大`, `4块`, `5块`, `1个`). |
| `basisUnit` | string | Yes | `serving`, `100g`, or `100ml` (aligns with `NutritionBasisUnit`). |
| `servingDescription` | string | Yes | Human-readable portion label (e.g. `中杯 (约443g)`, `每 100g`). |
| `servingAmount` | number | No | Numeric weight/volume of the base unit (`192` for a 192g burger, `100` for per-100g). |
| `servingUnit` | string | No | `g`, `ml`, or `serving`. |
| `caloriesKcal` | number | Yes | Calories (kcal) for the base unit (`basisUnit`). |
| `proteinG` | number | Yes | Protein (g) for the base unit. |
| `carbsG` | number | Yes | Carbohydrates (g) for the base unit. |
| `fatG` | number | Yes | Fat (g) for the base unit. |
| `sodiumMg` | number | No | Sodium (mg) for the base unit. |
| `calciumMg` | number | No | Calcium (mg) for the base unit. |
| `fiberG` | number | No | Dietary fiber (g) for the base unit. |
| `sugarG` | number | No | Sugar (g) for the base unit. |
| `per100CaloriesKcal` | number | No | Calories per 100g/100ml (exact if `basisUnit` is `100g`/`100ml`, or derived when `servingAmount > 0`). |
| `per100ProteinG` | number | No | Protein (g) per 100g/100ml. |
| `per100CarbsG` | number | No | Carbohydrates (g) per 100g/100ml. |
| `per100FatG` | number | No | Fat (g) per 100g/100ml. |
| `per100SodiumMg` | number | No | Sodium (mg) per 100g/100ml. |
| `beverageKind` | string | No | For `drink` items: `water`, `electrolyte`, `tea`, `coffee`, `milk`, `soup`, `soda`, `juice`, `other`. |
| `caffeineMg` | number | No | Caffeine (mg) for the base unit (when officially published or reliably annotated). |
| `notes` | string | No | Concise metadata (preparation grade, flavor profile, key ingredients). |
| `sourceRef` | string | No | Upstream traceability reference (e.g. `product:48/type:29`, `pdf:page-38`). |

## 3. Validation Rules (`scripts/validate_packs.py`)

Every pack MUST pass automated validation before publishing:
1. Valid UTF-8 JSON conforming to `schemaVersion == 1` with no duplicate `id`s.
2. Non-negative numeric nutrition fields (`caloriesKcal`, `proteinG`, `carbsG`, `fatG`, `sodiumMg`).
3. Atwater consistency check: flags any item whose `caloriesKcal` deviates sharply from `4*P + 4*C + 9*F` (allowing documented food-labeling exceptions such as dietary fiber, organic acids, alcohol, or rounding of low-calorie items).
4. `index.json` integrity: every pack's `itemCount`, `sizeBytes`, and `sha256` must match the file on disk exactly.
