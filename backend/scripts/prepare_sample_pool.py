"""Prepare a pool of genuine held-out reviews for the synthetic demo dataset.

Source: DIFrauD product_reviews test split (label 0 = truthful). Only reviews
that the trained classifier places clearly below its flag threshold are kept,
so the demo "clean" listings are not distorted by known classifier errors on
the test split. Run from the backend folder:
    .venv/Scripts/python.exe scripts/prepare_sample_pool.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.ml.review_detector import get_review_detector  # noqa: E402

TEST_PATH = BACKEND_DIR / "app" / "ml" / "data" / "product_reviews_test.jsonl"
OUTPUT = BACKEND_DIR.parent / "sample_data" / "genuine_review_pool.json"
MAX_PROBABILITY = 0.42
TARGET = 260
UNRELATED_TERMS = (
    "goldfish", " fish ", "dog ", "puppy", "kitten", "hamster", "bird ", "diaper", "bra ", "underwear",
    "gun ", "knife", "pill", "supplement", "vitamin", "diet", "recipe", "cookbook", "coffee", " tea ",
    "shampoo", "sunscreen", "nail polish", "hair ", "garden", "lawn", "seedling", "doll", "dvd", " blu-ray",
    "movie", "bible", "weed", "cigar", "wine ", "beer ", "protein", "cat litter", "cat food", "dog food",
)


def is_usable(text: str) -> bool:
    if not text or not text[0].isalnum() or not text[0].isupper():
        return False
    lowered = f" {text.lower()} "
    if lowered.lstrip().startswith(("update", "edit", "update:")):
        return False
    if "..." in text or ". ." in text:
        return False
    return not any(term in lowered for term in UNRELATED_TERMS)


def main() -> None:
    detector = get_review_detector()
    candidates: list[tuple[float, str]] = []
    seen: set[str] = set()
    with TEST_PATH.open("r", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if int(row["label"]) != 0:
                continue
            text = re.sub(r"\s+", " ", str(row["text"])).strip()
            if not (90 <= len(text) <= 1100):
                continue
            key = text.lower()
            if key in seen:
                continue
            seen.add(key)
            if not is_usable(text):
                continue
            probability = detector.predict(text)["probability"]
            if probability < MAX_PROBABILITY:
                candidates.append((probability, text))
    # Prefer medium-length, specific reviews over very long and very short ones.
    candidates.sort(key=lambda item: (abs(len(item[1]) - 380), item[1]))
    chosen = [text for _, text in candidates[:TARGET]]
    chosen.sort()
    OUTPUT.write_text(json.dumps(chosen, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(chosen)} genuine reviews (max probability {MAX_PROBABILITY}) to {OUTPUT}")


if __name__ == "__main__":
    main()
