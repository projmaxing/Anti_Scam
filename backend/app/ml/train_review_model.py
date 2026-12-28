"""Train and evaluate TrustLens' review deception classifier.

Dataset: DIFrauD product_reviews (MIT), a balanced corpus of 20,971 Amazon
product reviews labelled deceptive (1) or truthful (0).
https://huggingface.co/datasets/difraud/difraud

Run from the backend folder:
    .venv/Scripts/python.exe -m app.ml.train_review_model
"""
from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.pipeline import FeatureUnion, Pipeline

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
ARTIFACT_DIR = ROOT / "artifacts"
BASE_URL = "https://huggingface.co/datasets/difraud/difraud/resolve/main/product_reviews"
SPLITS = ("train", "validation", "test")
SEED = 42


def _ensure_data() -> dict[str, Path]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for split in SPLITS:
        path = DATA_DIR / f"product_reviews_{split}.jsonl"
        if not path.exists():
            print(f"Downloading {split} split ...")
            urllib.request.urlretrieve(f"{BASE_URL}/{split}.jsonl", path)
        paths[split] = path
    return paths


def _load(path: Path) -> tuple[list[str], np.ndarray]:
    texts: list[str] = []
    labels: list[int] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            texts.append(str(row["text"]))
            labels.append(int(row["label"]))
    return texts, np.asarray(labels, dtype=int)


def build_pipeline() -> Pipeline:
    features = FeatureUnion(
        [
            (
                "word",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    min_df=3,
                    max_features=45_000,
                    sublinear_tf=True,
                    strip_accents="unicode",
                    lowercase=True,
                ),
            ),
            (
                "char",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    min_df=3,
                    max_features=45_000,
                    sublinear_tf=True,
                    lowercase=True,
                ),
            ),
        ]
    )
    classifier = LogisticRegression(
        C=0.5,
        max_iter=2_000,
        solver="liblinear",
        class_weight="balanced",
        random_state=SEED,
    )
    return Pipeline([("features", features), ("classifier", classifier)])


def expected_calibration_error(y_true: np.ndarray, probs: np.ndarray, bins: int = 10) -> float:
    edges = np.linspace(0.0, 1.0, bins + 1)
    total = len(y_true)
    error = 0.0
    for low, high in zip(edges[:-1], edges[1:]):
        mask = (probs >= low) & (probs < high if high < 1.0 else probs <= high)
        if not mask.any():
            continue
        error += mask.sum() / total * abs(float(y_true[mask].mean()) - float(probs[mask].mean()))
    return float(error)


def tune_threshold(y_true: np.ndarray, probs: np.ndarray) -> tuple[float, float]:
    """Pick the F1-optimal threshold on validation with precision >= 0.65.

    The precision floor limits alert fatigue for moderation teams; if no
    threshold meets it, the highest-F1 threshold is used instead.
    """
    best_threshold, best_f1 = 0.5, -1.0
    fallback_threshold, fallback_f1 = 0.5, -1.0
    for threshold in np.round(np.arange(0.30, 0.801, 0.01), 2):
        preds = (probs >= threshold).astype(int)
        score = f1_score(y_true, preds)
        precision = precision_score(y_true, preds, zero_division=0)
        if score > fallback_f1:
            fallback_threshold, fallback_f1 = float(threshold), float(score)
        if precision >= 0.65 and score > best_f1:
            best_threshold, best_f1 = float(threshold), float(score)
    if best_f1 < 0:
        return fallback_threshold, float(fallback_f1)
    return best_threshold, float(best_f1)


def evaluate(y_true: np.ndarray, probs: np.ndarray, threshold: float) -> dict:
    preds = (probs >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, preds, labels=[0, 1]).ravel()
    return {
        "accuracy": round(float(accuracy_score(y_true, preds)), 4),
        "precision": round(float(precision_score(y_true, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, preds, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, preds, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, probs)), 4),
        "pr_auc": round(float(average_precision_score(y_true, probs)), 4),
        "threshold": round(float(threshold), 2),
        "confusion_matrix": {
            "true_negative": int(tn),
            "false_positive": int(fp),
            "false_negative": int(fn),
            "true_positive": int(tp),
        },
        "calibration_error": round(expected_calibration_error(y_true, probs), 4),
        "samples": int(len(y_true)),
    }


