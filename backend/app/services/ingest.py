"""CSV validation and normalisation for marketplace datasets."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config import settings

REQUIRED_COLUMNS = [
    "listing_id",
    "product_title",
    "image_file",
    "review_id",
    "reviewer_id",
    "rating",
    "review_text",
    "review_timestamp",
]
OPTIONAL_COLUMNS = ["category", "price", "seller_id", "reviewer_name", "verified_purchase"]
ALL_COLUMNS = REQUIRED_COLUMNS + OPTIONAL_COLUMNS
MAX_REPORTED_ERRORS = 12


class DatasetValidationError(ValueError):
    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__(" ".join(errors))


def _parse_timestamp(raw: str) -> datetime:
    value = raw.strip()
    if value.endswith("Z") or value.endswith("z"):
        value = value[:-1] + "+00:00"
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _parse_bool(raw: str) -> bool | None:
    value = raw.strip().lower()
    if value in {"", "unknown", "n/a", "na", "null", "none"}:
        return None
    if value in {"yes", "y", "true", "1"}:
        return True
    if value in {"no", "n", "false", "0"}:
        return False
    raise ValueError("must be yes/no, true/false or blank")


def parse_marketplace_csv(content: bytes) -> dict[str, Any]:
    """Validate and parse a CSV into listing and review dictionaries.

    Raises DatasetValidationError with user-facing messages on invalid input.
    Rows may describe a listing without reviews by leaving all review fields blank.
    """
    if not content:
        raise DatasetValidationError(["The CSV file is empty."])
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise DatasetValidationError([f"The CSV file is larger than {settings.max_upload_mb} MB."])
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise DatasetValidationError(["The CSV must be UTF-8 encoded text."])

    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise DatasetValidationError(["The CSV has no header row."])
    fieldnames = [(name or "").strip().lower() for name in reader.fieldnames]
    missing = [column for column in REQUIRED_COLUMNS if column not in fieldnames]
    if missing:
        raise DatasetValidationError([f"Missing required column{'s' if len(missing) != 1 else ''}: {', '.join(missing)}."])
    duplicate_headers = sorted({name for name in fieldnames if fieldnames.count(name) > 1 and name})
    if duplicate_headers:
        raise DatasetValidationError([f"Duplicate column names: {', '.join(duplicate_headers)}."])

    errors: list[str] = []
    listings: dict[str, dict[str, Any]] = {}
    reviews: list[dict[str, Any]] = []
    review_ids: set[str] = set()
    rows_seen = 0

    for row_number, raw_row in enumerate(reader, start=2):
        if len(errors) >= MAX_REPORTED_ERRORS:
            break
        row = {(key or "").strip().lower(): (value if value is not None else "") for key, value in raw_row.items() if key is not None}
        values = [str(v).strip() for v in row.values()]
        if not any(values):
            continue
        rows_seen += 1
        if rows_seen > settings.max_reviews_per_dataset * 2:
            errors.append(f"Too many rows. The MVP limit is {settings.max_reviews_per_dataset} reviews per dataset.")
            break

        listing_id = row.get("listing_id", "").strip()
        if not listing_id:
            errors.append(f"Row {row_number}: listing_id is required.")
            continue
        title = row.get("product_title", "").strip()
        image_file_raw = row.get("image_file", "").strip()
        image_file = Path(image_file_raw.replace("\\", "/")).name if image_file_raw else ""
        category = row.get("category", "").strip() or "Uncategorised"
        seller_id = row.get("seller_id", "").strip() or "Unknown"
        price_raw = row.get("price", "").strip()

        price: float | None = None
        if price_raw:
            try:
                price = float(price_raw.replace("$", "").replace(",", ""))
                if price < 0:
                    raise ValueError
            except ValueError:
                errors.append(f"Row {row_number}: price must be a non-negative number (got '{price_raw}').")
                continue

        listing = listings.get(listing_id)
        if listing is None:
            if not title:
                errors.append(f"Row {row_number}: product_title is required for a new listing.")
                continue
            if len(listings) >= settings.max_listings_per_dataset:
                errors.append(f"Too many listings. The MVP limit is {settings.max_listings_per_dataset} listings per dataset.")
                break
            listing = {
                "external_id": listing_id,
                "title": title,
                "category": category,
                "price": price,
                "seller_id": seller_id,
                "image_filename": image_file,
            }
            listings[listing_id] = listing
        else:
            if title and title != listing["title"]:
                errors.append(f"Row {row_number}: listing_id '{listing_id}' has a different product_title than its first row.")
                continue
            if image_file and listing["image_filename"] and image_file != listing["image_filename"]:
                errors.append(f"Row {row_number}: listing_id '{listing_id}' has a different image_file than its first row.")
                continue
            if image_file and not listing["image_filename"]:
                listing["image_filename"] = image_file
            if listing["price"] is None and price is not None:
                listing["price"] = price

        review_fields = {
            "review_id": row.get("review_id", "").strip(),
            "reviewer_id": row.get("reviewer_id", "").strip(),
            "rating": row.get("rating", "").strip(),
            "review_text": row.get("review_text", "").strip(),
            "review_timestamp": row.get("review_timestamp", "").strip(),
        }
        if not any(review_fields.values()):
            continue  # listing-only row

        row_errors: list[str] = []
        for name in ("review_id", "reviewer_id", "review_text", "review_timestamp"):
            if not review_fields[name]:
                row_errors.append(f"Row {row_number}: {name} is required when a review is present.")
        if not review_fields["rating"]:
            row_errors.append(f"Row {row_number}: rating is required when a review is present.")
        rating_value: int | None = None
        if review_fields["rating"]:
            try:
                numeric = float(review_fields["rating"])
                if not numeric.is_integer() or not 1 <= numeric <= 5:
                    raise ValueError
                rating_value = int(numeric)
            except ValueError:
                row_errors.append(f"Row {row_number}: rating must be a whole number from 1 to 5 (got '{review_fields['rating']}').")
        reviewed_at: datetime | None = None
        if review_fields["review_timestamp"]:
            try:
                reviewed_at = _parse_timestamp(review_fields["review_timestamp"])
            except ValueError:
                row_errors.append(f"Row {row_number}: review_timestamp must be ISO 8601, for example 2026-11-04T14:30:00Z.")
        verified: bool | None = None
        verified_raw = row.get("verified_purchase", "")
        try:
            verified = _parse_bool(verified_raw)
        except ValueError:
            row_errors.append(f"Row {row_number}: verified_purchase {('must be yes/no, true/false or blank')}.")
        if row_errors:
            errors.extend(row_errors)
            continue

        if review_fields["review_id"] in review_ids:
            errors.append(f"Row {row_number}: duplicate review_id '{review_fields['review_id']}'.")
            continue
        if len(reviews) >= settings.max_reviews_per_dataset:
            errors.append(f"Too many reviews. The MVP limit is {settings.max_reviews_per_dataset} reviews per dataset.")
            break
        if len(review_fields["review_text"]) > 8000:
            errors.append(f"Row {row_number}: review_text is longer than 8000 characters.")
            continue

        review_ids.add(review_fields["review_id"])
        reviews.append(
            {
                "external_id": review_fields["review_id"],
                "listing_external_id": listing_id,
                "reviewer_external_id": review_fields["reviewer_id"],
                "reviewer_name": row.get("reviewer_name", "").strip() or review_fields["reviewer_id"],
                "rating": rating_value,
                "text": review_fields["review_text"],
                "reviewed_at": reviewed_at,
                "verified_purchase": verified,
            }
        )

    if not errors and rows_seen == 0:
        errors.append("The CSV has a header but no data rows.")
    if not errors and not listings:
        errors.append("No valid listings were found in the CSV. Check listing_id and product_title.")
    if errors:
        raise DatasetValidationError(errors[:MAX_REPORTED_ERRORS])

    ordered_listings = list(listings.values())
    if not reviews_all_belong(ordered_listings, reviews):
        raise DatasetValidationError(["Review references a listing that was not parsed."])
    return {"listings": ordered_listings, "reviews": reviews}


def reviews_all_belong(listings: list[dict[str, Any]], reviews: list[dict[str, Any]]) -> bool:
    known = {listing["external_id"] for listing in listings}
    return all(review["listing_external_id"] in known for review in reviews)
