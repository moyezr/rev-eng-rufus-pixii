"""
Amazon Rufus Scraper
------------------------------------------------------------
Loads amazon.in cookies from auth.json, opens Rufus, sends benchmark
queries one-by-one, and saves structured responses to data/rufus_answers.json.

Usage:
    pip install playwright
    playwright install chromium
    python scripts/rufus_scraper.py --limit 3

Place auth.json in the same directory as this script.
"""

import json
import time
import asyncio
import argparse
import re
from datetime import datetime, timezone
from pathlib import Path

from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

# ─── CONFIG ──────────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parents[1]
AUTH_FILE    = Path(__file__).parent / "auth.json"
QUERIES_FILE = PROJECT_ROOT / "data" / "queries.json"
OUTPUT_FILE  = PROJECT_ROOT / "data" / "rufus_answers.json"
DEBUG_DIR    = PROJECT_ROOT / "data" / "debug"
AMAZON_URL   = "https://www.amazon.in"

RESPONSE_TIMEOUT_MS = 60_000   # max wait for Rufus to finish streaming
POLL_INTERVAL_MS    = 1_500    # how often to check if response has stabilised
RUFUS_INIT_WAIT_MS   = 10_000
QUERY_COOLDOWN_MS   = 15_000

# ─── HELPERS ─────────────────────────────────────────────────────────────────

def load_amazon_cookies(path: Path) -> list[dict]:
    """Read auth.json and return only the amazon.in cookies."""
    if not path.exists() or path.stat().st_size == 0:
        raise RuntimeError(f"{path} is missing or empty. Add amazon.in cookies before running.")

    raw = json.loads(path.read_text(encoding="utf-8"))
    raw_cookies = raw if isinstance(raw, list) else raw.get("cookies", [])

    def normalise_samesite(val):
        if not val:
            return "Lax"
        v = val.capitalize()
        return v if v in ("Strict", "Lax", "None") else "Lax"

    cookies = []
    for c in raw_cookies:
        domain = c.get("domain", "")
        if "amazon.in" not in domain.lower():
            continue

        cookie = {
            "name":     c["name"],
            "value":    c["value"],
            "domain":   domain,
            "path":     c.get("path", "/"),
            "httpOnly": bool(c.get("httpOnly", False)),
            "secure":   bool(c.get("secure", False)),
            "sameSite": normalise_samesite(c.get("sameSite")),
        }
        expires = c.get("expires")
        if isinstance(expires, (int, float)) and expires > 0:
            cookie["expires"] = int(expires)

        cookies.append(cookie)

    print(f"[auth] Loaded {len(cookies)} amazon.in cookies")
    if not cookies:
        raise RuntimeError("No amazon.in cookies found in auth.json.")
    return cookies


def load_queries(path: Path, limit: int | None) -> list[dict]:
    queries = json.loads(path.read_text(encoding="utf-8"))
    if limit:
        queries = queries[:limit]
    return queries


def write_results(results: list[dict]) -> None:
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")


async def save_debug_artifacts(page, label: str) -> None:
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    safe_label = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")
    html_path = DEBUG_DIR / f"rufus_{safe_label}.html"
    screenshot_path = DEBUG_DIR / f"rufus_{safe_label}.png"
    html_path.write_text(await page.content(), encoding="utf-8")
    await page.screenshot(path=screenshot_path, full_page=True)
    print(f"[debug] Saved {html_path} and {screenshot_path}")


def extract_product_mentions(text: str) -> list[str]:
    """Best-effort product-name extraction from Rufus text."""
    mentions: list[str] = []
    for line in text.splitlines():
        cleaned = re.sub(r"^[•*\-\d.)\s]+", "", line).strip()
        if not cleaned:
            continue
        if any(token in cleaned.lower() for token in ("magnesium", "doctor", "nature", "now ", "thorne")):
            mentions.append(cleaned[:180])
    return mentions[:8]


def clean_rufus_answer(raw_text: str, query: str) -> str:
    """Extract the current answer from Rufus panel transcript text."""
    text = raw_text.strip()
    markers = [
        f"Customer question\n{query}",
        f"Customer question {query}",
        query,
    ]
    for marker in markers:
        if marker in text:
            text = text.rsplit(marker, 1)[-1].strip()
            break

    cutoff_markers = [
        "Rufus has completed generating a response.",
        "Your feedback has been submitted!",
        "Select All That Apply",
    ]
    for marker in cutoff_markers:
        if marker in text:
            text = text.split(marker, 1)[0].strip()

    drop_lines = {
        "Checking on that...",
        "Summarising...",
        "Rufus is currently generating a response",
        "Drag to reposition this window",
        "×",
        "Get started",
        "What do you need help with today?",
    }
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line and line not in drop_lines]
    return "\n".join(lines).strip()


async def get_rufus_panel_text(page) -> str:
    return await page.evaluate("""() => {
        const panel = document.getElementById("nav-flyout-rufus");
        return panel ? panel.innerText.trim() : "";
    }""")


