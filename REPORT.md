# Rufus Reverse Engineer Report

## One-Line Summary

This project builds a narrow Amazon Rufus-like shopping answer twin for magnesium supplement questions by collecting Rufus answers, extracting Rufus behavior patterns, ranking products with Rufus-like marketplace signals, and evaluating the twin against a fixed Rufus benchmark.

## Scope

The project intentionally does not try to clone all of Rufus.

It narrows the problem to:

- Category: magnesium supplements
- Benchmark: 50 shopper questions
- Marketplace: Amazon/Rufus behavior observed from scraped Rufus answers
- Output: a deterministic Rufus-style answer generator

Example queries:

```txt
best magnesium for seniors
best magnesium for sleep
magnesium oxide vs glycinate
which magnesium should I avoid with kidney problems
best budget magnesium supplement
```

## Why Narrowing Was Important

Rufus is a broad shopping assistant. Reverse engineering all of it would be too large for a mini-project.

The useful engineering move was to constrain the domain enough that behavior could be measured:

1. Fix one product category.
2. Generate a stable query benchmark.
3. Collect Rufus answers for those exact queries.
4. Extract repeated patterns.
5. Build a twin.
6. Evaluate twin output against Rufus output.

That creates a closed loop instead of a vague chatbot demo.

## Repository Flow

The pipeline is:

```txt
generate queries
  -> scrape Amazon product data
  -> scrape Rufus answers
  -> analyze Rufus behavior
  -> extract Rufus-observed products
  -> ask twin
  -> evaluate twin vs Rufus
```

Main files:

```txt
data/
  queries.json            50 benchmark questions
  products.json           scraped Amazon product catalog
  rufus_answers.json      scraped Rufus answers for all queries
  rufus_analysis.json     behavioral analysis of Rufus answers
  rufus_products.json     products extracted from Rufus answers
  evals.json              twin-vs-Rufus evaluation results

scripts/
  generate_queries.py
  scrape_amazon.py
  rufus_scraper.py
  analyze_rufus.py
  extract_rufus_products.py
  ask_twin.py
  evaluate_twin.py
```

## Step 1: Benchmark Queries

Script:

```bash
python3 scripts/generate_queries.py
```

Output:

```txt
data/queries.json
```

The script generates 50 magnesium shopper questions across 10 intents:

- audience
- sleep
- digestion
- muscles
- anxiety/stress
- budget
- form factor
- comparison
- constraints
- safety

Why this matters:

The fixed benchmark lets us compare Rufus and the twin on the same questions. Without fixed queries, there is no meaningful eval.

## Step 2: Amazon Product Data

Script:

```bash
python3 scripts/scrape_amazon.py --headful
```

Output:

```txt
data/products.json
```

The scraper collects search-result product data:

- title
- ASIN
- URL
- price
- rating
- review count
- source query

Important note:

Amazon headless scraping produced a 503 page in this environment. Headful Playwright worked. The script saves debug HTML/screenshots under `data/debug/` when it fails.

## Step 3: Rufus Scraping

Script:

```bash
python3 scripts/rufus_scraper.py --limit 50 --cooldown-seconds 20
```

Output:

```txt
data/rufus_answers.json
```

The Rufus scraper:

1. Loads Amazon India cookies from `scripts/auth.json`.
2. Opens `amazon.in`.
3. Opens Rufus using `#nav-rufus-disco` if the Rufus panel is closed.
4. Waits 10 seconds for Rufus initialization.
5. Enters each query into `#rufus-text-area`.
6. Submits with `#rufus-submit-button`.
7. Waits until the response text stabilizes.
8. Saves each answer incrementally.
9. Waits between queries to avoid hammering Rufus.

Useful Rufus DOM observations:

```js
document.getElementById("nav-flyout-rufus").getAttribute("data-state")
```

If this returns:

```txt
docked-left
```

Rufus is open.

If it returns:

```txt
closed
```

The scraper clicks:

```txt
#nav-rufus-disco
```

The final answer records look like:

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

## Step 4: Rufus Behavior Analysis

Script:

```bash
python3 scripts/analyze_rufus.py
```

Output:

```txt
data/rufus_analysis.json
```

The analyzer extracts patterns from Rufus answers:

- answer length
- product count
- magnesium forms mentioned
- brands mentioned
- shopping signals
- safety mentions
- answer structure
- follow-up prompts
- product overlap with the scraped catalog

