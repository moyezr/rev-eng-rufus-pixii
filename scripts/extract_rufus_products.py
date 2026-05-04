#!/usr/bin/env python3
"""Extract product cards mentioned inside scraped Rufus answers."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUFUS_ANSWERS_FILE = PROJECT_ROOT / "data" / "rufus_answers.json"
OUTPUT_FILE = PROJECT_ROOT / "data" / "rufus_products.json"


def normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def stable_id(text: str) -> str:
    digest = hashlib.sha1(normalize(text).encode("utf-8")).hexdigest()[:12]
    return f"rufus_{digest}"


def parse_rating(line: str) -> float | None:
    if re.fullmatch(r"[1-5]\.[0-9]", line.strip()):
        return float(line.strip())
    return None


def parse_review_count(line: str) -> int | None:
    match = re.fullmatch(r"\(([0-9,]+)\)", line.strip())
    return int(match.group(1).replace(",", "")) if match else None


def parse_bought(line: str) -> int | None:
    match = re.search(r"([0-9]+)K\+ bought in past month", line, flags=re.I)
    if match:
        return int(match.group(1)) * 1000
    match = re.search(r"([0-9]+)\+ bought in past month", line, flags=re.I)
    return int(match.group(1)) if match else None


def parse_price(lines: list[str]) -> tuple[str | None, float | None]:
    for i, line in enumerate(lines):
        if line.strip() != "₹":
            continue
        whole = None
        paise = "00"
        for next_line in lines[i + 1 : i + 4]:
            cleaned = next_line.replace(",", "").strip()
            if cleaned.isdigit() and whole is None:
                whole = cleaned
            elif cleaned.isdigit() and whole is not None:
                paise = cleaned[:2].ljust(2, "0")
                break
        if whole:
            raw = f"₹{int(whole):,}.{paise}"
            return raw, float(f"{whole}.{paise}")
    return None, None


def looks_like_product_title(line: str) -> bool:
    lower = line.lower()
    if len(line) < 35 or len(line) > 260:
        return False
    if "magnesium" not in lower and not any(brand in lower for brand in ("centrum", "tata 1mg", "healthyhey")):
        return False
    if lower.startswith(("for ", "key ", "choose ", "look ", "magnesium is ", "magnesium can ")):
        return False
    if lower in {"magnesium glycinate", "magnesium citrate", "high absorption magnesium"}:
        return False
    return True


def extract_cards(answer: str) -> list[dict[str, Any]]:
    lines = [line.strip() for line in answer.splitlines() if line.strip()]
    cards = []
    i = 0
    while i < len(lines):
        title = lines[i]
        window = lines[i + 1 : i + 18]
        rating_index = next((j for j, line in enumerate(window, start=i + 1) if parse_rating(line) is not None), None)
        if not looks_like_product_title(title) or rating_index is None:
            i += 1
            continue

        end = next((j for j in range(i + 1, min(i + 35, len(lines))) if lines[j].lower() == "more details"), min(i + 25, len(lines)))
        block = lines[i:end]
        rating = next((parse_rating(line) for line in block if parse_rating(line) is not None), None)
        review_count = next((parse_review_count(line) for line in block if parse_review_count(line) is not None), None)
        bought_past_month = next((parse_bought(line) for line in block if parse_bought(line) is not None), None)
        raw_price, price_amount = parse_price(block)
        reason = block[-1] if len(block) > 3 and not re.fullmatch(r"[₹0-9,().+% /:-]+", block[-1]) else None

        cards.append(
            {
                "asin": stable_id(title),
                "title": title,
                "url": None,
                "source": "rufus",
                "raw_price": raw_price,
                "price_amount": price_amount,
                "price_currency": "INR" if price_amount is not None else None,
                "rating": rating,
                "review_count": review_count,
                "bought_past_month": bought_past_month,
                "rufus_reason": reason,
            }
        )
        i = max(end + 1, i + 1)
    return cards


def merge_products(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    query_ids: dict[str, set[str]] = defaultdict(set)
    intents: dict[str, set[str]] = defaultdict(set)
    questions: dict[str, set[str]] = defaultdict(set)

    for row in rows:
        for product in extract_cards(row.get("rufus_answer") or ""):
            key = normalize(product["title"])
            existing = merged.get(key, {})
            merged[key] = {
                **product,
                **{k: v for k, v in existing.items() if v is not None},
            }
            query_ids[key].add(row["query_id"])
            intents[key].add(row.get("intent") or "unknown")
            questions[key].add(row.get("question") or "")

    output = []
    for key, product in merged.items():
        product["rufus_query_ids"] = sorted(query_ids[key])
        product["rufus_intents"] = sorted(intents[key])
        product["source_query"] = " | ".join(sorted(questions[key]))
        product["rufus_mention_count"] = len(query_ids[key])
        output.append(product)

    output.sort(key=lambda item: (-item["rufus_mention_count"], item["title"]))
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rufus-answers", type=Path, default=RUFUS_ANSWERS_FILE)
    parser.add_argument("--output", type=Path, default=OUTPUT_FILE)
    args = parser.parse_args()

    rows = json.loads(args.rufus_answers.read_text(encoding="utf-8"))
    products = merge_products(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(products, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Extracted {len(products)} Rufus-observed products to {args.output}")


if __name__ == "__main__":
    main()
