from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from .config import settings
from .models import Dataset, User
from .security import hash_password
from .services.analysis import create_dataset

logger = logging.getLogger(__name__)


def ensure_admin(db: Session) -> User:
    email = settings.admin_email.strip().lower()
    admin = db.query(User).filter(User.email == email).first()
    if admin is None:
        admin = User(
            email=email,
            name=settings.admin_name,
            role="Trust & Safety Lead",
            password_hash=hash_password(settings.admin_password),
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        logger.info("Created default admin user %s", email)
    return admin


def seed_sample_dataset(db: Session, admin: User) -> Dataset | None:
    if db.query(Dataset).count() > 0:
        return None
    csv_path = settings.sample_data_dir / "marketplace_sample.csv"
    images_dir = settings.sample_data_dir / "images"
    if not csv_path.exists():
        logger.warning("Sample dataset CSV not found at %s; skipping demo seed.", csv_path)
        return None
    image_files: list[tuple[str, bytes]] = []
    if images_dir.exists():
        for path in sorted(images_dir.iterdir()):
            if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
                image_files.append((path.name, path.read_bytes()))
    try:
        dataset = create_dataset(
            db,
            name="Harbor Marketplace · November cohort",
            original_filename=csv_path.name,
            csv_bytes=csv_path.read_bytes(),
            image_files=image_files,
            user=admin,
        )
        logger.info("Seeded sample dataset %s with %s images", dataset.id, len(image_files))
        return dataset
    except Exception:
        logger.exception("Could not seed the sample dataset")
        return None
