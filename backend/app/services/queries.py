"""Query helpers and API serialisers."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from ..ml.risk_engine import BASE_WEIGHTS
from ..models import ActionLog, Campaign, Dataset, Listing, Review, ReviewerProfile
from .analysis import dataset_usage

CATEGORY_ORDER = ["Critical", "High", "Medium", "Low"]


def to_iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def image_url(listing: Listing) -> str | None:
    return f"/media/{listing.image_path}" if listing.image_path else None


def serialize_user(user) -> dict[str, Any]:
    return {"id": user.id, "email": user.email, "name": user.name, "role": user.role}


def serialize_dataset(db: Session, dataset: Dataset) -> dict[str, Any]:
    usage = dataset_usage(db, dataset.id) if dataset.status == "completed" else {
        "listing_count": 0,
        "review_count": 0,
        "account_count": 0,
        "campaign_count": 0,
        "flagged_listing_count": 0,
        "flagged_review_count": 0,
        "coordinated_account_count": 0,
        "behavior_flagged_account_count": 0,
        "image_count": 0,
        "open_investigations": 0,
        "escalated_count": 0,
        "cleared_count": 0,
        "reviewed_count": 0,
    }
    return {
        "id": dataset.id,
        "name": dataset.name,
        "original_filename": dataset.original_filename,
        "status": dataset.status,
        "error_message": dataset.error_message,
        "warnings": dataset.warnings or [],
        "uploaded_by": dataset.uploaded_by.name if dataset.uploaded_by else "System",
        "created_at": to_iso(dataset.created_at),
        "completed_at": to_iso(dataset.completed_at),
        **usage,
    }


def top_reason_title(listing: Listing) -> str | None:
    reasons = listing.reasons or []
    for reason in reasons:
        if reason.get("severity") != "info":
            return reason.get("title")
    return reasons[0].get("title") if reasons else None


def serialize_listing_item(listing: Listing) -> dict[str, Any]:
    modules = listing.module_scores or {}
    return {
        "id": listing.id,
        "dataset_id": listing.dataset_id,
        "external_id": listing.external_id,
        "title": listing.title,
        "category": listing.category,
        "price": listing.price,
        "seller_id": listing.seller_id,
        "image_url": image_url(listing),
        "has_image": listing.has_image,
        "risk_score": listing.risk_score,
        "risk_category": listing.risk_category,
        "priority": listing.priority,
        "status": listing.status,
        "review_count": listing.review_count,
        "flagged_review_count": listing.flagged_review_count,
        "image_probability": float((listing.image_analysis or {}).get("ai_probability", 0.0)),
        "image_score": float((modules.get("image") or {}).get("score", 0.0)),
        "review_score": float((modules.get("review") or {}).get("score", 0.0)),
        "behavior_score": float((modules.get("behavior") or {}).get("score", 0.0)),
        "top_reason": top_reason_title(listing),
        "summary": listing.summary,
        "updated_at": to_iso(listing.updated_at),
    }


def serialize_review(review: Review) -> dict[str, Any]:
    return {
        "id": review.id,
        "external_id": review.external_id,
        "reviewer_external_id": review.reviewer_external_id,
        "reviewer_name": review.reviewer_name,
        "rating": review.rating,
        "text": review.text,
        "reviewed_at": to_iso(review.reviewed_at),
        "verified_purchase": review.verified_purchase,
        "suspicion_score": review.suspicion_score,
        "is_suspicious": review.is_suspicious,
        "signals": review.signals or [],
        "top_tokens": review.top_tokens or [],
        "duplicate_group": review.duplicate_group,
    }


def serialize_campaign(campaign: Campaign) -> dict[str, Any]:
    return {
        "id": campaign.id,
        "label": campaign.label,
        "confidence": campaign.confidence,
        "account_count": campaign.account_count,
        "review_count": campaign.review_count,
        "listing_count": campaign.listing_count,
        "summary": campaign.summary,
        "account_ids": campaign.account_ids or [],
        "listing_ids": campaign.listing_ids or [],
        "evidence": campaign.evidence or {},
        "created_at": to_iso(campaign.created_at),
    }


def serialize_account(account: ReviewerProfile) -> dict[str, Any]:
    return {
        "id": account.id,
        "external_id": account.external_id,
        "display_name": account.display_name,
        "review_count": account.review_count,
        "suspicious_review_count": account.suspicious_review_count,
        "listing_count": account.listing_count,
        "avg_rating": account.avg_rating,
        "bot_score": account.bot_score,
        "behavior_score": account.behavior_score,
        "is_flagged": account.is_flagged,
        "features": account.features or {},
        "top_signals": account.top_signals or [],
        "cluster_label": account.cluster_label,
        "campaign": (
            {"label": account.campaign.label, "confidence": account.campaign.confidence, "summary": account.campaign.summary}
            if account.campaign
            else None
        ),
    }


def serialize_action(action: ActionLog) -> dict[str, Any]:
    return {
        "id": action.id,
        "action": action.action,
        "note": action.note,
        "user_name": action.user_name,
        "created_at": to_iso(action.created_at),
    }


def serialize_listing_detail(db: Session, listing: Listing) -> dict[str, Any]:
    reviews = sorted(listing.reviews, key=lambda review: review.suspicion_score, reverse=True)
    reviewer_ids = sorted({review.reviewer_external_id for review in reviews})
    accounts = (
        db.query(ReviewerProfile)
        .options(joinedload(ReviewerProfile.campaign))
        .filter(ReviewerProfile.dataset_id == listing.dataset_id, ReviewerProfile.external_id.in_(reviewer_ids))
        .all()
        if reviewer_ids
        else []
    )
    account_by_id = {account.external_id: account for account in accounts}
    all_campaigns = db.query(Campaign).filter(Campaign.dataset_id == listing.dataset_id).order_by(Campaign.confidence.desc()).all()
    linked_campaigns = [campaign for campaign in all_campaigns if listing.external_id in (campaign.listing_ids or [])]
    actions = sorted(listing.actions, key=lambda action: action.created_at, reverse=True)
    detail = serialize_listing_item(listing)
    detail.update(
        {
            "image_filename": listing.image_filename,
            "image_analysis": listing.image_analysis or {},
            "module_scores": listing.module_scores or {},
            "reasons": listing.reasons or [],
            "recommended_action": listing.recommended_action,
            "decision_note": listing.decision_note,
            "confidence": listing.confidence,
            "created_at": to_iso(listing.created_at),
            "reviews": [serialize_review(review) for review in reviews],
            "reviewers": [serialize_account(account_by_id[reviewer_id]) for reviewer_id in reviewer_ids if reviewer_id in account_by_id],
            "campaigns": [serialize_campaign(campaign) for campaign in linked_campaigns],
            "actions": [serialize_action(action) for action in actions],
        }
    )
    return detail


def dataset_overview(db: Session, dataset: Dataset) -> dict[str, Any]:
    usage = dataset_usage(db, dataset.id)
    listings = db.query(Listing).filter(Listing.dataset_id == dataset.id).all()
    campaigns = db.query(Campaign).filter(Campaign.dataset_id == dataset.id).order_by(Campaign.confidence.desc()).all()

    counts = {category: 0 for category in CATEGORY_ORDER}
    for listing in listings:
        if listing.risk_category in counts:
            counts[listing.risk_category] += 1
    total_listings = len(listings)
    risk_distribution = [
        {
            "category": category,
            "count": counts[category],
            "percentage": round((counts[category] / total_listings * 100.0) if total_listings else 0.0, 1),
        }
        for category in CATEGORY_ORDER
    ]

    module_defs = [
        ("image", "Image authenticity", float(BASE_WEIGHTS["image"])),
        ("review", "Review language", float(BASE_WEIGHTS["review"])),
        ("behavior", "Reviewer behaviour", float(BASE_WEIGHTS["behavior"])),
    ]
    module_summary = []
    for key, label, weight in module_defs:
        scores = []
        signal_count = 0
        for listing in listings:
            module = (listing.module_scores or {}).get(key) or {}
            if module.get("available"):
                value = float(module.get("score", 0.0))
                scores.append(value)
                if key == "image" and float((listing.image_analysis or {}).get("ai_probability", 0.0)) >= 0.60:
                    signal_count += 1
                elif key == "review" and listing.flagged_review_count > 0:
                    signal_count += 1
                elif key == "behavior" and value >= 60.0:
                    signal_count += 1
        module_summary.append(
            {
                "key": key,
                "label": label,
                "average_score": round(sum(scores) / len(scores), 1) if scores else 0.0,
                "signal_count": signal_count,
                "listings_covered": len(scores),
                "weight": weight,
            }
        )

    image_signals = sum(1 for l in listings if l.has_image and float((l.image_analysis or {}).get("ai_probability", 0.0)) >= 0.60)
    review_signals = sum(1 for l in listings if l.flagged_review_count > 0)
    behavior_signals = sum(1 for l in listings if float(((l.module_scores or {}).get("behavior") or {}).get("score", 0.0)) >= 60.0)
    multi_signal = sum(
        1
        for l in listings
        if sum(
            [
                bool(l.has_image and float((l.image_analysis or {}).get("ai_probability", 0.0)) >= 0.60),
                l.flagged_review_count > 0,
                float(((l.module_scores or {}).get("behavior") or {}).get("score", 0.0)) >= 60.0,
            ]
        )
        >= 2
    )

    flagged_sorted = sorted(listings, key=lambda l: (-l.risk_score, l.external_id))
    open_queue = [l for l in flagged_sorted if l.risk_category in {"High", "Critical"} and l.status == "open"]
    queue_source = open_queue if open_queue else [l for l in flagged_sorted if l.risk_category in {"High", "Critical"}]
    priority_queue = [serialize_listing_item(listing) for listing in queue_source[:6]]

    recent_rows = (
        db.query(ActionLog)
        .options(joinedload(ActionLog.listing))
        .filter(ActionLog.dataset_id == dataset.id)
        .order_by(ActionLog.created_at.desc())
        .limit(6)
        .all()
    )
    recent_activity = [
        {
            **serialize_action(action),
            "listing_id": action.listing_id,
            "listing_external_id": action.listing.external_id if action.listing else "",
            "listing_title": action.listing.title if action.listing else "",
        }
        for action in recent_rows
    ]

    mean_risk = round(sum(l.risk_score for l in listings) / total_listings, 1) if total_listings else 0.0
    suspicious = usage["flagged_listing_count"]
    status_breakdown = {
        status: sum(1 for listing in listings if listing.status == status)
        for status in ("open", "reviewed", "cleared", "escalated")
    }
    campaigns_serialized = [serialize_campaign(campaign) for campaign in campaigns]

    return {
        "dataset": serialize_dataset(db, dataset),
        "kpis": {
            "total_listings": total_listings,
            "suspicious_listings": suspicious,
            "suspicious_share": round((suspicious / total_listings * 100.0) if total_listings else 0.0, 1),
            "total_reviews": usage["review_count"],
            "flagged_reviews": usage["flagged_review_count"],
            "total_accounts": usage["account_count"],
            "coordinated_accounts": usage["coordinated_account_count"],
            "behavior_flagged_accounts": usage["behavior_flagged_account_count"],
            "open_investigations": usage["open_investigations"],
            "mean_risk": mean_risk,
            "escalated": usage["escalated_count"],
            "cleared": usage["cleared_count"],
            "reviewed": usage["reviewed_count"],
            "multi_signal_listings": multi_signal,
        },
        "risk_distribution": risk_distribution,
        "module_summary": module_summary,
        "signal_summary": {
            "image_signals": image_signals,
            "review_signals": review_signals,
            "behavior_signals": behavior_signals,
            "missing_images": sum(1 for l in listings if not l.has_image),
            "multi_signal_listings": multi_signal,
        },
        "priority_queue": priority_queue,
        "top_campaigns": campaigns_serialized[:3],
        "campaigns": campaigns_serialized,
        "recent_activity": recent_activity,
        "status_breakdown": status_breakdown,
    }


def list_dataset_reviews(
    db: Session,
    dataset_id: int,
    *,
    flagged_only: bool,
    limit: int,
    offset: int,
    listing_risk: str | None = None,
) -> dict[str, Any]:
    base = db.query(Review).options(joinedload(Review.listing)).filter(Review.dataset_id == dataset_id)
    if flagged_only:
        base = base.filter(Review.is_suspicious.is_(True))
    total = base.count()
    all_count = db.query(func.count(Review.id)).filter(Review.dataset_id == dataset_id).scalar() or 0
    flagged_count = db.query(func.count(Review.id)).filter(Review.dataset_id == dataset_id, Review.is_suspicious.is_(True)).scalar() or 0
    rows = base.order_by(Review.suspicion_score.desc(), Review.id.asc()).offset(offset).limit(limit).all()
    items = []
    for review in rows:
        listing = review.listing
        items.append(
            {
                **serialize_review(review),
                "listing_id": review.listing_id,
                "listing_external_id": listing.external_id,
                "listing_title": listing.title,
                "listing_risk_category": listing.risk_category,
                "listing_risk_score": listing.risk_score,
            }
        )
    return {"items": items, "total": total, "all_count": all_count, "flagged_count": flagged_count}
