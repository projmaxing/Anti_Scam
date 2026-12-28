"""Behavioural anomaly detection and coordination-graph analysis.

Two different questions are answered here:
1. Does an account behave unlike the rest of the market? (Isolation Forest)
2. Do groups of accounts act together? (near-duplicate text + co-review bursts)

Neither score uses the text deception model. Behaviour and content are kept
separate so that one cannot hide or inflate the other.
"""
from __future__ import annotations

import hashlib
import math
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

SEED = 42
TEXT_SIMILARITY_THRESHOLD = 0.62
CO_REVIEW_WINDOW_MINUTES = 30.0
BURST_GAP_MINUTES = 10.0
MIN_RING_ACCOUNTS = 3
FLAG_SCORE = 60.0
NEAR_DUPLICATE_FLOOR = 0.55

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "but", "by", "for", "from", "had", "has",
    "have", "he", "her", "his", "i", "if", "in", "into", "is", "it", "its", "me", "my", "no", "not",
    "of", "on", "or", "our", "out", "she", "so", "that", "the", "their", "them", "then", "there",
    "these", "they", "this", "to", "too", "up", "us", "was", "we", "were", "what", "when", "which",
    "who", "will", "with", "you", "your", "very", "just", "also", "all", "can", "would", "could",
    "about", "after", "again", "am", "any", "because", "before", "did", "do", "does", "doing",
    "each", "few", "more", "most", "other", "some", "such", "than", "through", "under", "until",
}

FEATURE_INFO = [
    ("review_count", "High review volume", "reviews in this dataset"),
    ("reviews_per_active_day", "High posting frequency", "reviews per active day"),
    ("max_reviews_per_hour", "Posting bursts", "reviews within one hour"),
    ("burst_review_share", "Burst posting", "of reviews are within 10 minutes of another review by this account"),
    ("near_duplicate_share", "Repeated text", "of reviews are near-duplicates of other reviews"),
    ("mean_max_text_similarity", "Similar wording", "average similarity to the closest other review"),
    ("rating_entropy", "One-sided ratings", "rating diversity (low means almost all reviews have the same star rating)"),
    ("five_star_share", "Five-star concentration", "of reviews are five-star"),
    ("unverified_share", "Unverified purchases", "of reviews are marked as unverified purchases"),
]
FEATURE_LABELS = {name: label for name, label, _ in FEATURE_INFO}
FEATURE_DESCRIPTIONS = {name: description for name, _, description in FEATURE_INFO}
SUSPICIOUS_DIRECTION = {"rating_entropy": -1.0}

_WORD_RE = re.compile(r"[a-z0-9']+")


def _tokens(text: str) -> list[str]:
    words = [w for w in _WORD_RE.findall((text or "").lower()) if w not in STOPWORDS and len(w) > 1]
    return words or _WORD_RE.findall((text or "").lower())


def normalize_text(text: str) -> str:
    return " ".join(_tokens(text))


def jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _shingles(tokens: list[str]) -> set[str]:
    if len(tokens) >= 3:
        return {" ".join(tokens[i : i + 3]) for i in range(len(tokens) - 2)}
    return set(tokens)


class _UnionFind:
    def __init__(self, size: int) -> None:
        self.parent = list(range(size))
        self.rank = [0] * size

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1


def _minhash_lsh_candidates(signatures: list[list[int]], bands: int = 16, rows: int = 4) -> set[tuple[int, int]]:
    buckets: dict[tuple[int, tuple[int, ...]], list[int]] = defaultdict(list)
    candidates: set[tuple[int, int]] = set()
    for idx, signature in enumerate(signatures):
        if not signature:
            continue
        for band in range(bands):
            start = band * rows
            key = (band, tuple(signature[start : start + rows]))
            bucket = buckets[key]
            if len(bucket) <= 160:
                for other in bucket:
                    if other != idx:
                        candidates.add((other, idx) if other < idx else (idx, other))
                bucket.append(idx)
    return candidates


