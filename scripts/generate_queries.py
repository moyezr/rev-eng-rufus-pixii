#!/usr/bin/env python3
"""Generate benchmark shopper queries for magnesium supplements."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "queries.json"


QUERY_GROUPS = {
    "audience": [
        "best magnesium for seniors",
        "best magnesium supplement for women over 50",
        "best magnesium for men over 60",
        "is magnesium safe for elderly people",
        "which magnesium is best for older adults with sensitive stomach",
    ],
    "sleep": [
        "best magnesium for sleep",
        "magnesium glycinate for sleep",
        "best magnesium supplement to take at night",
        "magnesium glycinate vs magnesium threonate for sleep",
        "which magnesium helps with relaxation before bed",
    ],
    "digestion": [
        "best magnesium for constipation",
        "magnesium citrate vs glycinate for constipation",
        "which magnesium is gentle on the stomach",
        "magnesium supplement that does not cause diarrhea",
        "best magnesium for regular bowel movements",
    ],
    "muscles": [
        "best magnesium for muscle cramps",
        "magnesium for leg cramps at night",
        "best magnesium for athletes",
        "magnesium glycinate vs malate for muscle cramps",
        "which magnesium is best after workouts",
    ],
    "anxiety_stress": [
        "best magnesium for anxiety",
        "magnesium glycinate for stress",
        "magnesium threonate vs glycinate for anxiety",
        "which magnesium is calming without making me sleepy",
        "best magnesium supplement for mood support",
    ],
    "budget": [
        "best budget magnesium supplement",
        "best magnesium under 20 dollars",
        "best value magnesium glycinate",
        "cheap magnesium supplement with good reviews",
        "best high absorption magnesium for the price",
    ],
    "form_factor": [
        "best magnesium gummies",
        "best magnesium capsules",
        "best liquid magnesium supplement",
        "best powder magnesium supplement",
        "magnesium gummies vs capsules",
    ],
    "comparison": [
        "Doctor's Best magnesium vs Nature Made magnesium",
        "Nature Made magnesium vs Pure Encapsulations magnesium",
        "Qunol magnesium vs Doctor's Best magnesium",
        "magnesium glycinate vs citrate",
        "magnesium oxide vs glycinate",
    ],
    "constraints": [
        "best vegan magnesium supplement",
        "best non GMO magnesium supplement",
        "best gluten free magnesium supplement",
        "best magnesium without artificial sweeteners",
        "best magnesium supplement with third party testing",
    ],
    "safety": [
        "can seniors take magnesium every day",
        "which magnesium should I avoid with kidney problems",
        "can magnesium interact with blood pressure medicine",
        "how much magnesium is too much from supplements",
        "should I ask a doctor before taking magnesium",
    ],
}


def build_queries() -> list[dict[str, object]]:
    created_at = datetime.now(timezone.utc).isoformat()
    queries: list[dict[str, object]] = []

    for group, questions in QUERY_GROUPS.items():
        for index, question in enumerate(questions, start=1):
            queries.append(
                {
                    "id": f"{group}_{index:02d}",
                    "category": "magnesium_supplements",
                    "intent": group,
                    "question": question,
                    "created_at": created_at,
                }
            )

    return queries


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    queries = build_queries()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(queries, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(queries)} queries to {args.output}")


if __name__ == "__main__":
    main()
