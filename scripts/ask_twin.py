#!/usr/bin/env python3
"""Ask the deterministic Rufus twin for a magnesium shopping answer."""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PRODUCTS_FILE = PROJECT_ROOT / "data" / "products.json"
RUFUS_PRODUCTS_FILE = PROJECT_ROOT / "data" / "rufus_products.json"
ANALYSIS_FILE = PROJECT_ROOT / "data" / "rufus_analysis.json"

FORM_PRIORS = {
    "audience": {"glycinate": 1.0, "bisglycinate": 0.95, "taurate": 0.7, "complex": 0.6, "citrate": 0.45},
    "sleep": {"glycinate": 1.0, "bisglycinate": 0.95, "threonate": 0.75, "complex": 0.5},
    "digestion": {"citrate": 1.0, "oxide": 0.65, "complex": 0.55, "glycinate": 0.35},
    "muscles": {"glycinate": 0.9, "malate": 0.85, "complex": 0.8, "citrate": 0.55},
    "anxiety_stress": {"glycinate": 1.0, "bisglycinate": 0.95, "threonate": 0.7, "complex": 0.45},
    "budget": {"glycinate": 0.75, "citrate": 0.6, "oxide": 0.55, "complex": 0.5},
    "form_factor": {"glycinate": 0.75, "citrate": 0.6, "complex": 0.55},
    "comparison": {"glycinate": 0.8, "citrate": 0.75, "oxide": 0.6, "complex": 0.55},
    "constraints": {"glycinate": 0.85, "bisglycinate": 0.8, "complex": 0.55},
    "safety": {"glycinate": 0.75, "bisglycinate": 0.7, "citrate": 0.45, "oxide": 0.35},
}

INTENT_KEYWORDS = {
    "audience": ["senior", "elderly", "older", "over 50", "over 60", "women", "men"],
    "sleep": ["sleep", "night", "relaxation", "bed"],
    "digestion": ["constipation", "bowel", "stomach", "diarrhea", "regular"],
    "muscles": ["muscle", "cramp", "leg", "athlete", "workout"],
    "anxiety_stress": ["anxiety", "stress", "mood", "calm", "calming"],
    "budget": ["budget", "cheap", "under", "value", "price"],
    "form_factor": ["gummy", "gummies", "capsule", "liquid", "powder", "tablet"],
    "comparison": [" vs ", "compare", "difference"],
    "constraints": ["vegan", "non gmo", "gluten", "artificial", "third party"],
    "safety": ["safe", "kidney", "medication", "blood pressure", "too much", "doctor", "every day", "daily"],
}

MAGNESIUM_FORMS = ["glycinate", "bisglycinate", "citrate", "oxide", "malate", "taurate", "threonate", "complex"]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_product_catalog(products_path: Path = PRODUCTS_FILE, rufus_products_path: Path = RUFUS_PRODUCTS_FILE) -> list[dict[str, Any]]:
    products = load_json(products_path) if products_path.exists() else []
    rufus_products = load_json(rufus_products_path) if rufus_products_path.exists() else []
    merged: dict[str, dict[str, Any]] = {}
    asin_images = {
        product.get("asin"): {
            "image_url": product.get("image_url"),
            "url": product.get("url"),
        }
        for product in rufus_products + products
        if product.get("asin") and product.get("image_url")
    }

    for product in products + rufus_products:
        key = normalize(product.get("title", ""))
        if not key:
            continue
        existing = merged.get(key, {})
        merged[key] = {**existing, **product}

    catalog = list(merged.values())
    image_sources = [product for product in catalog if product.get("image_url")]
    for product in catalog:
        if product.get("image_url"):
            continue
        asin = product.get("asin")
        if asin in asin_images:
            product.update({k: v for k, v in asin_images[asin].items() if v})
            continue
        product_tokens = set(tokenize(product.get("title", "")))
        best_match = None
        best_overlap = 0.0
        for source in image_sources:
            source_tokens = set(tokenize(source.get("title", "")))
            if not product_tokens or not source_tokens:
                continue
            overlap = len(product_tokens & source_tokens) / len(product_tokens | source_tokens)
            if overlap > best_overlap:
                best_overlap = overlap
                best_match = source
        if best_match and best_overlap >= 0.45:
            product["image_url"] = best_match.get("image_url")
            product["url"] = product.get("url") or best_match.get("url")

    return catalog


def normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def tokenize(text: str) -> set[str]:
    stop = {"best", "for", "the", "and", "with", "supplement", "supplements", "magnesium"}
    return {token for token in normalize(text).split() if len(token) > 2 and token not in stop}


def detect_intent(query: str) -> str:
    lower = query.lower()
    if any(keyword in lower for keyword in INTENT_KEYWORDS["safety"]):
        return "safety"
    if any(keyword in lower for keyword in INTENT_KEYWORDS["comparison"]):
        return "comparison"
    scores = {
        intent: sum(1 for keyword in keywords if keyword in lower)
        for intent, keywords in INTENT_KEYWORDS.items()
    }
    best_intent, best_score = max(scores.items(), key=lambda item: item[1])
    return best_intent if best_score else "audience"


def detect_forms(text: str) -> list[str]:
    lower = text.lower()
    return [form for form in MAGNESIUM_FORMS if form in lower]


def brand_prior(title: str, analysis: dict[str, Any]) -> float:
    top_brands = analysis["summary"].get("top_brands", [])
    title_norm = normalize(title)
    if not top_brands:
        return 0.0
    max_count = max(count for _, count in top_brands)
    for brand, count in top_brands:
        if normalize(brand) in title_norm:
            return count / max_count
    return 0.0


def form_score(product: dict[str, Any], intent: str, query: str) -> float:
    forms = set(detect_forms(product.get("title", "")))
    query_forms = set(detect_forms(query))
    if query_forms:
        return 1.0 if forms & query_forms else 0.0
    priors = FORM_PRIORS.get(intent, FORM_PRIORS["audience"])
    return max((priors.get(form, 0.0) for form in forms), default=0.0)


def text_match_score(product: dict[str, Any], query: str) -> float:
    query_tokens = tokenize(query)
    if not query_tokens:
        return 0.0
    title_tokens = tokenize(product.get("title", ""))
    source_tokens = tokenize(product.get("source_query", ""))
    overlap = len(query_tokens & (title_tokens | source_tokens))
    return overlap / len(query_tokens)


def rating_score(product: dict[str, Any]) -> float:
    rating = product.get("rating")
    if not rating:
        return 0.0
    return max(0.0, min((float(rating) - 3.8) / 1.2, 1.0))


def review_score(product: dict[str, Any]) -> float:
    count = product.get("review_count") or 0
    return min(math.log1p(count) / math.log1p(10000), 1.0)


def bought_score(product: dict[str, Any]) -> float:
    count = product.get("bought_past_month") or 0
    return min(math.log1p(count) / math.log1p(10000), 1.0)


def price_score(product: dict[str, Any], all_prices: list[float]) -> float:
    price = product.get("price_amount")
    if not price or not all_prices:
        return 0.35
    low, high = min(all_prices), max(all_prices)
    if high == low:
        return 0.5
    return 1.0 - ((float(price) - low) / (high - low))


def rufus_observed_score(product: dict[str, Any], intent: str) -> float:
    if product.get("source") != "rufus":
        return 0.0
    frequency = min(math.log1p(product.get("rufus_mention_count") or 1) / math.log1p(15), 1.0)
    intent_match = 1.0 if intent in set(product.get("rufus_intents") or []) else 0.0
    return 0.65 * frequency + 0.35 * intent_match


def rank_products(query: str, products: list[dict[str, Any]], analysis: dict[str, Any]) -> list[dict[str, Any]]:
    intent = detect_intent(query)
    prices = [float(p["price_amount"]) for p in products if p.get("price_amount")]
    ranked = []

    for product in products:
        components = {
            "intent_form": form_score(product, intent, query),
            "text_match": text_match_score(product, query),
            "rating": rating_score(product),
            "review_count": review_score(product),
            "price_value": price_score(product, prices),
            "bought_past_month": bought_score(product),
            "rufus_observed": rufus_observed_score(product, intent),
            "rufus_brand_prior": brand_prior(product.get("title", ""), analysis),
        }
        score = (
            0.24 * components["intent_form"]
            + 0.18 * components["text_match"]
            + 0.15 * components["rating"]
            + 0.12 * components["review_count"]
            + 0.08 * components["price_value"]
            + 0.08 * components["bought_past_month"]
            + 0.10 * components["rufus_observed"]
            + 0.05 * components["rufus_brand_prior"]
        )
        ranked.append({**product, "score": round(score, 4), "score_components": components, "detected_intent": intent})

    ranked.sort(key=lambda item: item["score"], reverse=True)
    return ranked