def main() -> None:
    paths = _ensure_data()
    x_train, y_train = _load(paths["train"])
    x_val, y_val = _load(paths["validation"])
    x_test, y_test = _load(paths["test"])
    print(f"train={len(x_train)} validation={len(x_val)} test={len(x_test)}")

    pipeline = build_pipeline()
    pipeline.fit(x_train, y_train)

    val_probs = pipeline.predict_proba(x_val)[:, 1]
    threshold, val_f1 = tune_threshold(y_val, val_probs)
    val_metrics = evaluate(y_val, val_probs, threshold)
    print(f"validation threshold={threshold:.2f} f1={val_f1:.4f}")

    test_probs = pipeline.predict_proba(x_test)[:, 1]
    test_metrics = evaluate(y_test, test_probs, threshold)
    print("test metrics:", json.dumps({k: v for k, v in test_metrics.items() if k != "confusion_matrix"}))

    features = pipeline.named_steps["features"]
    word_vectorizer: TfidfVectorizer = features.named_transformers["word"]
    char_vectorizer: TfidfVectorizer = features.named_transformers["char"]
    classifier: LogisticRegression = pipeline.named_steps["classifier"]
    vocab = word_vectorizer.vocabulary_
    coefs = classifier.coef_[0]
    # Word features come first in the FeatureUnion, so their coefficients align by index.
    pairs = [(token, float(coefs[idx])) for token, idx in vocab.items() if len(token) > 2]
    top_deceptive = sorted(pairs, key=lambda item: item[1], reverse=True)[:18]
    top_truthful = sorted(pairs, key=lambda item: item[1])[:18]

    neg_probs = test_probs[y_test == 0]
    pos_probs = test_probs[y_test == 1]
    artifact_dir = ARTIFACT_DIR
    artifact_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, artifact_dir / "review_model.joblib", compress=3)

    metadata = {
        "model_name": "TF-IDF + Logistic Regression review deception classifier",
        "version": "1.0.0",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "name": "DIFrauD product_reviews (Amazon product reviews)",
            "license": "MIT",
            "source": "https://huggingface.co/datasets/difraud/difraud",
            "train_samples": int(len(x_train)),
            "validation_samples": int(len(x_val)),
            "test_samples": int(len(x_test)),
            "label_map": {"0": "truthful", "1": "deceptive"},
        },
        "features": {
            "word_tfidf": "TF-IDF, 1-2 word grams, sublinear TF, 45k max features",
            "char_tfidf": "TF-IDF, 3-5 character grams inside word boundaries, 45k max features",
            "word_vocabulary": int(len(vocab)),
            "char_vocabulary": int(len(char_vectorizer.vocabulary_)),
        },
        "hyperparameters": {
            "C": 0.5,
            "class_weight": "balanced",
            "solver": "liblinear",
            "max_iter": 2000,
            "seed": SEED,
        },
        "threshold": threshold,
        "threshold_rule": "F1-optimal threshold on validation with precision >= 0.65 (fallback: highest F1)",
        "validation": val_metrics,
        "test": test_metrics,
        "score_distribution_test": {
            "truthful_mean": round(float(neg_probs.mean()), 4),
            "truthful_std": round(float(neg_probs.std()), 4),
            "deceptive_mean": round(float(pos_probs.mean()), 4),
            "deceptive_std": round(float(pos_probs.std()), 4),
        },
        "top_deceptive_tokens": [{"token": t, "weight": round(w, 3)} for t, w in top_deceptive],
        "top_truthful_tokens": [{"token": t, "weight": round(w, 3)} for t, w in top_truthful],
        "limitations": [
            "Trained on Amazon product reviews; other languages and domains can score differently.",
            "A high score means the text resembles labelled deceptive reviews. It is not proof of intent.",
            "Some DIFrauD labels were produced by relabelling an earlier public corpus and may contain noise.",
        ],
    }
    (artifact_dir / "review_model_meta.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print("Saved artifacts to", artifact_dir)


if __name__ == "__main__":
    main()
