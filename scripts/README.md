# Python Pipeline Scripts

Offline scraping, enrichment, analysis, and evaluation pipeline for the Rufus twin.

These scripts are not needed at production request time. They generate the JSON artifacts consumed by the Next.js app.

## Setup

From the repo root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
```

## Main Pipeline

Generate benchmark shopper queries:

```bash
python3 scripts/generate_queries.py
```

Scrape Amazon search results:

```bash
python3 scripts/scrape_amazon.py --headful
```

Scrape Rufus answers:

```bash
python3 scripts/rufus_scraper.py --limit 50 --cooldown-seconds 20
```

Analyze Rufus answers:

```bash
python3 scripts/analyze_rufus.py
```

Extract Rufus-mentioned products:

```bash
python3 scripts/extract_rufus_products.py
```

Evaluate the twin:

```bash
python3 scripts/evaluate_twin.py
```

## Product Images

Refresh product cover images from Amazon product pages:

```bash
python3 scripts/enrich_product_images.py --limit 30 --headful
```

The script opens product pages and reads the `src` value from `#landingImage`.

## Local Twin CLI

Ask the Python twin directly:

```bash
python3 scripts/ask_twin.py "best magnesium for seniors"
```

Inspect ranking components:

```bash
python3 scripts/ask_twin.py "best magnesium for sleep" --json
```

## Auth

`scripts/auth.json` stores Amazon session cookies for Rufus scraping. It is gitignored and should not be committed.

## Outputs

Primary outputs are written to `data/`:

- `queries.json`
- `products.json`
- `rufus_answers.json`
- `rufus_analysis.json`
- `rufus_products.json`
- `evals.json`

After refreshing these files, copy the production artifacts into `frontend/data/`.
