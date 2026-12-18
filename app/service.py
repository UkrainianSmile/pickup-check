import asyncio

import httpx

from app.schemas import Item, ItemResult


def merge_same_item(items: list[Item]) -> dict[str, int]:
    """Об'єднує товари з однаковим SKU, зберігаючи порядок першої появи."""

    totals: dict[str, int] = {}
    for item in items:
        totals[item.sku] = totals.get(item.sku, 0) + item.quantity
    return totals


async def fetch_one(client: httpx.AsyncClient, sku: str, quantity: int) -> ItemResult:
    """Отримує залишок одного товару зі Stock Service та визначає його статус."""

    # Допоміжна функція для формування однакового результату перевірки.
    def result(status: str, available: int | None = None) -> ItemResult:
        return ItemResult(sku=sku, quantity=quantity, available=available, status=status)

    try:
        resp = await client.get(f"/stock/{sku}")
    except httpx.HTTPError:
        return result("unavailable")

    if resp.status_code == 404:
        return result("not_found")
    if resp.status_code != 200:
        return result("unavailable")

    try:
        payload = resp.json()
        physical, reserved = payload["physical"], payload["reserved"]
        available = max(0, physical - reserved - 1)
    except (ValueError, KeyError, TypeError):
        return result("unavailable")

    return result("ok" if available >= quantity else "insufficient", available)


async def check_items_availability(client: httpx.AsyncClient, items: list[Item]) -> list[ItemResult]:
    """Об'єднує однакові товари за SKU та перевіряє їхню доступність на складі."""

    totals = merge_same_item(items)
    return list(
        await asyncio.gather(*(fetch_one(client, sku, qty) for sku, qty in totals.items()))
    )