def reason_for(product: dict[str, Any], intent: str) -> str:
    title = product.get("title", "")
    forms = detect_forms(title)
    form = forms[0] if forms else "magnesium"
    if intent in {"sleep", "anxiety_stress", "audience", "safety"} and form in {"glycinate", "bisglycinate"}:
        return "gentle, highly absorbable form that Rufus frequently favors for sleep, seniors, and tolerance"
    if intent == "digestion" and form == "citrate":
        return "citrate form is commonly used when the shopper intent is constipation or regularity"
    if intent == "budget":
        return "strong value signal from price plus marketplace popularity"
    if intent == "muscles":
        return "fits muscle recovery/cramp intent with relevant title claims and shopping signals"
    return "matches the query and has solid marketplace signals"


def format_price(product: dict[str, Any]) -> str:
    raw = product.get("raw_price")
    if raw:
        return raw.replace("\xa0", " ")
    amount = product.get("price_amount")
    currency = product.get("price_currency")
    if amount and currency:
        return f"{currency} {amount:g}"
    return "price not captured"


def answer(query: str, ranked: list[dict[str, Any]], limit: int) -> str:
    intent = ranked[0]["detected_intent"] if ranked else detect_intent(query)
    if intent == "safety":
        return safety_answer(query, ranked, limit)
    if intent == "comparison":
        return comparison_answer(query, ranked, limit)

    selected = ranked[:limit]
    intro_by_intent = {
        "audience": "Here are magnesium options that best fit this shopper profile, prioritizing absorption, tolerance, and broad health support.",
        "sleep": "For sleep and relaxation, Rufus-style ranking tends to favor glycinate or bisglycinate because they are positioned as gentle and highly absorbable.",
        "digestion": "For digestion-related questions, citrate usually ranks higher, while glycinate is better when the shopper asks for gentleness.",
        "muscles": "For cramps and muscle recovery, these options rank well based on form fit, title relevance, and marketplace signals.",
        "budget": "For value, these picks balance price, rating, review count, and Rufus-like brand priors.",
        "safety": "For safety-sensitive questions, prefer gentler forms and treat this as shopping guidance, not medical advice.",
    }
    lines = [intro_by_intent.get(intent, intro_by_intent["audience"]), ""]
    lines.append("Top matches")

    for idx, product in enumerate(selected, start=1):
        rating = product.get("rating")
        reviews = product.get("review_count")
        signals = []
        if rating:
            signals.append(f"{rating:.1f} stars")
        if reviews:
            signals.append(f"{reviews:,} reviews")
        bought = product.get("bought_past_month")
        if bought:
            bought_label = f"{bought // 1000}K+" if bought >= 1000 else f"{bought}+"
            signals.append(f"{bought_label} bought in past month")
        signals.append(format_price(product))
        lines.extend(
            [
                f"{idx}. {product['title']}",
                f"   Why: {reason_for(product, intent)}.",
                f"   Signals: {', '.join(signals)}.",
            ]
        )

    lines.extend(["", "Key considerations"])
    if intent in {"audience", "sleep", "anxiety_stress", "safety"}:
        lines.append("- Magnesium glycinate/bisglycinate is usually the safest default for absorption and stomach tolerance.")
    if intent == "digestion":
        lines.append("- Magnesium citrate may fit constipation intent, but it can be more laxative than glycinate.")
    if intent in {"audience", "safety"} or any(word in query.lower() for word in ["senior", "kidney", "medication", "blood pressure"]):
        lines.append("- Seniors or shoppers on medication should check with a healthcare professional before supplementing.")
    lines.append("- Compare serving size and elemental magnesium, not just front-label dosage.")

    lines.extend(["", "Follow-up questions", "- Best dosage for this use case?", "- Compare glycinate vs citrate?", "- Best time to take magnesium?"])
    return "\n".join(lines)


