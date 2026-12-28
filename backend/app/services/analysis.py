"""Dataset upload, orchestration and persistence of analysis results."""
from __future__ import annotations

import copy
import hashlib
import logging
from collections import Counter, OrderedDict, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from ..config import settings
from ..ml.bot_detector import analyze_behaviour
from ..ml.image_detector import get_image_detector, unavailable_analysis
from ..ml.review_detector import get_review_detector
from ..ml.risk_engine import score_listing
from ..models import (
    ActionLog,
    Campaign,
    Dataset,
    Listing,
    Review,
    ReviewerProfile,
    User,
)
from .ingest import DatasetValidationError, parse_marketplace_csv

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
_IMAGE_CACHE: OrderedDict[str, dict[str, Any]] = OrderedDict()
_IMAGE_CACHE_LIMIT = 512


class AnalysisError(RuntimeError):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _safe_filename(name: str) -> str:
    return Path(name.replace("\\", "/")).name.strip()


def save_uploaded_images(image_dir: Path, files: list[tuple[str, bytes]]) -> tuple[dict[str, tuple[str, Path]], list[str]]:
    """Save uploaded images. Returns lower-case filename -> (saved name, path)."""
    if len(files) > settings.max_images_per_upload:
        raise DatasetValidationError([f"Too many images. The MVP limit is {settings.max_images_per_upload} images per upload."])
    image_dir.mkdir(parents=True, exist_ok=True)
    saved: dict[str, tuple[str, Path]] = {}
    warnings: list[str] = []
    for original_name, content in files:
        base = _safe_filename(original_name)
        if not base:
            continue
        suffix = Path(base).suffix.lower()
        if suffix not in ALLOWED_IMAGE_EXTENSIONS:
            warnings.append(f"'{base}' was skipped because it is not a supported image type.")
            continue
        if len(content) > settings.max_image_mb * 1024 * 1024:
            warnings.append(f"'{base}' was skipped because it is larger than {settings.max_image_mb} MB.")
            continue
        if not content:
            warnings.append(f"'{base}' was skipped because it is empty.")
            continue
        target = image_dir / base
        target.write_bytes(content)
        saved[base.lower()] = (base, target)
    return saved, warnings


def _cached_image_analysis(path: Path) -> dict[str, Any]:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    cache_key = f"{digest}:image-model-v1"
    if cache_key in _IMAGE_CACHE:
        _IMAGE_CACHE.move_to_end(cache_key)
        return copy.deepcopy(_IMAGE_CACHE[cache_key])
    analysis = get_image_detector().analyze(path)
    _IMAGE_CACHE[cache_key] = copy.deepcopy(analysis)
    while len(_IMAGE_CACHE) > _IMAGE_CACHE_LIMIT:
        _IMAGE_CACHE.popitem(last=False)
    return analysis


def _signal(code: str, label: str, severity: str, detail: str) -> dict[str, str]:
    return {"code": code, "label": label, "severity": severity, "detail": detail}


def _enrich_review_signals(
    *,
    review: dict[str, Any],
    probability: float,
    prediction: dict[str, Any],
    linguistic: dict[str, Any],
    behaviour_signal: dict[str, Any],
    account: dict[str, Any],
) -> list[dict[str, str]]:
    signals: list[dict[str, str]] = []
    promo_hits = linguistic["promotional_phrases"]
    if promo_hits:
        shown = ", ".join(f"“{phrase}”" for phrase in promo_hits[:3])
        signals.append(
            _signal(
                "promotional_language",
                "Promotional phrasing",
                "medium" if len(promo_hits) == 1 else "high",
                f"Contains {len(promo_hits)} promotional phrase{'s' if len(promo_hits) != 1 else ''}: {shown}.",
            )
        )
    if linguistic["exclamation_count"] >= 3 or linguistic["all_caps_style"]:
        pieces = []
        if linguistic["exclamation_count"] >= 3:
            pieces.append(f"{linguistic['exclamation_count']} exclamation marks")
        if linguistic["all_caps_style"]:
            pieces.append(f"{linguistic['caps_ratio'] * 100:.0f}% capital letters")
        signals.append(
            _signal(
                "emphatic_style",
                "Emphatic writing style",
                "low",
                "Unusually emphatic punctuation or capitalisation: " + " and ".join(pieces) + ".",
            )
        )
    if behaviour_signal.get("duplicate_group"):
        matches = int(behaviour_signal.get("near_duplicate_matches", 0))
        similarity = float(behaviour_signal.get("max_similarity", 0.0))
        signals.append(
            _signal(
                "repeated_language",
                "Near-duplicate text",
                "high" if matches >= 2 else "medium",
                f"Matches {matches} review{'s' if matches != 1 else ''} from other accounts "
                f"(group {behaviour_signal['duplicate_group']}); closest word-set similarity {similarity * 100:.0f}%.",
            )
        )
    if linguistic["star_sentiment_mismatch"]:
        signals.append(
            _signal(
                "rating_sentiment_mismatch",
                "Rating and sentiment mismatch",
                "medium",
                f"The {review['rating']}-star rating does not match the tone of the text "
                f"(lexicon polarity {linguistic['polarity']:+.2f}).",
            )
        )
    five_star_share = float(account["features"].get("five_star_share", 0.0))
    if review["rating"] == 5 and account["review_count"] >= 3 and five_star_share >= 0.9:
        signals.append(
            _signal(
                "rating_concentration",
                "One-sided rating history",
                "low",
                f"{five_star_share * 100:.0f}% of this account's {account['review_count']} reviews in this dataset are five-star.",
            )
        )
    peers = behaviour_signal.get("co_review_accounts") or []
    if len(peers) >= 2:
        signals.append(
            _signal(
                "co_review_burst",
                "Co-review burst",
                "medium",
                f"Posted on this listing within 30 minutes of {len(peers)} other reviewers: {', '.join(peers[:5])}.",
            )
        )
    if review.get("verified_purchase") is False:
        signals.append(
            _signal(
                "unverified_purchase",
                "Unverified purchase",
                "low",
                "The purchase is marked as unverified. Many genuine reviews are also unverified, so this is context only.",
            )
        )
    order = {"high": 0, "medium": 1, "low": 2, "info": 3}
    signals.sort(key=lambda item: order.get(item["severity"], 9))
    return signals