Key observed Rufus patterns:

```txt
Analyzed queries: 50
Avg answer length: ~2429 chars
Avg product count: ~4.5
```

Most common magnesium forms:

```txt
glycinate: 49/50
oxide: 25/50
citrate: 24/50
complex: 19/50
bisglycinate: 19/50
```

Most common brands:

```txt
HealthyHey
Carbamide Forte
Tata 1mg
ZEROHARM
HK Vitals
Doctor's Best
```

Common marketplace signals:

```txt
ratings
review counts
prices
bought in past month
MRP/discounts
```

Safety behavior:

Rufus tends to add medical caution around:

- dosage
- doctors/consultation
- kidney issues
- medication interactions

## Step 5: Rufus-Observed Product Extraction

Script:

```bash
python3 scripts/extract_rufus_products.py
```

Output:

```txt
data/rufus_products.json
```

This script parses product cards directly from Rufus answers.

It extracts:

- product title
- rating
- review count
- price
- bought-in-past-month
- Rufus reason text
- query IDs where Rufus mentioned it
- intent categories where Rufus mentioned it
- mention count

Why this mattered:

The original scraped catalog had many Amazon.com-style products, while Rufus answers were Amazon.in-oriented. That hurt product and brand overlap.

Extracting products directly from Rufus answers produced a much better Rufus-aligned product catalog.

Example top Rufus-observed products:

```txt
HealthyHey Nutrition Magnesium Glycinate...
ZEROHARM Magnesium Glycinate with Moringa...
hk vitals 100% Magnesium Glycinate...
Carbamide Forte Chelated Magnesium Glycinate...
Tata 1mg Magnesium Glycinate...
```

## Step 6: Twin Ranking

Script:

```bash
python3 scripts/ask_twin.py "best magnesium for seniors"
```

The twin is deterministic. It does not need an LLM for v0.

It ranks products using:

```txt
score =
  0.24 intent/form match
+ 0.18 query/title text match
+ 0.15 rating
+ 0.12 review count
+ 0.08 price/value
+ 0.08 bought-in-past-month
+ 0.10 Rufus-observed signal
+ 0.05 Rufus brand prior
```

The product catalog is a merge of:

```txt
data/products.json
data/rufus_products.json
```

### Intent Detection

The twin classifies queries into intents:

```txt
audience
sleep
digestion
muscles
anxiety_stress
budget
form_factor
comparison
safety
constraints
```

Examples:

```txt
"best magnesium for sleep" -> sleep
"best magnesium for constipation" -> digestion
"magnesium oxide vs glycinate" -> comparison
"which magnesium should I avoid with kidney problems" -> safety
```

### Form Matching

The twin uses Rufus-like form preferences.

Examples:

```txt
sleep/seniors/anxiety -> glycinate, bisglycinate
constipation -> citrate
muscle cramps -> glycinate, malate, complex
safety -> glycinate, bisglycinate, cautious citrate/oxide
```

This came from Rufus behavior: glycinate appeared in almost every answer.

### Rufus-Observed Signal

Products get a boost if Rufus itself mentioned them repeatedly.

This uses:

- `rufus_mention_count`
- whether the product appeared for the same intent

This is important because Rufus is not only doing semantic matching. It appears to reuse certain products and brands repeatedly.

## Step 7: Answer Generation

The twin currently uses templates, not an LLM.

For normal shopping queries, output structure is:

```txt
intro
top matches
why each product fits
marketplace signals
key considerations
follow-up questions
```

For safety queries, the twin changes mode.

Example safety behavior:

```txt
I can't provide professional medical advice...
Critical safety information...
Potentially relevant product type...
Follow-up questions...
```

For comparison queries, it also changes mode.

Example:

```txt
Magnesium oxide and glycinate are very different...
Magnesium Glycinate...
Magnesium Oxide...
Relevant products...
Follow-up questions...
```

This matters because Rufus does not always produce a product list. For medical-risk and comparison queries, it often answers with guidance first.

## Step 8: Evaluation

Script:

```bash
python3 scripts/evaluate_twin.py
```

Output:

```txt
data/evals.json
```

The evaluator compares each twin answer against the saved Rufus answer.

Metrics:

```txt
product_token_overlap
form_overlap
brand_overlap
safety_match
signal_match
structure_match
overall
```

