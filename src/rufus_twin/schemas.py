"""Shared data schemas for the Rufus twin pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ShopperQuery:
    id: str
    category: str
    intent: str
    question: str
    created_at: str


@dataclass(frozen=True)
class Product:
    asin: str
    title: str
    url: str
    brand: str | None = None
    raw_price: str | None = None
    price_amount: float | None = None
    price_currency: str | None = None
    rating: float | None = None
    review_count: int | None = None
    form: str | None = None
    dosage: str | None = None
    bullets: list[str] = field(default_factory=list)
    badges: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class RufusAnswer:
    query_id: str
    question: str
    answer: str
    product_asins: list[str] = field(default_factory=list)
    captured_at: str | None = None


@dataclass(frozen=True)
class EvalResult:
    query_id: str
    product_overlap: float
    tone_similarity: float
    groundedness: float
    notes: str = ""
