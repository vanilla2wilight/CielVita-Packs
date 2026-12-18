# Ciel Vita Open Nutrition Pack Protocol (v1)

Any developer, nutrition enthusiast, or AI Agent can create and import custom brand or personal menu databases into **Ciel Vita** using this open, zero-backend protocol.

## Machine-Readable Schemas

- Single Brand Pack: [`schemas/pack-v1.schema.json`](./schemas/pack-v1.schema.json)
- Multi-Brand Catalog Index: [`schemas/catalog-v1.schema.json`](./schemas/catalog-v1.schema.json)
- Minimal Starter Template: [`templates/custom-brand-pack.template.json`](./templates/custom-brand-pack.template.json)

## Supported Import Channels in Ciel Vita

Ciel Vita routes all four import methods through the same schema & integrity validator:

1. **HTTPS Subscription URL** (Catalog `index.json` or Direct `pack.json`)
   - Open **Settings -> Public Nutrition Packs -> Add Custom Subscription URL** and paste any `https://...` URL.
   - Supports incremental updates (`sha256` diffing for catalogs, direct re-fetch for standalone pack URLs).
2. **Local `.json` File Import (Offline / No Hosting Required)**
   - Open **Settings -> Public Nutrition Packs -> Import Local JSON File** and pick any `.json` file from Files / iCloud Drive / AirDrop.
   - Ideal for company canteens, meal-prep plans, or AI-generated personal brand tables.
3. **Clipboard JSON Paste**
   - Tap **Copy Pack Template JSON** inside Ciel Vita, ask any AI Agent to convert a brand's menu/PDF into that exact JSON format, copy the output, and tap **Paste JSON to Import**.
4. **One-Tap Deep Link (`cielvita://`)**
   - Shareable subscription link for websites, READMEs, or communities:
     ```text
     cielvita://subscribe-pack?url=https%3A%2F%2Fexample.com%2Fpacks%2Fmy-brand.json
     ```
   - Opening the link launches Ciel Vita and prompts the user to confirm before downloading and verifying the HTTPS source.

## Matching Priority & Behavior

1. **Personal Food Library** & **Direct Nutrition Label Scans** always take highest priority.
2. **Subscribed Local Packs** match offline in milliseconds (both during AI recognition post-calibration and manual meal search).
3. **On-Demand Catalog Lookup** (optional toggle, enabled by default): when an AI recognition detects a brand present in the public catalog that has not yet been subscribed locally, Ciel Vita fetches that brand pack on demand (typically 20–120 KB), calibrates the current meal immediately, and offers a one-tap **Subscribe for Offline Use** prompt.
4. **AI + Web Search** serves as fallback whenever no local or catalog brand matches.
