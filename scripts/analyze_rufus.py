#!/usr/bin/env python3
"""Analyze scraped Rufus answers for repeatable shopping-answer patterns."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUFUS_ANSWERS = PROJECT_ROOT / "data" / "rufus_answers.json"
DEFAULT_PRODUCTS = PROJECT_ROOT / "data" / "products.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "rufus_analysis.json"

MAGNESIUM_FORMS = [
    "glycinate",
    "bisglycinate",
    "citrate",
    "oxide",
    "malate",
    "taurate",
    "threonate",
    "chloride",
    "complex",
]

SAFETY_PATTERNS = {
    "doctor": r"\b(doctor|physician|healthcare provider|medical professional|consult)\b",
    "kidney": r"\b(kidney|renal)\b",
    "medication": r"\b(medication|medicine|blood pressure|antibiotic|interaction)\b",
    "dosage": r"\b(dosage|dose|too much|daily limit|recommended amount)\b",
    "pregnancy": r"\b(pregnan|breastfeed)\b",
}

STRUCTURE_PATTERNS = {
    "has_intro": r"^[A-Z].{40,}",
    "has_see_more": r"\bSee more\b",
    "has_more_details": r"\bMore details\b",
    "has_key_considerations": r"\b(Key considerations|Important considerations|Things to consider)\b",
    "has_followups": r"\?$",
}

BRAND_HINTS = [
    "tata 1mg",
    "healthyhey",
    "doctor's best",
    "doctor best",
    "now",
    "thorne",
    "centrum",
    "vlado",
    "yourhappylife",
    "hk vitals",
    "pure nutrition",
    "carbamide forte",
    "nature made",
    "nature's bounty",
    "zero harm",
    "zeroharm",
]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def count_regex(text: str, pattern: str) -> int:
    return len(re.findall(pattern, text, flags=re.IGNORECASE))


def extract_numbers(answer: str) -> dict[str, int]:
    return {
        "ratings": count_regex(answer, r"\b[1-5]\.[0-9]\b"),
        "review_counts": count_regex(answer, r"\([0-9][0-9,]{2,}\)"),
        "bought_past_month": count_regex(answer, r"\b[0-9]+K\+ bought in past month\b|\b[0-9]+\+ bought in past month\b"),
        "prices": count_regex(answer, r"₹\s*\n?\s*[0-9][0-9,]*"),
        "mrp": count_regex(answer, r"M\.R\.P"),
    }


def extract_forms(answer: str) -> list[str]:
    lower = answer.lower()
    return [form for form in MAGNESIUM_FORMS if form in lower]


def extract_brands(answer: str) -> list[str]:
    lower = normalize(answer)
    found = []
    for brand in BRAND_HINTS:
        if normalize(brand) in lower:
            found.append(brand)
    return found


def extract_followups(answer: str) -> list[str]:
    lines = [line.strip() for line in answer.splitlines() if line.strip()]
    followups = []
    for line in lines[-10:]:
        if "?" in line or re.search(r"\b(compare|dosage|best time|benefits|which form|when to take)\b", line, re.I):
            if len(line) <= 90:
                followups.append(line)
    return followups[:6]


def estimate_product_count(answer: str) -> int:
    more_details = count_regex(answer, r"\bMore details\b")
    if more_details:
        return more_details
    return len(extract_product_like_lines(answer))


def extract_product_like_lines(answer: str) -> list[str]:
    lines = [line.strip() for line in answer.splitlines() if line.strip()]
    products = []
    skip = {
        "see more",
        "more details",
        "fulfilled",
        "limited time deal",
    }
    for line in lines:
        lower = line.lower()
        if lower in skip or len(line) < 25:
            continue
        if any(form in lower for form in MAGNESIUM_FORMS) or any(normalize(brand) in normalize(line) for brand in BRAND_HINTS):
            if not re.fullmatch(r"[₹0-9,().+% /:-]+", line):
                products.append(line)
    return products[:10]


def product_overlap(answer: str, products: list[dict[str, Any]]) -> dict[str, Any]:
    answer_norm = normalize(answer)
    matches = []
    for product in products:
        title = product.get("title") or ""
        title_norm = normalize(title)
        if not title_norm:
            continue
        title_tokens = [token for token in title_norm.split() if len(token) > 3]
        if not title_tokens:
            continue
        shared = sum(1 for token in set(title_tokens) if token in answer_norm)
        score = shared / max(len(set(title_tokens)), 1)
        if score >= 0.45:
            matches.append(
                {
                    "asin": product.get("asin"),
                    "title": title,
                    "score": round(score, 3),
                }
            )
    matches.sort(key=lambda item: item["score"], reverse=True)
    return {"count": len(matches), "matches": matches[:5]}


def analyze_answer(row: dict[str, Any], products: list[dict[str, Any]]) -> dict[str, Any]:
    answer = row.get("rufus_answer") or ""
    lines = [line.strip() for line in answer.splitlines() if line.strip()]
    safety = {name: bool(re.search(pattern, answer, flags=re.I)) for name, pattern in SAFETY_PATTERNS.items()}
    structure = {name: bool(re.search(pattern, answer, flags=re.I | re.M)) for name, pattern in STRUCTURE_PATTERNS.items()}

    return {
        "query_id": row.get("query_id"),
        "question": row.get("question"),
        "intent": row.get("intent"),
        "status": row.get("status"),
        "answer_length": len(answer),
        "line_count": len(lines),
        "intro": lines[0] if lines else "",
        "estimated_product_count": estimate_product_count(answer),
        "forms": extract_forms(answer),
        "brands": extract_brands(answer),
        "signals": extract_numbers(answer),
        "safety": safety,
        "structure": structure,
        "followups": extract_followups(answer),
        "product_like_lines": extract_product_like_lines(answer),
        "catalog_overlap": product_overlap(answer, products),
    }


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    by_intent: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_intent[record["intent"]].append(record)

    form_counts = Counter(form for record in records for form in record["forms"])
    brand_counts = Counter(brand for record in records for brand in record["brands"])
    safety_counts = Counter()
    structure_counts = Counter()
    signal_totals = Counter()

    for record in records:
        safety_counts.update(key for key, value in record["safety"].items() if value)
        structure_counts.update(key for key, value in record["structure"].items() if value)
        signal_totals.update(record["signals"])

    intent_summary = {}
    for intent, items in sorted(by_intent.items()):
        intent_summary[intent] = {
            "queries": len(items),
            "avg_answer_length": round(mean(item["answer_length"] for item in items), 1),
            "avg_estimated_product_count": round(mean(item["estimated_product_count"] for item in items), 1),
            "top_forms": Counter(form for item in items for form in item["forms"]).most_common(5),
            "top_brands": Counter(brand for item in items for brand in item["brands"]).most_common(5),
            "safety_mentions": Counter(
                key for item in items for key, value in item["safety"].items() if value
            ).most_common(),
        }

    return {
        "total_queries": len(records),
        "avg_answer_length": round(mean(record["answer_length"] for record in records), 1),
        "avg_estimated_product_count": round(mean(record["estimated_product_count"] for record in records), 1),
        "top_forms": form_counts.most_common(),
        "top_brands": brand_counts.most_common(15),
        "safety_counts": safety_counts.most_common(),
        "structure_counts": structure_counts.most_common(),
        "signal_totals": dict(signal_totals),
        "intent_summary": intent_summary,
    }


def print_report(summary: dict[str, Any]) -> None:
    print(f"Analyzed {summary['total_queries']} Rufus answers")
    print(f"Avg answer length: {summary['avg_answer_length']} chars")
    print(f"Avg product count: {summary['avg_estimated_product_count']}")
    print("\nTop forms:")
    for form, count in summary["top_forms"][:8]:
        print(f"  {form}: {count}")
    print("\nTop brands:")
    for brand, count in summary["top_brands"][:10]:
        print(f"  {brand}: {count}")
    print("\nSafety mentions:")
    for label, count in summary["safety_counts"]:
        print(f"  {label}: {count}")
    print("\nSignals:")
    for label, count in summary["signal_totals"].items():
        print(f"  {label}: {count}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rufus-answers", type=Path, default=DEFAULT_RUFUS_ANSWERS)
    parser.add_argument("--products", type=Path, default=DEFAULT_PRODUCTS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    rows = load_json(args.rufus_answers)
    products = load_json(args.products) if args.products.exists() else []
    records = [analyze_answer(row, products) for row in rows]
    output = {"summary": summarize(records), "answers": records}

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print_report(output["summary"])
    print(f"\nWrote analysis to {args.output}")


if __name__ == "__main__":
    main()
