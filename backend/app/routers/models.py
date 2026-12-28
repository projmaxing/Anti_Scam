from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from ..config import settings
from ..deps import get_current_user
from ..ml.bot_detector import _config as behaviour_config
from ..ml.risk_engine import engine_metadata
from ..ml.train_review_model import ARTIFACT_DIR as REVIEW_ARTIFACT_DIR
from ..models import User

router = APIRouter(prefix="/api/models", tags=["models"])
IMAGE_META_PATH = Path(__file__).resolve().parents[1] / "ml" / "artifacts" / "image_model_meta.json"


@router.get("")
def model_cards(user: User = Depends(get_current_user)) -> dict:
    review_meta_path = REVIEW_ARTIFACT_DIR / "review_model_meta.json"
    if not review_meta_path.exists() or not IMAGE_META_PATH.exists():
        raise HTTPException(status_code=503, detail="Model metadata is missing. Train the models before starting TrustLens.")
    return {
        "image": json.loads(IMAGE_META_PATH.read_text(encoding="utf-8")),
        "review": json.loads(review_meta_path.read_text(encoding="utf-8")),
        "behavior": behaviour_config(),
        "engine": engine_metadata(),
        "limits": {
            "max_upload_mb": settings.max_upload_mb,
            "max_image_mb": settings.max_image_mb,
            "max_reviews_per_dataset": settings.max_reviews_per_dataset,
            "max_listings_per_dataset": settings.max_listings_per_dataset,
        },
    }
