# `rufus_twin` Python Package

Small shared Python package for schema helpers used by the offline pipeline.

Current scope is intentionally narrow:

- keep shared data shapes in one place
- support scraper/analyzer scripts
- avoid coupling production frontend code to Python

The production app uses the TypeScript engine in:

```txt
frontend/lib/server/twin-engine.ts
```

Python remains useful for scraping, experimentation, and evaluation, but it is not part of the Vercel request path.
