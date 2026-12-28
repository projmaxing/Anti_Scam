from __future__ import annotations

import csv
import io
import math
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Campaign, Dataset, Listing, Review, ReviewerProfile, User
from ..services.analysis import AnalysisError, create_dataset
from ..services.ingest import DatasetValidationError
from ..services.queries import (
    dataset_overview,
    list_dataset_reviews,
    serialize_account,
    serialize_campaign,
    serialize_dataset,
    serialize_listing_item,
    to_iso,
)
from ..services.reports import build_dataset_report_pdf

router = APIRouter(prefix="/api/datasets", tags=["datasets"])

TEMPLATE_CSV = """listing_id,product_title,category,price,seller_id,image_file,review_id,reviewer_id,reviewer_name,rating,review_text,review_timestamp,verified_purchase
LST-2001,Everyday Canvas Tote,Bags,39.00,SL-301,tote.jpg,REV-3001,R-5001,Jordan A.,5,Sturdy bag with room for a laptop and a water bottle. The straps feel well stitched.,2026-11-04T14:30:00Z,yes
LST-2001,Everyday Canvas Tote,Bags,39.00,SL-301,tote.jpg,REV-3002,R-5002,Samira K.,4,Good size for daily errands. The colour is slightly lighter than the photo.,2026-11-06T09:15:00Z,yes
LST-2002,Desk Organiser Tray,Home & Kitchen,18.50,SL-301,tray.jpg,,,,,,,,
"""


def _get_dataset(db: Session, dataset_id: int) -> Dataset:
    dataset = db.get(Dataset, dataset_id)
    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return dataset


