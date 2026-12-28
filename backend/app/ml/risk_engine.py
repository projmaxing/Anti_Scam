"""Explainable Trust Intelligence Engine.

The engine combines three independent module scores into one listing risk
score. It does not treat AI text, fake reviews and bot behaviour as the same
thing: each module keeps its own score, weight and contribution.
"""
from __future__ import annotations

from typing import Any

BASE_WEIGHTS = {"image": 0.30, "review": 0.40, "behavior": 0.30}
RISK_BANDS = [
    ("Critical", 75.0, "P1"),
    ("High", 55.0, "P2"),
    ("Medium", 30.0, "P3"),
    ("Low", 0.0, "P4"),
]
MODEL_VERSION = "1.0.0"


def risk_category(score: float) -> tuple[str, str]:
    for category, floor, priority in RISK_BANDS:
        if score >= floor:
            return category, priority
    return "Low", "P4"


def _reason(code: str, title: str, detail: str, module: str, severity: str, contribution: float) -> dict[str, Any]:
    return {
        "code": code,
        "title": title,
        "detail": detail,
        "module": module,
        "severity": severity,
        "contribution": round(float(contribution), 1),
    }


def _recommended_action(category: str, image_probability: float, flagged_reviews: int, review_count: int, campaigns: list[dict]) -> str:
    if category == "Critical":
        return "Escalate now. Pause the listing, preserve the evidence and assign a senior investigator."
    if category == "High":
        if campaigns:
            return "Open a coordinated-activity investigation and hold the linked reviews while you verify the accounts."
        if image_probability >= 0.80 and flagged_reviews:
            return "Request the original image files from the seller and hold the suspicious reviews."
        if flagged_reviews:
            return "Assign for manual review. Verify the suspicious reviews against purchase records."
        return "Request source images and seller records before this listing is promoted."
    if category == "Medium":
        if image_probability >= 0.60:
            return "Ask the seller for original image files and proof of production. Keep the listing in the review queue."
        if flagged_reviews:
            return "Manually verify the borderline reviews. No urgent action is needed."
        return "Review during the next moderation cycle."
    return "No immediate action. Keep the listing in standard monitoring."


