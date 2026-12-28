from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..deps import get_current_user
from ..models import ActionLog, Listing, User
from ..services.queries import serialize_listing_detail

router = APIRouter(prefix="/api/listings", tags=["listings"])

ALLOWED_STATUSES = {"open": "reopened", "reviewed": "reviewed", "cleared": "cleared", "escalated": "escalated"}


class StatusUpdate(BaseModel):
    status: str
    note: str | None = Field(default=None, max_length=4000)


def _load_listing(db: Session, listing_id: int) -> Listing:
    listing = (
        db.query(Listing)
        .options(
            joinedload(Listing.reviews),
            joinedload(Listing.actions),
            joinedload(Listing.dataset),
        )
        .filter(Listing.id == listing_id)
        .execution_options(populate_existing=True)
        .first()
    )
    if listing is None:
        raise HTTPException(status_code=404, detail="Listing not found.")
    return listing


@router.get("/{listing_id}")
def get_listing(listing_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    listing = _load_listing(db, listing_id)
    return serialize_listing_detail(db, listing)


@router.patch("/{listing_id}/status")
def update_listing_status(
    listing_id: int,
    payload: StatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    status_value = payload.status.strip().lower()
    if status_value not in ALLOWED_STATUSES:
        raise HTTPException(status_code=422, detail="status must be one of: open, reviewed, cleared, escalated.")
    listing = _load_listing(db, listing_id)
    if listing.status == status_value:
        raise HTTPException(status_code=409, detail=f"This listing is already marked as '{status_value}'.")
    note = (payload.note or "").strip() or None
    if note and len(note) > 4000:
        raise HTTPException(status_code=422, detail="The note is longer than 4000 characters.")
    listing.status = status_value
    if note:
        listing.decision_note = note
    db.add(
        ActionLog(
            listing_id=listing.id,
            dataset_id=listing.dataset_id,
            user_id=user.id,
            user_name=user.name,
            action=ALLOWED_STATUSES[status_value],
            note=note,
        )
    )
    db.commit()
    db.expire_all()
    listing = _load_listing(db, listing_id)
    return serialize_listing_detail(db, listing)
