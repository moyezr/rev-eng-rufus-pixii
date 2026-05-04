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

## Scrape Rufus answers

Put Amazon India cookies in `scripts/auth.json`, then run:

```bash
python3 scripts/rufus_scraper.py --limit 3
```

For the full benchmark, use a cooldown between queries:

```bash
python3 scripts/rufus_scraper.py --limit 50 --cooldown-seconds 20
```

Output is written incrementally to `data/rufus_answers.json`:

```json
{
  "query_id": "audience_01",
  "question": "best magnesium for seniors",
  "intent": "audience",
  "rufus_answer": "...",
  "mentioned_products": [],
  "status": "ok",
  "captured_at": "..."
}
```

## Analyze Rufus answers

```bash
python3 scripts/analyze_rufus.py
```

This writes `data/rufus_analysis.json` with answer structure, repeated brands,
magnesium forms, shopping signals, safety mentions, and catalog overlap.

## Extract Rufus-observed products

```bash
python3 scripts/extract_rufus_products.py
```

This writes `data/rufus_products.json`, a product catalog parsed from Rufus
answers. The twin uses it together with `data/products.json`.

## Ask the twin

```bash
python3 scripts/ask_twin.py "best magnesium for seniors"
```

Inspect rankings and score components:

```bash
python3 scripts/ask_twin.py "best magnesium for sleep" --json
```

The current ranker is deterministic: intent/form match, query text match,
rating, review count, price/value, and Rufus brand priors from the analysis.

## Evaluate the twin

```bash
python3 scripts/evaluate_twin.py
```

This writes `data/evals.json` with product-token overlap, form overlap, brand
overlap, safety match, signal match, structure match, and an overall score.
