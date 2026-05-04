#!/usr/bin/env python3
"""Enrich Rufus-observed products with Amazon cover image URLs.

For each product, search Amazon India by title, open the first result, and read
the `src` of `#landingImage`.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
from pathlib import Path
from urllib.parse import quote_plus

from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import async_playwright


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PRODUCTS = PROJECT_ROOT / "data" / "rufus_products.json"
AUTH_FILE = PROJECT_ROOT / "scripts" / "auth.json"
DEBUG_DIR = PROJECT_ROOT / "data" / "debug"


def safe_slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:80]


async def get_image_for_title(page, title: str) -> tuple[str | None, str | None]:
    await page.goto(f"https://www.amazon.in/s?k={quote_plus(title)}", wait_until="domcontentloaded", timeout=60_000)
    try:
        result_link = page.locator(
            "[data-component-type='s-search-result'] a[href*='/dp/'], "
            "a.a-link-normal[href*='/dp/']"
        ).first
        await result_link.wait_for(timeout=20_000)
        href = await result_link.get_attribute("href")
        if not href:
            return None, None
        product_url = href if href.startswith("http") else f"https://www.amazon.in{href}"
        await page.goto(product_url, wait_until="domcontentloaded", timeout=60_000)
        await page.wait_for_selector("#landingImage", timeout=20_000)
        image_url = await page.locator("#landingImage").first.get_attribute("src")
        canonical = await page.locator("link[rel='canonical']").first.get_attribute("href")
        return image_url, canonical or product_url
    except PlaywrightTimeoutError:
        DEBUG_DIR.mkdir(parents=True, exist_ok=True)
        await page.screenshot(path=DEBUG_DIR / f"image_{safe_slug(title)}.png", full_page=True)
        return None, None


def load_amazon_cookies() -> list[dict]:
    if not AUTH_FILE.exists() or AUTH_FILE.stat().st_size == 0:
        return []
    raw = json.loads(AUTH_FILE.read_text(encoding="utf-8"))
    raw_cookies = raw if isinstance(raw, list) else raw.get("cookies", [])
    cookies = []
    for cookie in raw_cookies:
        domain = cookie.get("domain", "")
        if "amazon.in" not in domain.lower():
            continue
        same_site = cookie.get("sameSite") or "Lax"
        same_site = same_site.capitalize()
        if same_site not in {"Strict", "Lax", "None"}:
            same_site = "Lax"
        item = {
            "name": cookie["name"],
            "value": cookie["value"],
            "domain": domain,
            "path": cookie.get("path", "/"),
            "httpOnly": bool(cookie.get("httpOnly", False)),
            "secure": bool(cookie.get("secure", False)),
            "sameSite": same_site,
        }
        expires = cookie.get("expires")
        if isinstance(expires, (int, float)) and expires > 0:
            item["expires"] = int(expires)
        cookies.append(item)
    return cookies


async def run(products_path: Path, limit: int, headful: bool) -> None:
    products = json.loads(products_path.read_text(encoding="utf-8"))
    pending = [product for product in products if not product.get("image_url")]
    if limit:
        pending = pending[:limit]

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=not headful)
        context = await browser.new_context(
            viewport={"width": 1440, "height": 1000},
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        )
        cookies = load_amazon_cookies()
        if cookies:
            await context.add_cookies(cookies)
        page = await context.new_page()

        for index, product in enumerate(pending, start=1):
            print(f"[{index}/{len(pending)}] {product['title'][:90]}", flush=True)
            image_url, product_url = await get_image_for_title(page, product["title"])
            if image_url:
                product["image_url"] = image_url
                product["url"] = product_url or product.get("url")
                print("  image found", flush=True)
            else:
                print("  image not found", flush=True)
            products_path.write_text(json.dumps(products, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            await page.wait_for_timeout(1200)

        await context.close()
        await browser.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--products", type=Path, default=DEFAULT_PRODUCTS)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--headful", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args.products, args.limit, args.headful))


if __name__ == "__main__":
    main()
