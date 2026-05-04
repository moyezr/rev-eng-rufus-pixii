# Rufus Twin Demo UI

Next.js demo app for the magnesium Rufus twin.

## Run

```bash
npm install
cp .env.example .env
npm run dev
```

Open:

```txt
http://localhost:3000
```

## Backend

The app uses Next.js API routes:

- `POST /api/ask` calls `../scripts/ask_twin.py --json`
- `GET /api/summary` reads `../data/evals.json` and `../data/rufus_analysis.json`
- `POST /api/evidence` returns ranked products plus closest Rufus benchmark answer
- `POST /api/chat` uses the Vercel AI SDK with OpenAI to rewrite retrieved evidence as Markdown

No separate FastAPI service is needed for this demo.

Set `OPENAI_API_KEY` in `.env` for the chat route. `OPENAI_MODEL` defaults to
`gpt-4o-mini` and can be changed without touching code.

## Product Images

Product image URLs live in `../data/rufus_products.json`. Refresh them from
Amazon product pages with:

```bash
cd ..
.venv/bin/python scripts/enrich_product_images.py --limit 30 --headful
```

The script searches Amazon India, opens the individual product page, and reads
`#landingImage.src`.