async def wait_for_stable_response(
    page,
    baseline_text: str,
    query: str,
    timeout_ms: int,
    poll_ms: int,
) -> str | None:
    """
    Poll the Rufus panel until the response text stops changing across
    two consecutive polls (streaming complete).  Returns the final text,
    or None if the timeout is hit before anything appears.
    """
    deadline = time.time() + timeout_ms / 1000
    previous_text = ""
    stable_count  = 0

    while time.time() < deadline:
        await asyncio.sleep(poll_ms / 1000)

        panel_text: str = await page.evaluate("""() => {
            // Primary: labelled answer blocks
            const bubbles = document.querySelectorAll(
                '#nav-flyout-rufus [data-csa-c-type="rufus-answer"], #nav-flyout-rufus .rufus-answer, #nav-flyout-rufus [id^="rufus-response"]'
            );
            if (bubbles.length > 0) {
                return Array.from(bubbles)
                    .map(el => (el.innerText || el.textContent || "").trim())
                    .filter(Boolean)
                    .join("\\n\\n");
            }
            // Fallback: entire Rufus panel text
            const panel = document.getElementById("nav-flyout-rufus");
            return panel ? panel.innerText.trim() : "";
        }""")
        current_text = clean_rufus_answer(panel_text.replace(baseline_text, "").strip(), query)
        if not current_text:
            current_text = clean_rufus_answer(panel_text, query)

        loading_phrases = (
            "checking on that",
            "summarising",
            "generating a response",
        )
        lower_text = current_text.lower()
        if any(phrase in lower_text for phrase in loading_phrases):
            previous_text = current_text
            stable_count = 0
            continue

        if current_text and current_text == previous_text:
            stable_count += 1
            if stable_count >= 2:
                return current_text
        else:
            stable_count  = 0
            previous_text = current_text

    # Return whatever we captured even if it never fully stabilised
    return previous_text or None


# ─── CORE SCRAPER ────────────────────────────────────────────────────────────

async def scrape_rufus(query_records: list[dict], query_cooldown_ms: int):
    cookies = load_amazon_cookies(AUTH_FILE)
    results = []

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=False,  # set True once confirmed working
            args=["--disable-blink-features=AutomationControlled"],
        )

        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1440, "height": 900},
        )

        # Inject cookies before any navigation
        await context.add_cookies(cookies)

        page = await context.new_page()

        # ── Navigate ──────────────────────────────────────────────────────
        print(f"[nav] Opening {AMAZON_URL} …")
        await page.goto(AMAZON_URL, wait_until="domcontentloaded", timeout=60_000)

        # ── Verify login ──────────────────────────────────────────────────
        try:
            account_text = await page.locator("#nav-link-accountList").text_content(timeout=10_000)
            if "sign in" in (account_text or "").lower():
                print("[warn] Appears NOT logged in — cookies may be expired.")
            else:
                print("[auth] Logged-in state detected ✓")
        except PlaywrightTimeout:
            print("[warn] Could not verify login state.")

        # ── Open Rufus panel if needed ────────────────────────────────────
        async def ensure_rufus_open():
            state: str = await page.evaluate("""() => {
                const panel = document.getElementById("nav-flyout-rufus");
                return panel ? panel.getAttribute("data-state") : null;
            }""")
            print(f"[rufus] Panel state: {state!r}")

            if state != "docked-left":
                print("[rufus] Opening Rufus panel …")
                await page.locator("#nav-rufus-disco").click()
                await page.wait_for_function(
                    """() =>
                        document.getElementById("nav-flyout-rufus")
                            ?.getAttribute("data-state") === "docked-left"
                    """,
                    timeout=15_000,
                )
                print("[rufus] Panel opened ✓")

        await ensure_rufus_open()
        print("[rufus] Waiting 10s for Rufus initialization …")
        await page.wait_for_timeout(RUFUS_INIT_WAIT_MS)

        # ── Send each query ───────────────────────────────────────────────
        for i, query_record in enumerate(query_records, start=1):
            query = query_record["question"]
            print(f"\n[query {i}/{len(query_records)}] {query!r}")
            baseline_text = await get_rufus_panel_text(page)

            textarea = page.locator("#rufus-text-area")
            await textarea.wait_for(state="visible", timeout=15_000)
            await textarea.click()
            await textarea.fill("")        # clear any prior text
            await textarea.fill(query)

            await page.wait_for_timeout(500)   # let Amazon's JS register input

            await page.locator("#rufus-submit-button").click()
            print("[query] Submitted — waiting for response …")

            try:
                response_text = await wait_for_stable_response(
                    page, baseline_text, query, RESPONSE_TIMEOUT_MS, POLL_INTERVAL_MS
                )
            except Exception as error:
                await save_debug_artifacts(page, query_record["id"])
                print(f"[response] Capture error: {error}")
                response_text = None

            if response_text:
                preview = response_text[:120].replace("\n", " ")
                print(f"[response] {preview} …")
                results.append({
                    "query_id": query_record["id"],
                    "question": query,
                    "intent": query_record.get("intent"),
                    "rufus_answer": response_text,
                    "mentioned_products": extract_product_mentions(response_text),
                    "status": "ok",
                    "captured_at": datetime.now(timezone.utc).isoformat(),
                })

            else:
                print("[response] No response captured within timeout.")
                results.append({
                    "query_id": query_record["id"],
                    "question": query,
                    "intent": query_record.get("intent"),
                    "rufus_answer": None,
                    "mentioned_products": [],
                    "status": "timeout",
                    "captured_at": datetime.now(timezone.utc).isoformat(),
                })

            write_results(results)

            # Brief pause between queries to avoid rate-limiting
            if i < len(query_records):
                print(f"[cooldown] Waiting {query_cooldown_ms / 1000:.1f}s before next query …")
                await page.wait_for_timeout(query_cooldown_ms)

        # ── Save results ──────────────────────────────────────────────────
        write_results(results)
        print(f"\n[done] {len(results)} result(s) saved to {OUTPUT_FILE}")

        await browser.close()
        return results


# ─── ENTRY POINT ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--queries", type=Path, default=QUERIES_FILE)
    parser.add_argument("--cooldown-seconds", type=float, default=QUERY_COOLDOWN_MS / 1000)
    args = parser.parse_args()

    asyncio.run(
        scrape_rufus(
            load_queries(args.queries, args.limit),
            query_cooldown_ms=int(args.cooldown_seconds * 1000),
        )
    )
