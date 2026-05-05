# Rufus Reverse Engineer

A mini product that reverse-engineers how Amazon Rufus answers magnesium supplement questions, then turns those patterns into a seller-facing listing audit tool.

The core product insight: sellers do not just need another shopping chatbot. They need to understand why Rufus recommends competitors and what listing metadata they should improve to appear in Rufus-style answers.

## What This Does

- Scrapes Amazon magnesium supplement search results.
- Collects Rufus answers for 50 magnesium shopper queries.
- Analyzes repeated Rufus patterns: forms, brands, phrases, safety language, and product signals.
- Builds a deterministic Rufus-style ranking model.
- Ships a Next.js demo with two surfaces:
  - shopper chat demo
  - seller listing audit page

## Monorepo Layout

```txt
.
├── data/                 # Offline pipeline outputs
├── frontend/             # Production-ready Next.js app
├── scripts/              # Python scraping, enrichment, analysis, eval pipeline
├── src/rufus_twin/       # Shared Python schema helpers
├── REPORT.md             # Interview/project deep dive
└── requirements.txt      # Python pipeline dependencies
```

## Best Demo Path

For the application video, focus on:

```txt
frontend/audit
```

The audit page is the highest-value user-facing product. It lets an Amazon seller paste a listing and target Rufus query, then returns:

- Rufus SEO score
- missing high-signal phrases
- marketplace signal gaps
- color-coded listing suggestions
- competitor products Rufus-style ranking favors

## Run The Production Demo Locally

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open:

```txt
http://localhost:3000
```

Set `OPENAI_API_KEY` in `frontend/.env` for the chat route. The audit page works from bundled JSON data and does not need Python at request time.

## Production Architecture

```txt
Offline Python pipeline
Amazon/Rufus scraping -> analysis -> JSON artifacts

Production Next.js app
bundled JSON -> TypeScript ranking engine -> API routes -> UI
```

Python is intentionally offline-only. The deployed app does not scrape Amazon live and does not spawn Python scripts.

## Deploy To Vercel

Use `frontend/` as the Vercel project root.

Required env var:

```txt
OPENAI_API_KEY=...
```

Optional env var:

```txt
OPENAI_MODEL=gpt-4o-mini
```

Build command:

```bash
npm run build
```

## Offline Pipeline

Set up Python:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
```

Typical flow:

```bash
python3 scripts/generate_queries.py
python3 scripts/scrape_amazon.py --headful
python3 scripts/rufus_scraper.py --limit 50 --cooldown-seconds 20
python3 scripts/analyze_rufus.py
python3 scripts/extract_rufus_products.py
python3 scripts/evaluate_twin.py
```

To refresh frontend data after regenerating artifacts:

```bash
cp data/products.json data/rufus_products.json data/rufus_answers.json data/rufus_analysis.json data/evals.json frontend/data/
```

## Tools And APIs Used

- Playwright for Amazon and Rufus browser automation.
- Python for scraping, analysis, ranking experiments, and evaluation.
- Next.js API routes for production backend endpoints.
- TypeScript ranking engine for Vercel-compatible inference.
- Vercel AI SDK and OpenAI for the natural-language chat response.
- Tailwind and shadcn-style components for the UI.

## Important Notes

- `scripts/auth.json` contains Amazon cookies and is gitignored.
- `data/debug/` contains scraper debug artifacts and is gitignored.
- Do not run Rufus scraping in production request handlers.
- The deployed app should rely on precomputed JSON artifacts in `frontend/data`.
