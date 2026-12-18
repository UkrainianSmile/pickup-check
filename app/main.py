import os
from collections.abc import AsyncIterator

import httpx
from fastapi import Depends, FastAPI, HTTPException

from app.schemas import PickupRequest, PickupResponse
from app.service import check_items_availability

app = FastAPI(title="Pickup check")


async def get_stock_client() -> AsyncIterator[httpx.AsyncClient]:
    """Створює HTTP-клієнт для взаємодії зі Stock Service."""

    async with httpx.AsyncClient(base_url=os.environ["STOCK_URL"], timeout=1.0) as client:
        yield client


@app.post("/pickup/check", response_model=PickupResponse)
async def pickup_check(
    body: PickupRequest,
    client: httpx.AsyncClient = Depends(get_stock_client),
) -> PickupResponse:
    results = await check_items_availability(client, body.items)

    if all(r.status == "unavailable" for r in results):
        raise HTTPException(status_code=503, detail="Stock сервіс недоступний")

    return PickupResponse(
        can_pickup=all(r.status == "ok" for r in results),
        items=results,
    )
