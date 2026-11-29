"""Market, Market Ürünleri ve Ortalama Malzeme Fiyatı Modelleri (Ahmet Yiğit Günay)"""
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Market(Base):
    __tablename__ = "markets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    base_url: Mapped[str] = mapped_column(String(300), nullable=False)
    logo_badge: Mapped[str] = mapped_column(String(24), default="🛒", nullable=False)

    products: Mapped[List["MarketProduct"]] = relationship(
        "MarketProduct", back_populates="market", cascade="all, delete-orphan"
    )


class MarketProduct(Base):
    __tablename__ = "market_products"
    __table_args__ = (
        Index("ix_market_products_ingredient_scraped", "ingredient_id", "scraped_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("markets.id", ondelete="CASCADE"), nullable=False)
    ingredient_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("ingredients.id", ondelete="SET NULL"), nullable=True
    )
    raw_name: Mapped[str] = mapped_column(String(250), nullable=False, index=True)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    unit_size: Mapped[str] = mapped_column(String(60), nullable=False)
    normalized_unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    normalized_unit: Mapped[str] = mapped_column(String(20), nullable=False, default="kg")
    match_confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    scraped_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    market: Mapped["Market"] = relationship("Market", back_populates="products")
    ingredient: Mapped[Optional["Ingredient"]] = relationship("Ingredient", back_populates="market_products")


class IngredientPrice(Base):
    __tablename__ = "ingredient_prices"

    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"), primary_key=True
    )
    avg_unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    min_unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    max_unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False, default="kg")
    sample_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    ingredient: Mapped["Ingredient"] = relationship("Ingredient", back_populates="price_info")