def _analyze_and_persist(
    db: Session,
    dataset: Dataset,
    *,
    parsed: dict[str, Any],
    image_map: dict[str, tuple[str, Path]],
    warnings: list[str],
) -> Dataset:
    listings_data: list[dict[str, Any]] = parsed["listings"]
    reviews_data: list[dict[str, Any]] = parsed["reviews"]
    listing_keys = [item["external_id"] for item in listings_data]
    review_detector = get_review_detector()

    reviews_by_listing: dict[str, list[int]] = defaultdict(list)
    account_rating_history: dict[str, list[int]] = defaultdict(list)
    for idx, review in enumerate(reviews_data):
        reviews_by_listing[review["listing_external_id"]].append(idx)
        account_rating_history[review["reviewer_external_id"]].append(review["rating"])

    # ---- Module 1: image analysis -----------------------------------------
    image_analysis_by_listing: dict[str, dict[str, Any]] = {}
    resolved_images: dict[str, tuple[str, str]] = {}  # listing key -> (filename, relative path)
    missing_files: list[str] = []
    for item in listings_data:
        key = item["external_id"]
        filename = item["image_filename"]
        if not filename:
            image_analysis_by_listing[key] = unavailable_analysis("No image filename was supplied in the CSV.")
            continue
        entry = image_map.get(filename.lower())
        if entry is None:
            missing_files.append(item["external_id"])
            image_analysis_by_listing[key] = unavailable_analysis(
                f"Image file '{filename}' was not included in the upload, so the image module did not run."
            )
            continue
        saved_name, path = entry
        try:
            analysis = _cached_image_analysis(path)
            image_analysis_by_listing[key] = analysis
            if analysis.get("available"):
                resolved_images[key] = (saved_name, f"datasets/{dataset.id}/images/{saved_name}")
        except Exception as exc:  # unreadable image file
            logger.warning("Image analysis failed for %s: %s", path, exc)
            image_analysis_by_listing[key] = unavailable_analysis(
                f"Image file '{filename}' could not be read as an image, so the image module did not run."
            )
    if missing_files:
        preview = ", ".join(missing_files[:5]) + ("…" if len(missing_files) > 5 else "")
        warnings.append(
            f"{len(missing_files)} listing{'s' if len(missing_files) != 1 else ''} reference image files that were not uploaded "
            f"({preview}). Those listings were scored without the image module."
        )

    # ---- Module 2 inputs: review model + text signals ---------------------
    review_predictions: list[dict[str, Any]] = []
    behaviour_reviews: list[dict[str, Any]] = []
    for idx, review in enumerate(reviews_data):
        prediction = review_detector.predict(review["text"])
        linguistic = review_detector.linguistic_signals(review["text"], int(review["rating"]))
        review_predictions.append({"prediction": prediction, "linguistic": linguistic})
        behaviour_reviews.append(
            {
                "key": f"rv-{idx}",
                "listing_key": review["listing_external_id"],
                "reviewer_id": review["reviewer_external_id"],
                "display_name": review["reviewer_name"],
                "rating": int(review["rating"]),
                "text": review["text"],
                "timestamp": review["reviewed_at"],
                "verified_purchase": review["verified_purchase"],
            }
        )

    # ---- Module 3: behaviour + coordination -------------------------------
    behaviour = analyze_behaviour(behaviour_reviews, listing_keys)
    accounts: dict[str, dict[str, Any]] = behaviour["accounts"]
    campaigns: list[dict[str, Any]] = behaviour["campaigns"]
    behaviour_review_signals: dict[str, dict[str, Any]] = behaviour["review_signals"]

    # ---- Enrich review evidence -------------------------------------------
    enriched_reviews: list[dict[str, Any]] = []
    for idx, review in enumerate(reviews_data):
        prediction_info = review_predictions[idx]
        prediction = prediction_info["prediction"]
        probability = float(prediction["probability"])
        account = accounts[review["reviewer_external_id"]]
        b_signal = behaviour_review_signals[f"rv-{idx}"]
        signals = _enrich_review_signals(
            review=review,
            probability=probability,
            prediction=prediction,
            linguistic=prediction_info["linguistic"],
            behaviour_signal=b_signal,
            account=account,
        )
        enriched_reviews.append(
            {
                "external_id": review["external_id"],
                "reviewer_external_id": review["reviewer_external_id"],
                "reviewer_name": review["reviewer_name"],
                "rating": int(review["rating"]),
                "text": review["text"],
                "reviewed_at": review["reviewed_at"],
                "verified_purchase": review["verified_purchase"],
                "suspicion_score": round(probability, 4),
                "is_suspicious": bool(probability >= review_detector.threshold),
                "signals": signals,
                "top_tokens": prediction["top_tokens"],
                "duplicate_group": b_signal.get("duplicate_group"),
            }
        )

    suspicious_by_account = Counter(
        enriched["reviewer_external_id"] for enriched in enriched_reviews if enriched["is_suspicious"]
    )

    # ---- Module 4: Trust Intelligence Engine --------------------------------
    scored_listings: dict[str, dict[str, Any]] = {}
    for item in listings_data:
        key = item["external_id"]
        indices = reviews_by_listing.get(key, [])
        listing_reviews = [enriched_reviews[i] for i in indices]
        reviewer_ids = sorted({r["reviewer_external_id"] for r in listing_reviews})
        listing_accounts = [accounts[reviewer_id] for reviewer_id in reviewer_ids if reviewer_id in accounts]
        listing_campaigns = [campaign for campaign in campaigns if key in campaign["listing_ids"]]
        score = score_listing(
            image_analysis=image_analysis_by_listing[key],
            has_image=key in resolved_images,
            reviews=listing_reviews,
            accounts=listing_accounts,
            campaigns=listing_campaigns,
        )
        scored_listings[key] = score

    # ---- Persist campaigns, accounts, listings, reviews --------------------
    campaign_rows: dict[str, Campaign] = {}
    for campaign in campaigns:
        row = Campaign(
            dataset_id=dataset.id,
            label=campaign["label"],
            confidence=float(campaign["confidence"]),
            account_count=int(campaign["account_count"]),
            review_count=int(campaign["review_count"]),
            listing_count=int(campaign["listing_count"]),
            summary=campaign["summary"],
            account_ids=campaign["account_ids"],
            listing_ids=campaign["listing_ids"],
            evidence=campaign["evidence"],
        )
        db.add(row)
        campaign_rows[campaign["label"]] = row
    db.flush()

    for external_id, account in accounts.items():
        campaign_label = account.get("campaign_label")
        db.add(
            ReviewerProfile(
                dataset_id=dataset.id,
                external_id=external_id,
                display_name=account.get("display_name") or external_id,
                review_count=int(account["review_count"]),
                suspicious_review_count=int(suspicious_by_account.get(external_id, 0)),
                listing_count=int(account["listing_count"]),
                avg_rating=float(account["avg_rating"]),
                bot_score=float(account["bot_score"]),
                behavior_score=float(account["behavior_score"]),
                is_flagged=bool(account["is_flagged"]),
                features=account["features"],
                top_signals=account["top_signals"],
                cluster_label=campaign_label,
                campaign_id=campaign_rows[campaign_label].id if campaign_label in campaign_rows else None,
            )
        )

    listing_rows: dict[str, Listing] = {}
    for item in listings_data:
        key = item["external_id"]
        analysis = image_analysis_by_listing[key]
        resolved = resolved_images.get(key)
        score = scored_listings[key]
        row = Listing(
            dataset_id=dataset.id,
            external_id=key,
            title=item["title"],
            category=item["category"],
            price=item["price"],
            seller_id=item["seller_id"],
            image_filename=resolved[0] if resolved else (item["image_filename"] or None),
            image_path=resolved[1] if resolved else None,
            has_image=bool(resolved),
            image_analysis=analysis,
            risk_score=float(score["risk_score"]),
            risk_category=score["risk_category"],
            priority=score["priority"],
            status="open",
            summary=score["summary"],
            recommended_action=score["recommended_action"],
            reasons=score["reasons"],
            module_scores=score["module_scores"],
            confidence=float(score["evidence_confidence"]),
            review_count=int(score["review_count"]),
            flagged_review_count=int(score["flagged_review_count"]),
        )
        db.add(row)
        listing_rows[key] = row
    db.flush()

    for idx, review in enumerate(reviews_data):
        enriched = enriched_reviews[idx]
        db.add(
            Review(
                listing_id=listing_rows[review["listing_external_id"]].id,
                dataset_id=dataset.id,
                external_id=enriched["external_id"],
                reviewer_external_id=enriched["reviewer_external_id"],
                reviewer_name=enriched["reviewer_name"],
                rating=enriched["rating"],
                text=enriched["text"],
                reviewed_at=enriched["reviewed_at"],
                verified_purchase=enriched["verified_purchase"],
                suspicion_score=enriched["suspicion_score"],
                is_suspicious=enriched["is_suspicious"],
                signals=enriched["signals"],
                top_tokens=enriched["top_tokens"],
                duplicate_group=enriched["duplicate_group"],
            )
        )

    dataset.warnings = warnings
    dataset.status = "completed"
    dataset.completed_at = utcnow()
    dataset.error_message = None
    db.commit()
    db.refresh(dataset)
    logger.info(
        "Dataset %s analysed: listings=%s reviews=%s accounts=%s campaigns=%s",
        dataset.id,
        len(listings_data),
        len(reviews_data),
        len(accounts),
        len(campaigns),
    )
    return dataset


