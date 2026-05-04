#!/usr/bin/env python3
"""Evaluate Rufus twin outputs against scraped Rufus answers."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import ask_twin  # noqa: E402


RUFUS_ANSWERS_FILE = PROJECT_ROOT / "data" / "rufus_answers.json"
PRODUCTS_FILE = PROJECT_ROOT / "data" / "products.json"
ANALYSIS_FILE = PROJECT_ROOT / "data" / "rufus_analysis.json"
OUTPUT_FILE = PROJECT_ROOT / "data" / "evals.json"

BRAND_HINTS = [
    "healthyhey",
    "carbamide forte",
    "tata 1mg",
    "zeroharm",
    "zero harm",
    "hk vitals",
    "doctor's best",
    "vlado",
    "yourhappylife",
    "nature made",
    "now",
    "thorne",
    "centrum",
    "pure nutrition",
    "pure encapsulations",
    "be bodywise",
    "man matters",
    "health veda",
]

SAFETY_PATTERNS = {
    "doctor": r"\b(doctor|physician|healthcare provider|medical professional|consult)\b",
    "kidney": r"\b(kidney|renal)\b",
    "medication": r"\b(medication|medicine|blood pressure|antibiotic|interaction)\b",
    "dosage": r"\b(dosage|dose|too much|daily limit|recommended amount)\b",
}

SIGNAL_PATTERNS = {
    "rating": r"\b[1-5]\.[0-9]\b|\bstars\b",
    "review_count": r"\([0-9][0-9,]{2,}\)|\breviews\b",
    "price": r"₹\s*\n?\s*[0-9][0-9,]*|\bINR\b|\bprice\b",
    "bought_past_month": r"\bbought in past month\b",
}

STRUCTURE_PATTERNS = {
    "intro": r"^[A-Z].{40,}",
    "product_list": r"\b(More details|Top matches|^\d+\.)\b",
    "key_considerations": r"\b(Key considerations|Important considerations|Things to consider)\b",
    "followups": r"\?",
}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def extract_brands(text: str) -> set[str]:
    normalized = normalize(text)
    return {brand for brand in BRAND_HINTS if normalize(brand) in normalized}


def extract_forms(text: str) -> set[str]:
    return set(ask_twin.detect_forms(text))


def extract_flags(text: str, patterns: dict[str, str]) -> set[str]:
    return {name for name, pattern in patterns.items() if re.search(pattern, text, flags=re.I | re.M)}


def extract_product_tokens(text: str) -> set[str]:
    """Approximate product overlap with brand/form/title-signature tokens."""
    tokens = set()
    for line in text.splitlines():
        norm_line = normalize(line)
        if len(norm_line) < 20:
            continue
        if "magnesium" not in norm_line and not any(normalize(brand) in norm_line for brand in BRAND_HINTS):
            continue
        for token in norm_line.split():
            if len(token) > 5 and token not in {"magnesium", "supplement", "supplements", "tablets", "capsules"}:
                tokens.add(token)
    return tokens


def score_record(
    row: dict[str, Any],
    products: list[dict[str, Any]],
    analysis: dict[str, Any],
    limit: int,
) -> dict[str, Any]:
    question = row["question"]
    rufus_answer = row.get("rufus_answer") or ""
    ranked = ask_twin.rank_products(question, products, analysis)
    twin_answer = ask_twin.answer(question, ranked, limit)

    rufus_forms = extract_forms(rufus_answer)
    twin_forms = extract_forms(twin_answer)
    rufus_brands = extract_brands(rufus_answer)
    twin_brands = extract_brands(twin_answer)
    rufus_safety = extract_flags(rufus_answer, SAFETY_PATTERNS)
    twin_safety = extract_flags(twin_answer, SAFETY_PATTERNS)
    rufus_signals = extract_flags(rufus_answer, SIGNAL_PATTERNS)
    twin_signals = extract_flags(twin_answer, SIGNAL_PATTERNS)
    rufus_structure = extract_flags(rufus_answer, STRUCTURE_PATTERNS)
    twin_structure = extract_flags(twin_answer, STRUCTURE_PATTERNS)

    product_token_overlap = jaccard(extract_product_tokens(rufus_answer), extract_product_tokens(twin_answer))
    form_overlap = jaccard(rufus_forms, twin_forms)
    brand_overlap = jaccard(rufus_brands, twin_brands)
    safety_match = jaccard(rufus_safety, twin_safety)
    signal_match = jaccard(rufus_signals, twin_signals)
    structure_match = jaccard(rufus_structure, twin_structure)
    overall = (
        0.25 * product_token_overlap
        + 0.20 * form_overlap
        + 0.15 * brand_overlap
        + 0.15 * safety_match
        + 0.15 * signal_match
        + 0.10 * structure_match
    )

    return {
        "query_id": row["query_id"],
        "question": question,
        "intent": row.get("intent"),
        "scores": {
            "overall": round(overall, 4),
            "product_token_overlap": round(product_token_overlap, 4),
            "form_overlap": round(form_overlap, 4),
            "brand_overlap": round(brand_overlap, 4),
            "safety_match": round(safety_match, 4),
            "signal_match": round(signal_match, 4),
            "structure_match": round(structure_match, 4),
        },
        "rufus": {
            "forms": sorted(rufus_forms),
            "brands": sorted(rufus_brands),
            "safety": sorted(rufus_safety),
            "signals": sorted(rufus_signals),
            "structure": sorted(rufus_structure),
        },
        "twin": {
            "forms": sorted(twin_forms),
            "brands": sorted(twin_brands),
            "safety": sorted(twin_safety),
            "signals": sorted(twin_signals),
            "structure": sorted(twin_structure),
            "top_products": [
                {
                    "asin": product.get("asin"),
                    "title": product.get("title"),
                    "score": product.get("score"),
                    "components": product.get("score_components"),
                }
                for product in ranked[:limit]
            ],
            "answer": twin_answer,
        },
    }


def summarize(evals: list[dict[str, Any]]) -> dict[str, Any]:
    score_keys = list(evals[0]["scores"].keys()) if evals else []
    by_intent: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in evals:
        by_intent[item.get("intent") or "unknown"].append(item)

    lowest = sorted(evals, key=lambda item: item["scores"]["overall"])[:10]
    return {
        "total_queries": len(evals),
        "average_scores": {
            key: round(mean(item["scores"][key] for item in evals), 4)
            for key in score_keys
        },
        "by_intent": {
            intent: {
                "count": len(items),
                "overall": round(mean(item["scores"]["overall"] for item in items), 4),
                "form_overlap": round(mean(item["scores"]["form_overlap"] for item in items), 4),
                "brand_overlap": round(mean(item["scores"]["brand_overlap"] for item in items), 4),
                "safety_match": round(mean(item["scores"]["safety_match"] for item in items), 4),
            }
            for intent, items in sorted(by_intent.items())
        },
        "lowest_overall": [
            {
                "query_id": item["query_id"],
                "question": item["question"],
                "intent": item.get("intent"),
                "overall": item["scores"]["overall"],
            }
            for item in lowest
        ],
        "twin_brand_counts": Counter(
            brand for item in evals for brand in item["twin"]["brands"]
        ).most_common(),
        "rufus_brand_counts": Counter(
            brand for item in evals for brand in item["rufus"]["brands"]
        ).most_common(),
    }


def print_report(summary: dict[str, Any]) -> None:
    print(f"Evaluated {summary['total_queries']} queries")
    print("Average scores:")
    for key, value in summary["average_scores"].items():
        print(f"  {key}: {value}")
    print("\nLowest overall:")
    for item in summary["lowest_overall"][:5]:
        print(f"  {item['overall']}: {item['query_id']} - {item['question']}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rufus-answers", type=Path, default=RUFUS_ANSWERS_FILE)
    parser.add_argument("--products", type=Path, default=PRODUCTS_FILE)
    parser.add_argument("--analysis", type=Path, default=ANALYSIS_FILE)
    parser.add_argument("--output", type=Path, default=OUTPUT_FILE)
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()

    rows = load_json(args.rufus_answers)
    products = ask_twin.load_product_catalog(args.products)
    analysis = load_json(args.analysis)
    evals = [score_record(row, products, analysis, args.limit) for row in rows]
    output = {"summary": summarize(evals), "evals": evals}

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print_report(output["summary"])
    print(f"\nWrote evals to {args.output}")


if __name__ == "__main__":
    main()