def safety_answer(query: str, ranked: list[dict[str, Any]], limit: int) -> str:
    lower = query.lower()
    lines = []

    if "kidney" in lower:
        lines.extend(
            [
                "I can't provide professional medical advice, so consult a nephrologist or healthcare provider before taking magnesium if you have kidney problems.",
                "",
                "Critical safety information",
                "- Avoid unsupervised high-dose magnesium because impaired kidneys may not clear excess magnesium properly.",
                "- Be cautious with magnesium oxide and sustained-release forms; oxide is poorly absorbed and can cause digestive effects.",
                "- If a clinician approves supplementation, lower-dose chelated forms such as magnesium glycinate may be easier to tolerate.",
                "- Watch for magnesium toxicity symptoms such as weakness, confusion, slow breathing, or irregular heartbeat.",
                "",
                "Potentially relevant product type",
            ]
        )
    elif any(word in lower for word in ["blood pressure", "medication", "medicine"]):
        lines.extend(
            [
                "Magnesium can interact with some medications, so check with a healthcare provider before adding a supplement.",
                "",
                "Medication considerations",
                "- Ask specifically about blood pressure medicines, antibiotics, diuretics, heart medications, and osteoporosis medicines.",
                "- Separate magnesium from medications if your clinician recommends timing changes.",
                "- Start with a conservative dose only after confirming it fits your medication list.",
                "",
                "Potentially relevant product type",
            ]
        )
    elif any(word in lower for word in ["too much", "dosage", "dose"]):
        lines.extend(
            [
                "Too much supplemental magnesium can cause side effects, so dosage matters more than front-label strength.",
                "",
                "Dosage considerations",
                "- Compare elemental magnesium per serving, not just the compound amount.",
                "- High doses can cause diarrhoea, cramping, low blood pressure, weakness, or more serious symptoms.",
                "- Ask a healthcare provider for a safe daily amount if you are older, pregnant, or taking medication.",
                "",
                "Potentially relevant product type",
            ]
        )
    else:
        lines.extend(
            [
                "Yes, asking a doctor before taking magnesium is a good idea, especially for seniors or anyone with health conditions or medications.",
                "",
                "When doctor consultation is important",
                "- Kidney disease, heart problems, digestive disorders, pregnancy, or nursing.",
                "- Blood pressure drugs, antibiotics, diuretics, heart medications, or osteoporosis medicines.",
                "- Seniors should confirm dose, form, and timing because needs and tolerance vary.",
                "",
                "Potentially relevant product type",
            ]
        )

    for idx, product in enumerate(ranked[: min(limit, 3)], start=1):
        lines.append(f"{idx}. {product['title']}")
        lines.append(f"   Signals: {product.get('rating', 'n/a')} stars, {product.get('review_count') or 'n/a'} reviews, {format_price(product)}.")

    lines.extend(
        [
            "",
            "Follow-up questions",
            "- What blood tests show magnesium levels?",
            "- What dose is safe for seniors?",
            "- Which magnesium form is gentlest?",
        ]
    )
    return "\n".join(lines)


