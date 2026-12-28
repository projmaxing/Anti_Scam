"""Text-level review deception scoring and linguistic signals."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np

ARTIFACT_DIR = Path(__file__).resolve().parent / "artifacts"
MODEL_PATH = ARTIFACT_DIR / "review_model.joblib"
META_PATH = ARTIFACT_DIR / "review_model_meta.json"

PROMOTIONAL_PHRASES = [
    "highly recommend",
    "best purchase",
    "best product",
    "best ever",
    "must buy",
    "must-have",
    "five stars",
    "5 stars",
    "10/10",
    "exceeded my expectations",
    "exceeded all my expectations",
    "worth every penny",
    "buy again",
    "amazing product",
    "amazing quality",
    "perfect product",
    "life changing",
    "changed my life",
    "couldn't be happier",
    "cannot recommend",
]
POSITIVE_WORDS = {
    "amazing", "awesome", "beautiful", "best", "bright", "comfortable", "excellent", "fantastic",
    "flawless", "good", "gorgeous", "great", "happy", "love", "loved", "perfect", "pleased",
    "quality", "recommend", "reliable", "satisfied", "solid", "spacious", "superb", "wonderful",
    "works", "worth", "easy", "fast", "favorite", "favourite", "impressed", "sturdy", "durable",
}
NEGATIVE_WORDS = {
    "bad", "broken", "cheap", "damaged", "defective", "disappointed", "disappointing", "fake",
    "faulty", "flimsy", "late", "leak", "leaked", "missing", "poor", "refund", "return", "returned",
    "scratch", "scratched", "slow", "terrible", "thin", "uncomfortable", "unhappy", "unusable",
    "waste", "weak", "worse", "worst", "wrong", "useless",
}
NEGATIVE_PHRASES = [
    "not good", "not worth", "not recommend", "do not buy", "don't buy", "never again",
    "waste of money", "would not recommend", "stopped working", "fell apart", "poor quality",
    "not as described", "arrived damaged", "very disappointed",
]

_WORD_RE = re.compile(r"[a-z0-9']+")


@lru_cache
def _load_artifacts():
    if not MODEL_PATH.exists() or not META_PATH.exists():
        raise FileNotFoundError("Review model artifacts are missing. Run: python -m app.ml.train_review_model")
    pipeline = joblib.load(MODEL_PATH)
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    return pipeline, meta


class ReviewDetector:
    def __init__(self) -> None:
        self.pipeline, self.meta = _load_artifacts()
        self.threshold: float = float(self.meta["threshold"])
        features = self.pipeline.named_steps["features"]
        self.word_tfidf = features.named_transformers["word"]
        self.classifier = self.pipeline.named_steps["classifier"]
        self.word_vocabulary: dict[str, int] = self.word_tfidf.vocabulary_
        self.word_feature_names: np.ndarray = self.word_tfidf.get_feature_names_out()
        self.coefs: np.ndarray = self.classifier.coef_[0]
        self.n_word_features = len(self.word_vocabulary)

    def predict(self, text: str) -> dict[str, Any]:
        clean = (text or "").strip()
        if not clean:
            return {"probability": 0.0, "top_tokens": [], "word_count": 0}
        probability = float(self.pipeline.predict_proba([clean])[0][1])
        contributions = self._word_contributions(clean)
        top_tokens = [
            {"token": token, "weight": round(weight, 4)}
            for token, weight in contributions
            if weight > 0.04
        ][:6]
        return {"probability": round(probability, 4), "top_tokens": top_tokens, "word_count": len(_WORD_RE.findall(clean.lower()))}

    def _word_contributions(self, text: str) -> list[tuple[str, float]]:
        vector = self.word_tfidf.transform([text]).tocoo()
        scored: list[tuple[str, float]] = []
        for column, value in zip(vector.col, vector.data):
            weight = float(value) * float(self.coefs[int(column)])
            if weight > 0:
                scored.append((str(self.word_feature_names[int(column)]), weight))
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored

    @staticmethod
    def linguistic_signals(text: str, rating: int) -> dict[str, Any]:
        clean = (text or "").strip()
        lowered = clean.lower()
        words = _WORD_RE.findall(lowered)
        word_count = len(words)
        promo_hits = [phrase for phrase in PROMOTIONAL_PHRASES if phrase in lowered]
        exclamations = clean.count("!")
        letters = [c for c in clean if c.isalpha()]
        caps_ratio = (sum(1 for c in letters if c.isupper()) / len(letters)) if letters else 0.0
        long_caps_words = [w for w in re.findall(r"\b[A-Z]{3,}\b", clean)]

        positive_hits = sum(1 for w in words if w in POSITIVE_WORDS)
        negative_hits = sum(1 for w in words if w in NEGATIVE_WORDS)
        negative_hits += sum(2 for phrase in NEGATIVE_PHRASES if phrase in lowered)
        polarity = (positive_hits - negative_hits) / (positive_hits + negative_hits + 1.0)

        positive_rating = rating >= 4
        negative_rating = rating in (1, 2)
        star_sentiment_mismatch = (
            (positive_rating and positive_hits == 0 and negative_hits >= 2)
            or (negative_rating and positive_hits >= 2 and negative_hits == 0)
            or (rating == 5 and polarity < 0.05 and negative_hits >= 2)
        )
        rating_deviation = abs(rating - 3) / 2.0 if rating else 0.0
        caps_style = caps_ratio > 0.28 and len(letters) >= 12

        return {
            "promotional_phrases": promo_hits,
            "promotional_count": len(promo_hits),
            "exclamation_count": exclamations,
            "caps_ratio": round(caps_ratio, 3),
            "all_caps_words": len(long_caps_words),
            "word_count": word_count,
            "positive_terms": positive_hits,
            "negative_terms": negative_hits,
            "polarity": round(float(polarity), 3),
            "star_sentiment_mismatch": bool(star_sentiment_mismatch),
            "rating_extremity": round(rating_deviation, 2),
            "all_caps_style": bool(caps_style),
            "very_short": word_count < 6,
        }


_detector: ReviewDetector | None = None


def get_review_detector() -> ReviewDetector:
    global _detector
    if _detector is None:
        _detector = ReviewDetector()
    return _detector