def create_dataset(
    db: Session,
    *,
    name: str,
    original_filename: str,
    csv_bytes: bytes,
    image_files: list[tuple[str, bytes]],
    user: User | None,
) -> Dataset:
    parsed = parse_marketplace_csv(csv_bytes)
    clean_name = (name or "").strip() or Path(original_filename).stem or "Untitled dataset"
    clean_name = clean_name[:200]
    dataset = Dataset(
        name=clean_name,
        original_filename=_safe_filename(original_filename) or "dataset.csv",
        status="processing",
        uploaded_by_id=user.id if user else None,
        warnings=[],
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    dataset_id = dataset.id
    dataset_dir = settings.storage_dir / "datasets" / str(dataset_id)
    image_dir = dataset_dir / "images"
    try:
        dataset_dir.mkdir(parents=True, exist_ok=True)
        (dataset_dir / "original.csv").write_bytes(csv_bytes)
        image_map, warnings = save_uploaded_images(image_dir, image_files)
        return _analyze_and_persist(db, dataset, parsed=parsed, image_map=image_map, warnings=warnings)
    except Exception as exc:
        logger.exception("Dataset %s analysis failed", dataset_id)
        db.rollback()
        failed = db.get(Dataset, dataset_id)
        if failed is not None:
            failed.status = "failed"
            failed.error_message = f"Analysis failed: {exc}"[:2000]
            failed.completed_at = utcnow()
            db.commit()
        if isinstance(exc, DatasetValidationError):
            raise
        raise AnalysisError(f"Dataset analysis failed: {exc}") from exc


def dataset_usage(db: Session, dataset_id: int) -> dict[str, Any]:
    """Aggregate counts for a dataset. Kept simple for MVP-scale datasets."""
    listings = db.query(Listing).filter(Listing.dataset_id == dataset_id).all()
    reviews = db.query(Review).filter(Review.dataset_id == dataset_id).all()
    accounts = db.query(ReviewerProfile).filter(ReviewerProfile.dataset_id == dataset_id).all()
    campaigns = db.query(Campaign).filter(Campaign.dataset_id == dataset_id).all()
    coordinated_accounts = {account for campaign in campaigns for account in campaign.account_ids}
    return {
        "listing_count": len(listings),
        "review_count": len(reviews),
        "account_count": len(accounts),
        "campaign_count": len(campaigns),
        "flagged_listing_count": sum(1 for listing in listings if listing.risk_category in {"High", "Critical"}),
        "flagged_review_count": sum(1 for review in reviews if review.is_suspicious),
        "coordinated_account_count": len(coordinated_accounts),
        "behavior_flagged_account_count": sum(1 for account in accounts if account.is_flagged),
        "image_count": sum(1 for listing in listings if listing.has_image),
        "open_investigations": sum(
            1 for listing in listings if listing.risk_category in {"High", "Critical"} and listing.status == "open"
        ),
        "escalated_count": sum(1 for listing in listings if listing.status == "escalated"),
        "cleared_count": sum(1 for listing in listings if listing.status == "cleared"),
        "reviewed_count": sum(1 for listing in listings if listing.status == "reviewed"),
    }