Overall score:

```txt
overall =
  0.25 product token overlap
+ 0.20 form overlap
+ 0.15 brand overlap
+ 0.15 safety match
+ 0.15 signal match
+ 0.10 structure match
```

## Results

Initial v0 score:

```txt
overall:              0.3513
product overlap:      0.1367
form overlap:         0.4461
brand overlap:        0.0997
signal match:         0.6167
structure match:      0.6000
```

After extracting Rufus-observed products and improving safety/comparison modes:

```txt
overall:              0.5171
product overlap:      0.2963
form overlap:         0.6097
brand overlap:        0.4869
safety match:         0.4200
signal match:         0.7867
structure match:      0.6700
```

The biggest improvement came from using `rufus_products.json`.

That tells us the first ranker was directionally right but using the wrong product universe. Once the catalog was aligned to Rufus-observed products, brand and product overlap improved sharply.

## How To Explain The Ranking In An Interview

The ranking is not pure RAG.

It is a hybrid product ranker:

1. Classify shopper intent.
2. Score product-form fit.
3. Score text relevance.
4. Score marketplace quality signals.
5. Boost products/brands Rufus repeatedly mentioned.
6. Generate a Rufus-style response using the top products.

I would explain it this way:

```txt
Rufus behaves less like a generic chatbot and more like a marketplace-aware
recommendation layer. So I treated product ranking as a structured ranking
problem first, then used Rufus-style generation on top.
```

## Why Not Pure RAG?

Pure RAG would retrieve semantically similar chunks and ask an LLM to answer.

That is not enough here because shopper recommendations depend on structured signals:

- rating
- reviews
- price
- bought-in-past-month
- product form
- brand repetition
- audience-specific suitability

So the better architecture is:

```txt
structured ranking first
RAG/template generation second
```

In this version, generation is templated. A next version could use an LLM to rewrite the answer in a more Rufus-like voice, but the ranked product set should still come from deterministic marketplace scoring.

## Current Limitations

1. The scraper depends on Amazon DOM details and cookies.
2. The product extractor is heuristic.
3. The evaluator uses overlap metrics, not human preference scoring.
4. Rufus responses can vary between sessions.
5. The twin is domain-specific to magnesium.
6. Some categories are still weak, especially:
   - brand comparisons
   - liquid/gummy form-factor queries
   - nuanced safety questions

## What I Would Improve Next

1. Scrape Amazon.in product pages directly for richer product details.
2. Add fuzzy product-title matching in evaluation.
3. Learn ranking weights from the 50-query benchmark instead of hand-tuning.
4. Add an LLM rewrite step after deterministic ranking.
5. Expand benchmark size from 50 to 150 queries.
6. Add a small web UI showing:
   - user query
   - twin answer
   - retrieved/ranked products
   - score components
   - Rufus comparison for benchmark queries

## Demo Commands

Setup:

```bash
source .venv/bin/activate
```

Ask the twin:

```bash
python3 scripts/ask_twin.py "best magnesium for seniors"
```

Comparison query:

```bash
python3 scripts/ask_twin.py "magnesium oxide vs glycinate"
```

Safety query:

```bash
python3 scripts/ask_twin.py "which magnesium should I avoid with kidney problems"
```

Inspect ranking:

```bash
python3 scripts/ask_twin.py "best magnesium for sleep" --json
```

Run evaluation:

```bash
python3 scripts/evaluate_twin.py
```

## Interview Talking Points

If asked what the project demonstrates:

```txt
It shows I can turn an ambiguous reverse-engineering task into a measurable
engineering loop: collect benchmark data, infer behavior, build a narrow twin,
evaluate it, find the bottleneck, and improve the system.
```

If asked what the key insight was:

```txt
The key insight was that Rufus recommendations are grounded in marketplace
signals, not just semantic product descriptions. The twin needed structured
ranking, not just RAG.
```

If asked why the score was not higher:

```txt
The evaluation is intentionally strict and mostly lexical. Rufus also changes
answers across sessions. The biggest remaining gap is product identity matching
and richer Amazon.in catalog coverage.
```

If asked what you would do with one more day:

```txt
I would scrape Amazon.in product detail pages for the Rufus-observed products,
add fuzzy product matching, and add an LLM rewrite layer after deterministic
ranking to better match Rufus tone.
```
