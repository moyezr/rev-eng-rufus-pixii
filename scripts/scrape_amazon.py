#!/usr/bin/env python3
"""Scrape Amazon search result cards for magnesium supplement products.

This intentionally starts with search-result metadata because it is faster and
less fragile than product-page scraping. Detail-page enrichment can be added
after we know which ASINs matter.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus

from playwright.async_api import Page, TimeoutError as PlaywrightTimeoutError, async_playwright


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "products.json"
DEBUG_DIR = PROJECT_ROOT / "data" / "debug"

DEFAULT_SEARCHES = [
    "magnesium glycinate",
    "magnesium citrate",
    "magnesium for seniors",
    "magnesium for sleep",
    "magnesium supplement",
]


def parse_price(raw: str | None) -> tuple[float | None, str | None]:
    if not raw:
        return None, None
    currency = None
    normalized = raw.upper()
    if "$" in raw or "USD" in normalized:
        currency = "USD"
    elif "₹" in raw or "INR" in normalized:
        currency = "INR"
    elif "£" in raw or "GBP" in normalized:
        currency = "GBP"
    elif "€" in raw or "EUR" in normalized:
        currency = "EUR"

    match = re.search(r"\$?([0-9]+(?:\.[0-9]{2})?)", raw.replace(",", ""))
    return (float(match.group(1)) if match else None), currency


def parse_rating(raw: str | None) -> float | None:
    if not raw:
        return None
    match = re.search(r"([0-9.]+)", raw)
    return float(match.group(1)) if match else None


def parse_review_count(raw: str | None) -> int | None:
    if not raw:
        return None
    digits = re.sub(r"[^0-9]", "", raw)
    return int(digits) if digits else None


async def accept_cookies_if_present(page: Page) -> None:
    for selector in ("#sp-cc-accept", "input[name='accept']", "button:has-text('Accept')"):
        try:
            button = page.locator(selector).first
            if await button.count() > 0 and await button.is_visible():
                await button.click(timeout=1500)
                return
        except PlaywrightTimeoutError:
            continue


async def scrape_search_page(page: Page, query: str) -> list[dict[str, object]]:
    url = f"https://www.amazon.com/s?k={quote_plus(query)}"
    await page.goto(url, wait_until="domcontentloaded", timeout=45000)
    await accept_cookies_if_present(page)
    try:
        await page.wait_for_selector("[data-component-type='s-search-result']", timeout=30000)
    except PlaywrightTimeoutError as error:
        DEBUG_DIR.mkdir(parents=True, exist_ok=True)
        safe_query = re.sub(r"[^a-z0-9]+", "_", query.lower()).strip("_")
        html_path = DEBUG_DIR / f"amazon_{safe_query}.html"
        screenshot_path = DEBUG_DIR / f"amazon_{safe_query}.png"
        html_path.write_text(await page.content(), encoding="utf-8")
        await page.screenshot(path=screenshot_path, full_page=True)
        raise RuntimeError(
            "Amazon search results were not visible. "
            f"Saved debug HTML to {html_path} and screenshot to {screenshot_path}."
        ) from error

    cards = page.locator("[data-component-type='s-search-result']")
    count = await cards.count()
    products: list[dict[str, object]] = []

    for index in range(count):
        card = cards.nth(index)
        asin = await card.get_attribute("data-asin")
        if not asin:
            continue

        title_locator = card.locator("h2 span").first
        link_locator = card.locator("h2 a").first
        rating_locator = card.locator("span.a-icon-alt").first
        reviews_locator = card.locator("a[href*='customerReviews'] span").first
        price_locator = card.locator("span.a-price span.a-offscreen").first

        title = await title_locator.inner_text() if await title_locator.count() else ""
        href = await link_locator.get_attribute("href") if await link_locator.count() else None
        rating_text = await rating_locator.inner_text() if await rating_locator.count() else None
        reviews_text = await reviews_locator.inner_text() if await reviews_locator.count() else None
        price_text = await price_locator.inner_text() if await price_locator.count() else None

        if not title:
            continue
        price_amount, price_currency = parse_price(price_text)

        products.append(
            {
                "asin": asin,
                "title": title.strip(),
                "url": f"https://www.amazon.com{href}" if href and href.startswith("/") else f"https://www.amazon.com/dp/{asin}",
                "source_query": query,
                "raw_price": price_text,
                "price_amount": price_amount,
                "price_currency": price_currency,
                "rating": parse_rating(rating_text),
                "review_count": parse_review_count(reviews_text),
                "scraped_at": datetime.now(timezone.utc).isoformat(),
            }
        )

    return products


def merge_by_asin(existing: list[dict[str, object]], new: list[dict[str, object]]) -> list[dict[str, object]]:
    merged = {str(product["asin"]): product for product in existing if product.get("asin")}
    for product in new:
        asin = str(product["asin"])
        if asin in merged:
            prior_queries = set(str(merged[asin].get("source_query", "")).split(" | "))
            prior_queries.add(str(product["source_query"]))
            product["source_query"] = " | ".join(sorted(query for query in prior_queries if query))
        merged[asin] = {**merged.get(asin, {}), **product}
    return sorted(merged.values(), key=lambda item: str(item.get("asin")))


async def run(searches: list[str], output: Path, headful: bool) -> None:
    existing: list[dict[str, object]] = []
    if output.exists():
        existing = json.loads(output.read_text(encoding="utf-8"))

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=not headful)
        page = await browser.new_page(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        )

        scraped: list[dict[str, object]] = []
        for query in searches:
            print(f"Scraping: {query}")
            scraped.extend(await scrape_search_page(page, query))

        await browser.close()

    products = merge_by_asin(existing, scraped)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(products, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(products)} unique products to {output}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", action="append", dest="queries")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--headful", action="store_true")
    args = parser.parse_args()

    searches = args.queries or DEFAULT_SEARCHES
    asyncio.run(run(searches=searches, output=args.output, headful=args.headful))


if __name__ == "__main__":
    main()
