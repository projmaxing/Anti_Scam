"""Recompute listing risk scores from stored module outputs.

Useful after changing weights or risk bands; it does not re-run the image,
review or behaviour models. Run with the same DATABASE_URL as the API.
"""
from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy.orm import joinedload

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal  # noqa: E402
from app.ml.risk_engine import score_listing  # noqa: E402
from app.models import Campaign, Dataset, Listing, ReviewerProfile  # noqa: E402


def rescore_dataset(db, dataset_id: int) -> int:
    listings = (
        db.query(Listing)
        .options(joinedload(Listing.reviews))
        .filter(Listing.dataset_id == dataset_id)
        .all()
    )
    accounts = db.query(ReviewerProfile).filter(ReviewerProfile.dataset_id == dataset_id).all()
    account_map = {
        account.external_id: {
            "external_id": account.external_id,
            "bot_score": account.bot_score,
            "behavior_score": account.behavior_score,
            "top_signals": account.top_signals or [],
        }
        for account in accounts
    }
    campaigns_db = db.query(Campaign).filter(Campaign.dataset_id == dataset_id).all()
    campaigns = [
        {
            "label": campaign.label,
            "confidence": campaign.confidence,
            "account_count": campaign.account_count,
            "review_count": campaign.review_count,
            "listing_count": campaign.listing_count,
            "listing_ids": campaign.listing_ids or [],
        }
        for campaign in campaigns_db
    ]
    for listing in listings:
        reviews = [
            {
                "suspicion_score": review.suspicion_score,
                "is_suspicious": review.is_suspicious,
                "signals": review.signals or [],
                "duplicate_group": review.duplicate_group,
                "top_tokens": review.top_tokens or [],
                "rating": review.rating,
                "reviewer_external_id": review.reviewer_external_id,
            }
            for review in listing.reviews
        ]
        reviewer_ids = sorted({review["reviewer_external_id"] for review in reviews})
        listing_accounts = [account_map[reviewer_id] for reviewer_id in reviewer_ids if reviewer_id in account_map]
        listing_campaigns = [campaign for campaign in campaigns if listing.external_id in campaign["listing_ids"]]
        score = score_listing(
            image_analysis=listing.image_analysis or {},
            has_image=listing.has_image,
            reviews=reviews,
            accounts=listing_accounts,
            campaigns=listing_campaigns,
        )
        listing.risk_score = float(score["risk_score"])
        listing.risk_category = score["risk_category"]
        listing.priority = score["priority"]
        listing.summary = score["summary"]
        listing.recommended_action = score["recommended_action"]
        listing.reasons = score["reasons"]
        listing.module_scores = score["module_scores"]
        listing.confidence = float(score["evidence_confidence"])
        listing.flagged_review_count = int(score["flagged_review_count"])
        listing.review_count = int(score["review_count"])
    return len(listings)


def main() -> None:
    with SessionLocal() as db:
        datasets = db.query(Dataset).all()
        for dataset in datasets:
            count = rescore_dataset(db, dataset.id)
            print(f"Rescored dataset {dataset.id}: {count} listings")
        db.commit()


if __name__ == "__main__":
    main()