def comparison_answer(query: str, ranked: list[dict[str, Any]], limit: int) -> str:
    lower = query.lower()
    forms = detect_forms(query)

    if "gumm" in lower and "capsule" in lower:
        lines = [
            "Magnesium gummies and capsules mainly differ in dosage flexibility, absorption, additives, and value.",
            "",
            "Gummies",
            "- Easier daily compliance because they taste better and do not require swallowing capsules.",
            "- Usually lower potency per serving and may include sweeteners or flavouring.",
            "- Useful when convenience matters more than maximum dose efficiency.",
            "",
            "Capsules",
            "- Better for higher-potency chelated forms such as magnesium glycinate or bisglycinate.",
            "- Usually better value per dose and cleaner for shoppers avoiding sugar or additives.",
            "- Better fit for sleep, muscle recovery, and sensitive-stomach use cases.",
        ]
    elif "oxide" in forms and "glycinate" in forms:
        lines = [
            "Magnesium oxide and glycinate are very different in absorption, digestive tolerance, and best use case.",
            "",
            "Magnesium Glycinate",
            "- Better fit for sleep, muscle relaxation, stress support, sensitive stomachs, and daily use.",
            "- Chelated form; Rufus-style answers usually treat it as the superior default for absorption and tolerance.",
            "- Usually costs more but gives better value per absorbed magnesium.",
            "",
            "Magnesium Oxide",
            "- Lower absorption and more likely to cause digestive discomfort.",
            "- Better suited for short-term constipation/laxative intent than sleep or senior daily use.",
            "- Usually cheaper, but less compelling if the shopper wants high absorption.",
        ]
    elif "glycinate" in forms and "citrate" in forms:
        lines = [
            "Magnesium glycinate and citrate fit different shopper needs.",
            "",
            "Magnesium Glycinate",
            "- Best default for sleep, relaxation, seniors, anxiety/stress, and sensitive stomachs.",
            "- Gentler and commonly positioned as highly absorbable.",
            "",
            "Magnesium Citrate",
            "- Better match for constipation or regularity questions.",
            "- Can have a laxative effect, so it may be less ideal for daily gentle use.",
        ]
    elif "doctor" in lower and "nature made" in lower:
        lines = [
            "Doctor's Best and Nature Made differ mainly on absorption, form, and value.",
            "",
            "Doctor's Best",
            "- Stronger fit when absorption and digestive comfort are priorities.",
            "- Rufus-style comparison favors its high-absorption chelated magnesium glycinate/lysinate positioning.",
            "- Usually more expensive, but better aligned with sleep, seniors, and sensitive stomachs.",
            "",
            "Nature Made",
            "- Reliable mainstream brand with budget-friendly oxide and citrate options.",
            "- Oxide is cheaper but lower absorption and more likely to cause digestive effects.",
            "- Better fit when price matters more than maximum absorption.",
        ]
    elif "nature made" in lower and "pure encapsulations" in lower:
        lines = [
            "Nature Made and Pure Encapsulations represent different approaches: budget mainstream options versus premium hypoallergenic formulations.",
            "",
            "Pure Encapsulations",
            "- Premium magnesium glycinate options with high absorption and clean-label positioning.",
            "- Better fit for shoppers prioritizing purity, sensitive stomachs, and fewer additives.",
            "- Usually much more expensive.",
            "",
            "Nature Made",
            "- More affordable and widely recognized.",
            "- Often uses oxide or citrate forms, which are less premium than glycinate for absorption and tolerance.",
            "- Better fit for budget shoppers who still want an established brand.",
        ]
    elif "qunol" in lower and "doctor" in lower:
        lines = [
            "Qunol magnesium is not strongly represented in the observed Amazon India Rufus answers, while Doctor's Best appears as a premium chelated option.",
            "",
            "Doctor's Best",
            "- High Absorption Magnesium, 100% Chelated, 240 Tablets.",
            "- Rufus positions it as a premium absorption option, but it is usually more expensive.",
            "",
            "Qunol",
            "- If available, compare form, elemental magnesium, rating, and price against Doctor's Best.",
            "- On Amazon India, Rufus tended to substitute similar high-absorption brands instead.",
        ]
    else:
        lines = [
            "Here is the practical comparison based on form, absorption, use case, and marketplace signals.",
        ]

    lines.extend(["", "Relevant products"])
    for idx, product in enumerate(ranked[:limit], start=1):
        lines.append(f"{idx}. {product['title']}")
        lines.append(f"   Signals: {product.get('rating', 'n/a')} stars, {product.get('review_count') or 'n/a'} reviews, {format_price(product)}.")

    lines.extend(["", "Follow-up questions", "- Which form is best for sleep?", "- Which form is easiest on the stomach?", "- Compare absorption rates?"])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("query")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--json", action="store_true", help="Print ranked products and answer as JSON.")
    args = parser.parse_args()

    products = load_product_catalog()
    analysis = load_json(ANALYSIS_FILE)
    ranked = rank_products(args.query, products, analysis)
    response = answer(args.query, ranked, args.limit)

    if args.json:
        print(json.dumps({"query": args.query, "answer": response, "ranked_products": ranked[: args.limit]}, indent=2, ensure_ascii=False))
    else:
        print(response)


if __name__ == "__main__":
    main()
