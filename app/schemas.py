from pydantic import BaseModel, Field


class Item(BaseModel):
    sku: str = Field(min_length=1, pattern=r"^[A-Z0-9]+$")
    quantity: int = Field(gt=0)


class PickupRequest(BaseModel):
    items: list[Item] = Field(min_length=1, max_length=10)

