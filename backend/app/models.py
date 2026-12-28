from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(40), default="Trust & Safety Analyst")
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    original_filename: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(30), default="processing", index=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    uploaded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    uploaded_by = relationship("User")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    listings = relationship("Listing", back_populates="dataset", cascade="all, delete-orphan")
    reviews = relationship("Review", back_populates="dataset", cascade="all, delete-orphan")
    accounts = relationship("ReviewerProfile", back_populates="dataset", cascade="all, delete-orphan")
    campaigns = relationship("Campaign", back_populates="dataset", cascade="all, delete-orphan")
    actions = relationship("ActionLog", back_populates="dataset", cascade="all, delete-orphan")


class Listing(Base):
    __tablename__ = "listings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    external_id: Mapped[str] = mapped_column(String(120), index=True)
    title: Mapped[str] = mapped_column(String(500))
    category: Mapped[str] = mapped_column(String(120), default="Uncategorised")
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    seller_id: Mapped[str] = mapped_column(String(120), default="Unknown")
    image_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    image_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    has_image: Mapped[bool] = mapped_column(Boolean, default=False)
    image_analysis: Mapped[dict] = mapped_column(JSON, default=dict)

    risk_score: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    risk_category: Mapped[str] = mapped_column(String(20), default="Low", index=True)
    priority: Mapped[str] = mapped_column(String(10), default="P4")
    status: Mapped[str] = mapped_column(String(20), default="open", index=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str] = mapped_column(Text, default="")
    recommended_action: Mapped[str] = mapped_column(Text, default="")
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    module_scores: Mapped[dict] = mapped_column(JSON, default=dict)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    review_count: Mapped[int] = mapped_column(Integer, default=0)
    flagged_review_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    dataset = relationship("Dataset", back_populates="listings")
    reviews = relationship("Review", back_populates="listing", cascade="all, delete-orphan", order_by="Review.suspicion_score.desc()")
    actions = relationship("ActionLog", back_populates="listing", cascade="all, delete-orphan", order_by="ActionLog.created_at.desc()")


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    external_id: Mapped[str] = mapped_column(String(120), index=True)
    reviewer_external_id: Mapped[str] = mapped_column(String(120), index=True)
    reviewer_name: Mapped[str] = mapped_column(String(160), default="")
    rating: Mapped[int] = mapped_column(Integer, default=0)
    text: Mapped[str] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_purchase: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    suspicion_score: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    is_suspicious: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    signals: Mapped[list] = mapped_column(JSON, default=list)
    top_tokens: Mapped[list] = mapped_column(JSON, default=list)
    duplicate_group: Mapped[str | None] = mapped_column(String(30), nullable=True)

    listing = relationship("Listing", back_populates="reviews")
    dataset = relationship("Dataset", back_populates="reviews")


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(30))
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    account_count: Mapped[int] = mapped_column(Integer, default=0)
    review_count: Mapped[int] = mapped_column(Integer, default=0)
    listing_count: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[str] = mapped_column(Text, default="")
    account_ids: Mapped[list] = mapped_column(JSON, default=list)
    listing_ids: Mapped[list] = mapped_column(JSON, default=list)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    dataset = relationship("Dataset", back_populates="campaigns")
    accounts = relationship("ReviewerProfile", back_populates="campaign")


class ReviewerProfile(Base):
    __tablename__ = "reviewer_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    external_id: Mapped[str] = mapped_column(String(120), index=True)
    display_name: Mapped[str] = mapped_column(String(160), default="")
    review_count: Mapped[int] = mapped_column(Integer, default=0)
    suspicious_review_count: Mapped[int] = mapped_column(Integer, default=0)
    listing_count: Mapped[int] = mapped_column(Integer, default=0)
    avg_rating: Mapped[float] = mapped_column(Float, default=0.0)
    bot_score: Mapped[float] = mapped_column(Float, default=0.0)
    behavior_score: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    is_flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    features: Mapped[dict] = mapped_column(JSON, default=dict)
    top_signals: Mapped[list] = mapped_column(JSON, default=list)
    cluster_label: Mapped[str | None] = mapped_column(String(30), nullable=True)
    campaign_id: Mapped[int | None] = mapped_column(ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True)

    dataset = relationship("Dataset", back_populates="accounts")
    campaign = relationship("Campaign", back_populates="accounts")


class ActionLog(Base):
    __tablename__ = "action_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    user_name: Mapped[str] = mapped_column(String(120), default="System")
    action: Mapped[str] = mapped_column(String(30))
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    listing = relationship("Listing", back_populates="actions")
    dataset = relationship("Dataset", back_populates="actions")
