# Rufus Reverse Engineer

Narrow Rufus-like shopping answer twin for magnesium supplements.

## Current scope

- Generate a fixed benchmark set of magnesium shopper questions.
- Collect Amazon magnesium product data.
- Collect Rufus reference answers against the same questions.
- Build and evaluate a product-grounded answer twin.

## Layout

```txt
data/
  queries.json
  products.json
  rufus_answers.json
  evals.json
scripts/
  generate_queries.py
  scrape_amazon.py
  collect_rufus.py
  ask_twin.py
src/rufus_twin/
  schemas.py
```

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
```

## Generate benchmark questions

```bash
python3 scripts/generate_queries.py
```

## Scrape Amazon search results

```bash
python3 scripts/scrape_amazon.py --headful
```

Use a specific query:

```bash
python3 scripts/scrape_amazon.py --headful --query "magnesium glycinate for seniors"
```

Headful mode is currently more reliable for Amazon. If headless mode fails, the
script writes debug HTML and screenshots under `data/debug/`.
