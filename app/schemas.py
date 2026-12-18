from typing import Literal

from pydantic import BaseModel, Field


class Item(BaseModel):
    sku: str = Field(min_length=1, pattern=r"^[A-Z0-9]+$")
    quantity: int = Field(gt=0)


class PickupRequest(BaseModel):
    items: list[Item] = Field(min_length=1, max_length=10)


class ItemResult(BaseModel):
    sku: str
    quantity: int
    available: int | None
    status: Literal["ok", "insufficient", "not_found", "unavailable"]


class PickupResponse(BaseModel):
    can_pickup: bool
    items: list[ItemResult]