@router.get("")
def list_datasets(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[dict]:
    datasets = db.query(Dataset).order_by(Dataset.created_at.desc(), Dataset.id.desc()).all()
    return [serialize_dataset(db, dataset) for dataset in datasets]


@router.get("/template.csv")
def download_template(user: User = Depends(get_current_user)) -> Response:
    return Response(
        content="\ufeff" + TEMPLATE_CSV,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="trustlens_dataset_template.csv"'},
    )


@router.post("", status_code=201)
def upload_dataset(
    name: str | None = Form(default=None),
    file: UploadFile = File(...),
    images: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    filename = file.filename or "dataset.csv"
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=422, detail="Upload the marketplace dataset as a .csv file.")
    limit = settings.max_upload_mb * 1024 * 1024
    content = file.file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(status_code=413, detail=f"The CSV file is larger than {settings.max_upload_mb} MB.")
    if len(images) > settings.max_images_per_upload:
        raise HTTPException(status_code=422, detail=f"Too many images. The MVP limit is {settings.max_images_per_upload} images per upload.")
    image_limit = settings.max_image_mb * 1024 * 1024
    image_files: list[tuple[str, bytes]] = []
    for image in images:
        if not image.filename:
            continue
        data = image.file.read(image_limit + 1)
        image_files.append((image.filename, data))
    try:
        dataset = create_dataset(
            db,
            name=name or "",
            original_filename=filename,
            csv_bytes=content,
            image_files=image_files,
            user=user,
        )
    except DatasetValidationError as exc:
        raise HTTPException(status_code=422, detail={"message": "The dataset has validation errors.", "errors": exc.errors})
    except AnalysisError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    return serialize_dataset(db, dataset)


@router.get("/{dataset_id}")
def get_dataset(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    return serialize_dataset(db, _get_dataset(db, dataset_id))


@router.get("/{dataset_id}/overview")
def get_overview(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    dataset = _get_dataset(db, dataset_id)
    if dataset.status != "completed":
        raise HTTPException(status_code=409, detail="This dataset has not finished processing.")
    return dataset_overview(db, dataset)


@router.get("/{dataset_id}/listings")
def get_listings(
    dataset_id: int,
    risk: str = Query(default="all"),
    status: str = Query(default="all"),
    search: str = Query(default=""),
    sort: str = Query(default="risk"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=5, le=50),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    _get_dataset(db, dataset_id)
    query = db.query(Listing).filter(Listing.dataset_id == dataset_id)
    risk_map = {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low"}
    if risk.lower() != "all":
        if risk.lower() not in risk_map:
            raise HTTPException(status_code=422, detail="risk must be one of: all, critical, high, medium, low.")
        query = query.filter(Listing.risk_category == risk_map[risk.lower()])
    allowed_statuses = {"open", "reviewed", "cleared", "escalated"}
    status_value = status.lower()
    if status_value == "flagged":
        query = query.filter(Listing.risk_category.in_(["High", "Critical"]))
    elif status_value != "all":
        if status_value not in allowed_statuses:
            raise HTTPException(status_code=422, detail="status must be one of: all, flagged, open, reviewed, cleared, escalated.")
        query = query.filter(Listing.status == status_value)
    needle = search.strip()
    if needle:
        pattern = f"%{needle}%"
        query = query.filter(
            or_(
                Listing.external_id.ilike(pattern),
                Listing.title.ilike(pattern),
                Listing.seller_id.ilike(pattern),
                Listing.category.ilike(pattern),
            )
        )
    total = query.count()
    if sort == "risk_asc":
        query = query.order_by(Listing.risk_score.asc(), Listing.external_id.asc())
    elif sort == "recent":
        query = query.order_by(Listing.updated_at.desc(), Listing.risk_score.desc())
    elif sort == "reviews":
        query = query.order_by(Listing.flagged_review_count.desc(), Listing.risk_score.desc())
    else:
        query = query.order_by(Listing.risk_score.desc(), Listing.external_id.asc())
    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "items": [serialize_listing_item(listing) for listing in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, math.ceil(total / page_size)),
    }


@router.get("/{dataset_id}/reviews")
def get_reviews(
    dataset_id: int,
    flagged_only: bool = Query(default=True),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    _get_dataset(db, dataset_id)
    return list_dataset_reviews(db, dataset_id, flagged_only=flagged_only, limit=limit, offset=offset)


@router.get("/{dataset_id}/accounts")
def get_accounts(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    _get_dataset(db, dataset_id)
    accounts = (
        db.query(ReviewerProfile)
        .options(joinedload(ReviewerProfile.campaign))
        .filter(ReviewerProfile.dataset_id == dataset_id)
        .order_by(ReviewerProfile.behavior_score.desc(), ReviewerProfile.bot_score.desc(), ReviewerProfile.external_id.asc())
        .all()
    )
    campaigns = (
        db.query(Campaign)
        .filter(Campaign.dataset_id == dataset_id)
        .order_by(Campaign.confidence.desc(), Campaign.id.asc())
        .all()
    )
    coordinated = {account_id for campaign in campaigns for account_id in (campaign.account_ids or [])}
    return {
        "items": [serialize_account(account) for account in accounts],
        "campaigns": [serialize_campaign(campaign) for campaign in campaigns],
        "summary": {
            "account_count": len(accounts),
            "behavior_flagged_count": sum(1 for account in accounts if account.is_flagged),
            "coordinated_count": len(coordinated),
            "campaign_count": len(campaigns),
        },
    }


@router.get("/{dataset_id}/campaigns")
def get_campaigns(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    _get_dataset(db, dataset_id)
    campaigns = db.query(Campaign).filter(Campaign.dataset_id == dataset_id).order_by(Campaign.confidence.desc(), Campaign.id.asc()).all()
    return {"items": [serialize_campaign(campaign) for campaign in campaigns]}


@router.get("/{dataset_id}/export/listings.csv")
def export_listings_csv(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Response:
    dataset = _get_dataset(db, dataset_id)
    listings = (
        db.query(Listing)
        .filter(Listing.dataset_id == dataset_id)
        .order_by(Listing.risk_score.desc(), Listing.external_id.asc())
        .all()
    )
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(
        [
            "listing_id", "title", "category", "price", "seller_id", "risk_score", "risk_category", "priority",
            "status", "image_ai_probability", "image_signal_available", "review_score", "behavior_score",
            "flagged_reviews", "total_reviews", "evidence_confidence", "primary_reasons", "recommended_action",
            "updated_at",
        ]
    )
    for listing in listings:
        modules = listing.module_scores or {}
        reasons = " | ".join(reason.get("title", "") for reason in (listing.reasons or []) if reason.get("severity") != "info")
        writer.writerow(
            [
                listing.external_id, listing.title, listing.category,
                f"{listing.price:.2f}" if listing.price is not None else "",
                listing.seller_id, f"{listing.risk_score:.1f}", listing.risk_category, listing.priority, listing.status,
                f"{float((listing.image_analysis or {}).get('ai_probability', 0.0)):.4f}",
                "yes" if listing.has_image else "no",
                f"{float((modules.get('review') or {}).get('score', 0.0)):.1f}",
                f"{float((modules.get('behavior') or {}).get('score', 0.0)):.1f}",
                listing.flagged_review_count, listing.review_count, f"{listing.confidence:.3f}", reasons,
                listing.recommended_action, to_iso(listing.updated_at),
            ]
        )
    filename = f"trustlens_dataset_{dataset.id}_listings.csv"
    return Response(
        content="\ufeff" + output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{dataset_id}/export/reviews.csv")
def export_reviews_csv(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Response:
    dataset = _get_dataset(db, dataset_id)
    reviews = (
        db.query(Review)
        .options(joinedload(Review.listing))
        .filter(Review.dataset_id == dataset_id)
        .order_by(Review.suspicion_score.desc(), Review.id.asc())
        .all()
    )
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(
        [
            "review_id", "listing_id", "listing_title", "listing_risk_category", "reviewer_id", "reviewer_name",
            "rating", "review_timestamp", "verified_purchase", "suspicion_score", "is_suspicious", "duplicate_group",
            "signals", "review_text",
        ]
    )
    for review in reviews:
        writer.writerow(
            [
                review.external_id, review.listing.external_id if review.listing else "", review.listing.title if review.listing else "",
                review.listing.risk_category if review.listing else "", review.reviewer_external_id, review.reviewer_name,
                review.rating, to_iso(review.reviewed_at) or "",
                "" if review.verified_purchase is None else ("yes" if review.verified_purchase else "no"),
                f"{review.suspicion_score:.4f}", "yes" if review.is_suspicious else "no", review.duplicate_group or "",
                " | ".join(signal.get("label", "") for signal in (review.signals or [])), review.text,
            ]
        )
    filename = f"trustlens_dataset_{dataset.id}_reviews.csv"
    return Response(
        content="\ufeff" + output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{dataset_id}/export/report.pdf")
def export_report_pdf(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Response:
    dataset = _get_dataset(db, dataset_id)
    if dataset.status != "completed":
        raise HTTPException(status_code=409, detail="This dataset has not finished processing.")
    content = build_dataset_report_pdf(db, dataset, user.name)
    filename = f"trustlens_dataset_{dataset.id}_report.pdf"
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