def _text_similarity_pairs(token_sets: list[set[str]]) -> list[tuple[int, int, float]]:
    """Find near-duplicate review pairs with exact Jaccard on LSH candidates."""
    count = len(token_sets)
    pairs: list[tuple[int, int, float]] = []
    if count < 2:
        return pairs
    if count <= 900:
        candidate_pairs = ((i, j) for i in range(count) for j in range(i + 1, count))
    else:
        # 64 independent MinHash permutations, 16 bands of 4 rows.
        rng = random.Random(SEED)
        prime = (1 << 61) - 1
        a = np.asarray([rng.randrange(1, prime) for _ in range(64)], dtype=np.uint64)
        b = np.asarray([rng.randrange(0, prime) for _ in range(64)], dtype=np.uint64)
        signatures: list[list[int]] = []
        for token_set in token_sets:
            if not token_set:
                signatures.append([])
                continue
            hashed = np.asarray(
                [int.from_bytes(hashlib.blake2b(s.encode("utf-8"), digest_size=8).digest(), "big") for s in token_set],
                dtype=np.uint64,
            )
            with np.errstate(over="ignore"):
                values = (hashed[:, None] * a[None, :] + b[None, :]) % np.uint64(prime)
            signatures.append([int(v) for v in values.min(axis=0)])
        candidate_pairs = _minhash_lsh_candidates(signatures)
    for i, j in candidate_pairs:
        similarity = jaccard(token_sets[i], token_sets[j])
        if similarity >= TEXT_SIMILARITY_THRESHOLD:
            pairs.append((i, j, similarity))
    return pairs


def _entropy(values: list[int]) -> float:
    if not values:
        return 0.0
    counts = Counter(values)
    total = len(values)
    entropy = -sum((count / total) * math.log(count / total) for count in counts.values())
    return float(entropy / math.log(5))


def _sigmoid(value: float) -> float:
    if value >= 0:
        z = math.exp(-value)
        return 1.0 / (1.0 + z)
    z = math.exp(value)
    return z / (1.0 + z)


@dataclass
class _AccountAgg:
    reviews: list[dict[str, Any]] = field(default_factory=list)


