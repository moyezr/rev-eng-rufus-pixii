# Rufus Twin Frontend

Production-ready Next.js demo for the Rufus reverse-engineering project.

This app has two product surfaces:

- `/` - shopper-facing Rufus-style chat demo.
- `/audit` - seller-facing Rufus SEO audit for Amazon listings.

The audit page is the main product demo because it gives sellers clear actions to improve their chances of being recommended by Rufus-style shopping assistants.

## Tech Stack

- Next.js App Router
- TypeScript
- Tailwind CSS
- shadcn-style UI primitives
- Vercel AI SDK
- OpenAI chat model
- Bundled JSON data in `frontend/data`

## Run Locally

```bash
npm install
cp .env.example .env
npm run dev
```

Open:

```txt
http://localhost:3000
```

## Environment Variables

Required for chat:

```txt
OPENAI_API_KEY=...
```

Optional:

```txt
OPENAI_MODEL=gpt-4o-mini
```

The audit page and deterministic evidence APIs work from local JSON data. They do not require Python or live scraping.

## API Routes

- `POST /api/ask` - returns deterministic Rufus-style answer and ranked products.
- `POST /api/evidence` - returns ranked products plus closest captured Rufus answer.
- `POST /api/audit` - scores listing metadata and returns seller suggestions.
- `POST /api/chat` - streams a natural-language answer using the Vercel AI SDK.
- `GET /api/summary` - returns evaluation and Rufus analysis summary.

## Production Data Flow

```txt
frontend/data/*.json
  -> lib/server/twin-engine.ts
  -> API routes
  -> chat and audit UI
```

`lib/server/twin-engine.ts` is the TypeScript port of the original Python ranking logic. This keeps the Vercel deployment self-contained and avoids spawning Python at request time.

## Deploy To Vercel

Use this folder as the Vercel project root:

```txt
frontend/
```

Build command:

```bash
npm run build
```

Output/runtime:

```txt
Next.js default
```

Add `OPENAI_API_KEY` in Vercel project settings.

## Refreshing Data

Regenerate artifacts from the repo root with the Python pipeline, then copy them here:

```bash
cp ../data/products.json ../data/rufus_products.json ../data/rufus_answers.json ../data/rufus_analysis.json ../data/evals.json data/
```

Then verify:

```bash
npm run build
```