def score_listing(
    *,
    image_analysis: dict[str, Any] | None,
    has_image: bool,
    reviews: list[dict[str, Any]],
    accounts: list[dict[str, Any]],
    campaigns: list[dict[str, Any]],
) -> dict[str, Any]:
    """Return risk score, band, priority, module breakdown, reasons and summary.

    reviews: list of {suspicion_score, is_suspicious, signals, duplicate_group,
             top_tokens, rating, reviewer_external_id}
    accounts: reviewer profiles for reviewers on this listing
    campaigns: coordination campaigns that include this listing
    """
    review_count = len(reviews)
    flagged_reviews = sum(1 for review in reviews if review.get("is_suspicious"))
    probabilities = sorted((float(r["suspicion_score"]) for r in reviews), reverse=True)
    image_available = bool(has_image and image_analysis and image_analysis.get("available"))
    image_probability = float(image_analysis.get("ai_probability", 0.0)) if image_available else 0.0

    # ---- Module 1: image ----------------------------------------------------
    image_score = 100.0 * image_probability if image_available else 0.0

    # ---- Module 2: review language -----------------------------------------
    if review_count > 0:
        top_three = probabilities[:3]
        review_score = 100.0 * (0.70 * top_three[0] + 0.30 * (sum(top_three) / len(top_three)))
    else:
        review_score = 0.0

    # ---- Module 3: reviewer behaviour --------------------------------------
    if accounts:
        behavior_score = max(float(account.get("behavior_score", 0.0)) for account in accounts)
        max_bot_score = max(float(account.get("bot_score", 0.0)) for account in accounts)
    else:
        behavior_score = 0.0
        max_bot_score = 0.0

    available = {
        "image": image_available,
        "review": review_count > 0,
        "behavior": bool(accounts),
    }
    raw_scores = {"image": image_score, "review": review_score, "behavior": behavior_score}
    # Fixed base weights. A missing module keeps its weight and contributes 0,
    # so one available signal can never be amplified into an automatic Critical.
    effective_weights = {name: (BASE_WEIGHTS[name] if available[name] else 0.0) for name in BASE_WEIGHTS}
    contributions = {name: effective_weights[name] * raw_scores[name] for name in BASE_WEIGHTS}
    total_score = round(sum(contributions.values()), 1)
    total_score = max(0.0, min(100.0, total_score))
    category, priority = risk_category(total_score)
    total_weight = sum(effective_weights.values())

    module_scores: dict[str, Any] = {}
    for name in ("image", "review", "behavior"):
        module_scores[name] = {
            "available": bool(available[name]),
            "score": round(float(raw_scores[name]), 1),
            "weight": round(float(effective_weights[name]), 4),
            "base_weight": BASE_WEIGHTS[name],
            "contribution": round(float(contributions[name]), 1),
        }

    reasons: list[dict[str, Any]] = []
    # ---- Image reasons ------------------------------------------------------
    if image_available:
        module_scores["image"]["confidence"] = round(float(image_analysis.get("confidence", 0.0)), 3)
        if image_probability >= 0.60:
            severity = "high" if image_probability >= 0.80 else "medium"
            indicator_name = "Generator fingerprint" if image_probability >= 0.80 else "Elevated generator fingerprint"
            reasons.append(
                _reason(
                    "synthetic_image_signal",
                    indicator_name,
                    f"The image classifier estimates a {image_probability * 100:.1f}% probability that the product image is AI-generated.",
                    "image",
                    severity,
                    contributions["image"],
                )
            )
        elif image_probability >= 0.35:
            reasons.append(
                _reason(
                    "borderline_image",
                    "Borderline image authenticity",
                    f"The image classifier is uncertain ({image_probability * 100:.1f}% synthetic). The result is close to its decision boundary.",
                    "image",
                    "low",
                    contributions["image"],
                )
            )
    else:
        module_scores["image"]["confidence"] = 0.0
        reasons.append(
            _reason(
                "missing_image",
                "No product image available",
                "The image module could not run because no matching image file was supplied. Missing evidence keeps its weight and adds 0 points; it is not treated as risk.",
                "image",
                "info",
                0.0,
            )
        )

    # ---- Review reasons -----------------------------------------------------
    if review_count > 0:
        top_probability = probabilities[0]
        max_review_confidence = max(abs(p - 0.5) * 2.0 for p in probabilities[:3])
        module_scores["review"]["confidence"] = round(float(max_review_confidence), 3)
        if flagged_reviews:
            severity = "high" if (flagged_reviews / review_count >= 0.5 or top_probability >= 0.85) else "medium"
            reasons.append(
                _reason(
                    "suspicious_review_language",
                    "Suspicious review language",
                    f"{flagged_reviews} of {review_count} reviews match language patterns linked to deceptive reviews. "
                    f"The highest score is {top_probability * 100:.1f}%.",
                    "review",
                    severity,
                    contributions["review"],
                )
            )
        elif contributions["review"] >= 8.0:
            reasons.append(
                _reason(
                    "borderline_review_language",
                    "Borderline review language",
                    f"No review crossed the flag threshold, but the strongest review scored {top_probability * 100:.1f}%, which is above the model's alert boundary.",
                    "review",
                    "low",
                    contributions["review"],
                )
            )
        duplicate_reviews = [r for r in reviews if r.get("duplicate_group")]
        if duplicate_reviews:
            groups = sorted({r["duplicate_group"] for r in duplicate_reviews if r.get("duplicate_group")})
            reasons.append(
                _reason(
                    "repeated_review_language",
                    "Repeated review text",
                    f"{len(duplicate_reviews)} reviews are near-duplicates of other reviews ({', '.join(groups[:3])}{'…' if len(groups) > 3 else ''}).",
                    "review",
                    "medium" if len(duplicate_reviews) >= 2 else "low",
                    0.0,
                )
            )
        mismatched = [r for r in reviews if any(s.get("code") == "rating_sentiment_mismatch" for s in r.get("signals", []))]
        if mismatched:
            reasons.append(
                _reason(
                    "rating_sentiment_mismatch",
                    "Rating and sentiment mismatch",
                    f"{len(mismatched)} review{'s' if len(mismatched) != 1 else ''} use text whose tone does not match the star rating.",
                    "review",
                    "low",
                    0.0,
                )
            )
    else:
        module_scores["review"]["confidence"] = 0.0

    # ---- Behaviour reasons --------------------------------------------------
    if accounts:
        module_scores["behavior"]["confidence"] = round(min(1.0, behavior_score / 100.0), 3)
        if campaigns:
            top_campaign = max(campaigns, key=lambda c: float(c.get("confidence", 0.0)))
            confidence = float(top_campaign.get("confidence", 0.0))
            reasons.append(
                _reason(
                    "coordinated_activity",
                    "Coordinated reviewer activity",
                    f"{top_campaign.get('label', 'Cluster')}: {top_campaign.get('account_count', 0)} accounts posted "
                    f"{top_campaign.get('review_count', 0)} reviews across {top_campaign.get('listing_count', 0)} listings, "
                    f"with near-identical text and burst timing. Cluster confidence: {confidence * 100:.0f}%.",
                    "behavior",
                    "high" if confidence >= 0.75 else "medium",
                    contributions["behavior"],
                )
            )
        flagged_accounts = [a for a in accounts if float(a.get("behavior_score", 0.0)) >= 60.0]
        if flagged_accounts:
            top_account = max(flagged_accounts, key=lambda a: float(a.get("behavior_score", 0.0)))
            signal_text = ""
            top_signals = top_account.get("top_signals") or []
            if top_signals:
                signal_text = f" Strongest signal: {top_signals[0].get('label', '')}."
            if not campaigns:
                reasons.append(
                    _reason(
                        "anomalous_reviewer_behaviour",
                        "Anomalous reviewer behaviour",
                        f"Reviewer {top_account.get('external_id')} has a behaviour score of "
                        f"{float(top_account.get('behavior_score', 0.0)):.0f}/100.{signal_text}",
                        "behavior",
                        "high" if float(top_account.get("behavior_score", 0.0)) >= 80.0 else "medium",
                        contributions["behavior"],
                    )
                )
            elif len(flagged_accounts) > 1:
                reasons.append(
                    _reason(
                        "multiple_anomalous_accounts",
                        "Multiple anomalous accounts",
                        f"{len(flagged_accounts)} reviewers on this listing have behaviour scores above 60/100.",
                        "behavior",
                        "medium",
                        0.0,
                    )
                )
        if contributions["behavior"] >= 6.0 and not campaigns and not flagged_accounts:
            reasons.append(
                _reason(
                    "borderline_reviewer_behaviour",
                    "Borderline reviewer behaviour",
                    f"The strongest reviewer behaviour score on this listing is {behavior_score:.0f}/100.",
                    "behavior",
                    "low",
                    contributions["behavior"],
                )
            )
        if max_bot_score >= 60.0 and campaigns:
            reasons.append(
                _reason(
                    "isolation_forest_outlier",
                    "Account behaviour outlier",
                    f"An account on this listing is also an outlier in the Isolation Forest model (bot score {max_bot_score:.0f}/100).",
                    "behavior",
                    "medium",
                    0.0,
                )
            )
    else:
        module_scores["behavior"]["confidence"] = 0.0

    reasons.sort(key=lambda item: (-item["contribution"], {"high": 0, "medium": 1, "low": 2, "info": 3}[item["severity"]]))

    confidence_parts = []
    for name in ("image", "review", "behavior"):
        info = module_scores[name]
        if info["available"] and info["weight"] > 0:
            confidence_parts.append(info["weight"] * float(info.get("confidence", 0.0)))
    evidence_confidence = round(sum(confidence_parts), 3)

    if reasons and any(r["severity"] != "info" for r in reasons):
        leading = next((r for r in reasons if r["severity"] != "info"), reasons[0])
        summary = f"{category} risk ({total_score:.0f}/100). Main concern: {leading['title'].lower()}."
    else:
        summary = (
            "No strong fraud signals were found across the available modules."
            if total_weight > 0
            else "Not enough evidence to score this listing. Add a product image or reviews."
        )

    return {
        "risk_score": total_score,
        "risk_category": category,
        "priority": priority,
        "summary": summary,
        "recommended_action": _recommended_action(category, image_probability, flagged_reviews, review_count, campaigns),
        "reasons": reasons,
        "module_scores": module_scores,
        "evidence_confidence": evidence_confidence,
        "review_count": review_count,
        "flagged_review_count": flagged_reviews,
        "engine_version": MODEL_VERSION,
    }


def engine_metadata() -> dict[str, Any]:
    return {
        "name": "Trust Intelligence Engine",
        "version": MODEL_VERSION,
        "base_weights": BASE_WEIGHTS,
        "risk_bands": [
            {"category": category, "floor": floor, "priority": priority} for category, floor, priority in RISK_BANDS
        ],
        "review_aggregation": "0.70 * highest review probability + 0.30 * mean of top three review probabilities",
        "image_aggregation": "100 * image model synthetic probability",
        "behavior_aggregation": "highest reviewer behaviour score on the listing",
        "missing_module_rule": "A module without input keeps its base weight and contributes 0 points. Missing evidence is never redistributed to amplify other signals.",
        "notes": [
            "Scores are additive weighted contributions. Every reason shows the module and points it contributed.",
            "One weak signal alone is not enough for a Critical score. Multi-signal corroboration raises the score.",
        ],
    }