def analyze_behaviour(reviews: list[dict[str, Any]], listing_keys: list[str] | None = None) -> dict[str, Any]:
    """Analyse accounts and coordination from a list of review dictionaries.

    Each review needs: key, listing_key, reviewer_id, display_name, rating,
    text, timestamp (datetime), verified_purchase.
    """
    if not reviews:
        return {"accounts": {}, "campaigns": [], "review_signals": {}, "config": _config()}

    token_lists = [_tokens(r["text"]) for r in reviews]
    token_sets = [_shingles(tokens) for tokens in token_lists]
    review_by_author: dict[str, list[int]] = defaultdict(list)
    for idx, review in enumerate(reviews):
        review_by_author[review["reviewer_id"]].append(idx)

    # ---- 1. Near-duplicate text pairs -------------------------------------
    sim_pairs = _text_similarity_pairs(token_sets)
    same_author_pairs: list[tuple[int, int, float]] = []
    for indices in review_by_author.values():
        for pos, i in enumerate(indices):
            for j in indices[pos + 1 :]:
                if reviews[i].get("text", "").strip() and normalized_equal(reviews[i]["text"], reviews[j]["text"]):
                    same_author_pairs.append((i, j, 1.0))
    all_text_pairs = sim_pairs + [p for p in same_author_pairs if p not in sim_pairs]

    review_signals: dict[str, dict[str, Any]] = {
        r["key"]: {
            "duplicate_group": None,
            "near_duplicate_matches": 0,
            "max_similarity": 0.0,
            "co_review_accounts": [],
        }
        for r in reviews
    }
    for i, j, sim in sim_pairs:
        if reviews[i]["reviewer_id"] != reviews[j]["reviewer_id"]:
            for a, b in ((i, j), (j, i)):
                info = review_signals[reviews[a]["key"]]
                info["near_duplicate_matches"] += 1
                info["max_similarity"] = max(info["max_similarity"], round(sim, 4))

    dup_uf = _UnionFind(len(reviews))
    for i, j, _ in all_text_pairs:
        dup_uf.union(i, j)
    dup_components: dict[int, list[int]] = defaultdict(list)
    for idx in range(len(reviews)):
        dup_components[dup_uf.find(idx)].append(idx)
    group_no = 0
    for members in sorted(dup_components.values(), key=lambda m: (-len(m), m[0])):
        if len(members) < 2:
            continue
        group_no += 1
        label = f"DUP-{group_no:02d}"
        for idx in members:
            review_signals[reviews[idx]["key"]]["duplicate_group"] = label

    # ---- 2. Coordination graph --------------------------------------------
    authors = sorted({r["reviewer_id"] for r in reviews})
    author_idx = {author: idx for idx, author in enumerate(authors)}
    co_uf = _UnionFind(len(authors))
    text_edges: set[tuple[str, str]] = set()
    burst_edges: set[tuple[str, str]] = set()

    def edge_key(a: str, b: str) -> tuple[str, str]:
        return (a, b) if a <= b else (b, a)

    for i, j, _ in sim_pairs:
        a, b = reviews[i]["reviewer_id"], reviews[j]["reviewer_id"]
        if a == b:
            continue
        co_uf.union(author_idx[a], author_idx[b])
        text_edges.add(edge_key(a, b))

    by_listing: dict[str, list[int]] = defaultdict(list)
    for idx, review in enumerate(reviews):
        by_listing[review["listing_key"]].append(idx)

    burst_listing_pairs: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for listing_key, indices in by_listing.items():
        ordered = sorted(indices, key=lambda i: reviews[i]["timestamp"])
        for pos, i in enumerate(ordered):
            for j in ordered[pos + 1 :]:
                gap = abs((reviews[j]["timestamp"] - reviews[i]["timestamp"]).total_seconds()) / 60.0
                if gap > CO_REVIEW_WINDOW_MINUTES:
                    break
                a, b = reviews[i]["reviewer_id"], reviews[j]["reviewer_id"]
                if a == b:
                    continue
                co_uf.union(author_idx[a], author_idx[b])
                pair = edge_key(a, b)
                burst_edges.add(pair)
                burst_listing_pairs[listing_key].add(pair)
                for this_idx, other_idx in ((i, j), (j, i)):
                    peers = review_signals[reviews[this_idx]["key"]]["co_review_accounts"]
                    if reviews[other_idx]["reviewer_id"] not in peers:
                        peers.append(reviews[other_idx]["reviewer_id"])

    components: dict[int, list[str]] = defaultdict(list)
    for author in authors:
        components[co_uf.find(author_idx[author])].append(author)

    raw_campaigns: list[dict[str, Any]] = []
    for members in components.values():
        if len(members) < MIN_RING_ACCOUNTS:
            continue
        member_set = set(members)
        member_reviews = [reviews[i] for author in members for i in review_by_author[author]]
        member_keys = {r["key"] for r in member_reviews}
        member_listings = sorted({r["listing_key"] for r in member_reviews}, key=lambda k: (listing_keys or []).index(k) if listing_keys and k in listing_keys else 0)
        member_text_edges = [e for e in text_edges if e[0] in member_set and e[1] in member_set]
        member_burst_edges = [e for e in burst_edges if e[0] in member_set and e[1] in member_set]
        internal_edges = len(set(member_text_edges) | set(member_burst_edges))
        possible_pairs = len(members) * (len(members) - 1) / 2
        if possible_pairs == 0 or internal_edges < 2:
            continue
        text_pair_share = len(member_text_edges) / possible_pairs
        burst_pair_share = len(member_burst_edges) / possible_pairs
        density = internal_edges / possible_pairs
        burst_listings = [
            key for key, pairs in burst_listing_pairs.items()
            if any(pair in pairs for pair in member_burst_edges)
        ]
        shared_listings = [
            key for key in member_listings
            if len({r["reviewer_id"] for r in member_reviews if r["listing_key"] == key}) >= 3
        ]
        timestamps = sorted(r["timestamp"] for r in member_reviews)
        time_span = (timestamps[-1] - timestamps[0]).total_seconds() / 60.0 if timestamps else 0.0
        size_factor = min(1.0, (len(members) - 2) / 4.0)
        confidence = (
            0.35 * min(1.0, text_pair_share * 2.5)
            + 0.35 * min(1.0, burst_pair_share * 2.5)
            + 0.20 * size_factor
            + 0.10 * density
        )
        # Similar wording alone is common (templates, short praise). A campaign
        # needs repeated text plus burst co-review on at least two listings.
        if confidence < 0.55 or len(shared_listings) < 2 or len(burst_listings) < 2:
            continue
        # Pick the first review that has near-duplicate matches as an evidence example.
        example = max(member_reviews, key=lambda r: review_signals[r["key"]]["near_duplicate_matches"])
        raw_campaigns.append(
            {
                "account_ids": members,
                "review_keys": sorted(member_keys),
                "listing_ids": member_listings,
                "shared_listings": shared_listings,
                "burst_listings": burst_listings,
                "confidence": round(float(min(confidence, 0.99)), 3),
                "review_count": len(member_reviews),
                "duplicate_account_pairs": len(member_text_edges),
                "burst_account_pairs": len(member_burst_edges),
                "possible_pairs": int(possible_pairs),
                "time_span_minutes": round(float(time_span), 1),
                "example_text": example["text"][:220],
                "evidence": {
                    "duplicate_account_pairs": len(member_text_edges),
                    "burst_account_pairs": len(member_burst_edges),
                    "possible_account_pairs": int(possible_pairs),
                    "shared_listings": shared_listings,
                    "burst_listings": burst_listings,
                    "time_span_minutes": round(float(time_span), 1),
                    "example_text": example["text"][:220],
                },
            }
        )

    raw_campaigns.sort(key=lambda c: (-c["confidence"], -c["account_count"] if "account_count" in c else 0, -len(c["account_ids"])))
    campaigns: list[dict[str, Any]] = []
    for idx, campaign in enumerate(raw_campaigns, start=1):
        campaign["label"] = f"RING-{idx:02d}"
        campaign["account_count"] = len(campaign["account_ids"])
        campaign["listing_count"] = len(campaign["listing_ids"])
        campaigns.append(campaign)

    campaign_for_account = {
        account: campaign for campaign in campaigns for account in campaign["account_ids"]
    }

    # ---- 3. Account features + Isolation Forest ---------------------------
    accounts: dict[str, dict[str, Any]] = {}
    feature_names = [name for name, _, _ in FEATURE_INFO]
    feature_rows: list[list[float]] = []

    for author in authors:
        indices = review_by_author[author]
        author_reviews = [reviews[i] for i in indices]
        timestamps = sorted(r["timestamp"] for r in author_reviews)
        n = len(author_reviews)
        span_days = (timestamps[-1] - timestamps[0]).total_seconds() / 86400.0 if n > 1 else 0.0
        reviews_per_active_day = n / max(span_days, 0.25)

        # Sliding window for the busiest hour.
        max_per_hour = 0
        left = 0
        for right in range(n):
            while (timestamps[right] - timestamps[left]).total_seconds() > 3600:
                left += 1
            max_per_hour = max(max_per_hour, right - left + 1)

        burst_flags = [False] * n
        for a in range(n - 1):
            if (timestamps[a + 1] - timestamps[a]).total_seconds() / 60.0 <= BURST_GAP_MINUTES:
                burst_flags[a] = True
                burst_flags[a + 1] = True
        burst_share = sum(burst_flags) / n

        near_dup_count = sum(1 for r in author_reviews if review_signals[r["key"]]["near_duplicate_matches"] > 0)
        near_dup_share = near_dup_count / n
        mean_max_sim = float(np.mean([review_signals[r["key"]]["max_similarity"] for r in author_reviews]))
        ratings = [int(r["rating"]) for r in author_reviews if r["rating"]]
        entropy = _entropy(ratings)
        five_star_share = (sum(1 for rt in ratings if rt == 5) / len(ratings)) if ratings else 0.0
        unverified = sum(1 for r in author_reviews if r["verified_purchase"] is False)
        unverified_share = unverified / n

        row = [
            float(n), reviews_per_active_day, float(max_per_hour), burst_share, near_dup_share,
            mean_max_sim, entropy, five_star_share, unverified_share,
        ]
        feature_rows.append(row)
        accounts[author] = {
            "external_id": author,
            "display_name": author_reviews[0].get("display_name") or "",
            "review_count": n,
            "listing_count": len({r["listing_key"] for r in author_reviews}),
            "avg_rating": round(float(np.mean(ratings)), 2) if ratings else 0.0,
            "review_keys": [r["key"] for r in author_reviews],
            "features": {name: round(float(value), 4) for name, value in zip(feature_names, row)},
        }

    matrix = np.asarray(feature_rows, dtype=np.float64)
    n_accounts = len(authors)
    if n_accounts >= 5:
        scaler = StandardScaler()
        scaled = scaler.fit_transform(matrix)
        contamination = min(0.15, max(0.05, 4.0 / n_accounts))
        forest = IsolationForest(
            n_estimators=300,
            contamination=contamination,
            random_state=SEED,
            max_samples=min(256, n_accounts),
            n_jobs=1,
        )
        forest.fit(scaled)
        raw_anomaly = -forest.score_samples(scaled)
        boundary = -float(forest.offset_)
        zscores = (matrix - scaler.mean_) / np.where(scaler.scale_ == 0, 1.0, scaler.scale_)
        # Multiplier 6 gives a readable 0-100 scale around the forest boundary.
        bot_scores = [100.0 * _sigmoid(6.0 * (raw - boundary)) for raw in raw_anomaly]
        model_applied = True
    else:
        # Too few accounts for a stable unsupervised fit; use transparent feature flags.
        zscores = np.zeros_like(matrix)
        bot_scores = [
            min(100.0, 20.0 * row[3] + 20.0 * row[4] + 15.0 * row[5] + (10.0 if row[2] >= 3 else 0.0))
            for row in matrix
        ]
        model_applied = False

    for idx, author in enumerate(authors):
        account = accounts[author]
        feature_values = account["features"]
        z = zscores[idx]
        effects: list[tuple[float, str]] = []
        for col, name in enumerate(feature_names):
            direction = SUSPICIOUS_DIRECTION.get(name, 1.0)
            effects.append((float(z[col]) * direction, name))
        effects.sort(reverse=True)
        top_signals = []
        for effect, name in effects:
            if effect < 1.0 or len(top_signals) >= 3:
                continue
            value = feature_values[name]
            top_signals.append(
                {
                    "feature": name,
                    "label": FEATURE_LABELS[name],
                    "strength": round(effect, 2),
                    "detail": _format_signal_detail(name, value),
                }
            )
        campaign = campaign_for_account.get(author)
        bot_score = round(float(bot_scores[idx]), 1)
        if campaign:
            behavior_score = round(max(bot_score, campaign["confidence"] * 100.0), 1)
        else:
            behavior_score = bot_score
        account.update(
            {
                "bot_score": bot_score,
                "behavior_score": behavior_score,
                "is_flagged": bool(behavior_score >= FLAG_SCORE),
                "top_signals": top_signals,
                "cluster_label": campaign["label"] if campaign else None,
                "campaign_label": campaign["label"] if campaign else None,
            }
        )

    for campaign in campaigns:
        campaign["summary"] = (
            f"{campaign['account_count']} accounts posted {campaign['review_count']} reviews across "
            f"{campaign['listing_count']} listings. {campaign['duplicate_account_pairs']} account pairs used "
            f"near-identical text and {campaign['burst_account_pairs']} pairs posted to the same listing "
            f"within {int(CO_REVIEW_WINDOW_MINUTES)} minutes."
        )

    return {
        "accounts": accounts,
        "campaigns": campaigns,
        "review_signals": review_signals,
        "config": {**_config(), "isolation_forest_applied": model_applied, "accounts_analysed": n_accounts},
    }


