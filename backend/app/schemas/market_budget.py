"""Market ve Bütçe Tahmini Pydantic Şemaları (Ahmet Yiğit Günay)"""
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class MarketOfferOut(BaseModel):
    id: int
    market_name: str
    market_badge: str
    raw_name: str
    package_price: float
    unit_size: str
    normalized_unit_price: float
    normalized_unit: str
    match_confidence: float
    scraped_at: datetime


class IngredientPriceOut(BaseModel):
    ingredient_id: int
    ingredient_name: str
    canonical: str
    category: str
    unit: str
    avg_unit_price: float
    min_unit_price: float
    max_unit_price: float
    sample_count: int
    updated_at: datetime
    offers: List[MarketOfferOut] = Field(default_factory=list)


class MarketSearchResponse(BaseModel):
    query: str
    total_count: int
    items: List[IngredientPriceOut]


class BudgetItemRequest(BaseModel):
    ingredient_id: Optional[int] = None
    ingredient_name: Optional[str] = None
    quantity: float = Field(default=1.0, gt=0)
    unit: str = "adet"


class BudgetEstimateRequest(BaseModel):
    items: List[BudgetItemRequest]
    budget_tl: Optional[float] = Field(default=None, ge=0)


class BudgetLineOut(BaseModel):
    ingredient_id: int
    ingredient_name: str
    requested_quantity: float
    requested_unit: str
    normalized_quantity: float
    standard_unit: str
    avg_unit_price: float
    estimated_cost_tl: float
    cheapest_market: Optional[str] = None
    cheapest_package_name: Optional[str] = None
    cheapest_package_price: Optional[float] = None


class BudgetEstimateResponse(BaseModel):
    lines: List[BudgetLineOut]
    total_estimated_cost_tl: float
    package_purchase_total_tl: float
    budget_tl: Optional[float] = None
    within_budget: bool
    remaining_budget_tl: Optional[float] = None
