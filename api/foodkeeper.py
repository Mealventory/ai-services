from datetime import date
from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from services.foodkeeper_engine import estimate_expiry
from services.storage_tips import get_storage_tips


router = APIRouter()


class FoodKeeperRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=200)
    storage_zone: Literal["pantry", "fridge", "freezer"]
    purchase_date: date | None = None


class StorageTip(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    advice_type: Literal["storage_quality"] = "storage_quality"
    storage_zone: Literal["pantry", "fridge", "freezer"]
    tip: str = Field(min_length=1, max_length=240)
    caveat: str | None = Field(default=None, max_length=240)
    source_name: str = Field(min_length=1, max_length=120)
    source_url: HttpUrl
    last_reviewed: date


class StorageTipsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    catalogue_version: str
    matched_food: str | None
    tips: list[StorageTip] = Field(max_length=2)


@router.post("/predict-expiry")
def predict_foodkeeper_expiry(request: FoodKeeperRequest):
    result = estimate_expiry(request.name, request.storage_zone, request.purchase_date)
    return result or {"matched": False}


@router.get("/storage-tips", response_model=StorageTipsResponse)
def get_food_storage_tips(name: str = Query(min_length=1, max_length=200)):
    """Return up to two recent, cited storage-quality tips for an exact food alias."""
    return get_storage_tips(name.strip())