def normalized_equal(left: str, right: str) -> bool:
    return normalize_text(left) == normalize_text(right)


def _format_signal_detail(name: str, value: float) -> str:
    if name in {"review_count", "max_reviews_per_hour"}:
        return f"{int(round(value))} {FEATURE_DESCRIPTIONS[name]}"
    if name == "reviews_per_active_day":
        return f"{value:.1f} {FEATURE_DESCRIPTIONS[name]}"
    if name == "mean_max_text_similarity":
        return f"{value:.2f} {FEATURE_DESCRIPTIONS[name]}"
    if name == "rating_entropy":
        return f"Rating diversity score {value:.2f}. Low diversity means almost every review has the same star rating."
    return f"{value * 100:.0f}% {FEATURE_DESCRIPTIONS[name]}"


def _config() -> dict[str, Any]:
    return {
        "algorithm": "Isolation Forest (unsupervised account anomaly) + coordination graph",
        "isolation_forest_estimators": 300,
        "isolation_forest_contamination_rule": "min(0.15, max(0.05, 4 / number_of_accounts))",
        "text_similarity_threshold": TEXT_SIMILARITY_THRESHOLD,
        "co_review_window_minutes": CO_REVIEW_WINDOW_MINUTES,
        "burst_gap_minutes": BURST_GAP_MINUTES,
        "min_ring_accounts": MIN_RING_ACCOUNTS,
        "flag_score": FLAG_SCORE,
        "features": [
            {"name": name, "label": label, "meaning": description}
            for name, label, description in FEATURE_INFO
        ],
        "limitations": [
            "Anomaly scores are relative to the uploaded dataset. A small or unusual dataset shifts the baseline.",
            "Coordination means accounts acted together (similar text, close timing). It does not prove that every account is a bot.",
            "Accounts with only one review cannot show frequency or burst patterns, so timing signals are limited.",
        ],
    }
