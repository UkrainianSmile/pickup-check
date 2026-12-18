from collections import Counter

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app, get_stock_client

STOCK = {"A1": (6, 2), "B2": (1, 2), "C3": (4, 1)}


def make_handler(calls: Counter):
    """Створює обробник тестових HTTP-запитів до Stock Service."""

    def handler(request: httpx.Request) -> httpx.Response:
        sku = request.url.path.rsplit("/", 1)[-1]
        calls[sku] += 1

        # Імітуємо тайм-аут Stock Service.
        if sku == "SLOW":
            raise httpx.ReadTimeout("timeout", request=request)

        # Імітуємо внутрішню помилку Stock Service.
        if sku == "FAIL":
            return httpx.Response(500)

        # Якщо товар відсутній у тестових залишках, повертаємо 404.
        if sku not in STOCK:
            return httpx.Response(404)

        # Повертаємо тестові фізичні та зарезервовані залишки.
        physical, reserved = STOCK[sku]
        return httpx.Response(200, json={"physical": physical, "reserved": reserved})

    return handler


@pytest.fixture
def calls() -> Counter:
    """Створює лічильник HTTP-запитів, окремий для кожного тесту."""
    return Counter()


@pytest.fixture
def client(calls: Counter):
    """Створює тестовий HTTP-клієнт FastAPI."""

    async def override():
        async with httpx.AsyncClient(
                base_url="http://stock-service", transport=httpx.MockTransport(make_handler(calls))
        ) as c:
            yield c

    # Підміняємо реальну залежність HTTP-клієнта тестовою.
    app.dependency_overrides[get_stock_client] = override

    yield TestClient(app)

    # Очищаємо перевизначення після завершення тесту.
    app.dependency_overrides.clear()


def post(client: TestClient, items: list[dict]):
    """Надсилає тестовий POST-запит на перевірку кошика."""
    return client.post("/pickup/check", json={"items": items})


def test_duplicates_are_merged(client, calls):
    """Перевіряє об'єднання повторюваних SKU."""

    resp = post(client, [{"sku": "A1", "quantity": 2}, {"sku": "A1", "quantity": 2}])

    assert resp.status_code == 200
    assert resp.json() == {
        "can_pickup": False,
        "items": [{"sku": "A1", "quantity": 4, "available": 3, "status": "insufficient"}],
    }

    # Переконуємося, що для повторюваного SKU був лише один запит.
    assert calls["A1"] == 1


def test_partial_failure(client):
    """
    Перевіряє ситуацію, коли один запит завершується помилкою,
    але інший товар успішно перевіряється.
    """

    resp = post(client, [{"sku": "SLOW", "quantity": 1}, {"sku": "A1", "quantity": 3}])

    assert resp.status_code == 200

    body = resp.json()

    # Помилка одного товару не повинна переривати перевірку інших.
    assert [i["status"] for i in body["items"]] == ["unavailable", "ok"]
    assert body["can_pickup"] is False


def test_order_of_first_appearance(client):
    """
    Перевіряє, що результати повертаються в порядку
    першої появи SKU у вхідному запиті.
    """
    resp = post(
        client,
        [
            {"sku": "C3", "quantity": 1},
            {"sku": "A1", "quantity": 1},
            {"sku": "C3", "quantity": 1}
        ],
    )
    assert [i["sku"] for i in resp.json()["items"]] == ["C3", "A1"]


def test_all_ok(client):
    """Перевіряє, що самовивіз дозволений, якщо всі товари доступні."""
    resp = post(client, [{"sku": "A1", "quantity": 3}, {"sku": "C3", "quantity": 2}])
    assert resp.json()["can_pickup"] is True


def test_not_found_and_zero_available(client):
    """
    Перевіряє два випадки:
    - доступний залишок дорівнює нулю;
    - Stock Service повертає 404 для невідомого SKU.
    """

    resp = post(client, [
        {"sku": "B2", "quantity": 1},
        {"sku": "ZZ9", "quantity": 1}
    ])

    items = resp.json()["items"]

    # Після врахування резерву та однієї одиниці залишок не може бути від'ємним.
    assert items[0] == {
        "sku": "B2",
        "quantity": 1,
        "available": 0,
        "status": "insufficient"
    }

    # Для відсутнього товару доступний залишок невідомий.
    assert items[1] == {
        "sku": "ZZ9",
        "quantity": 1,
        "available": None,
        "status": "not_found"
    }


def test_all_unavailable_gives_503(client):
    """
    Перевіряє, що endpoint повертає HTTP 503,
    якщо всі запити до Stock Service завершилися помилкою доступності.
    """
    resp = post(client, [{"sku": "SLOW", "quantity": 1}, {"sku": "FAIL", "quantity": 1}])
    assert resp.status_code == 503


@pytest.mark.parametrize(
    "items",
    [
        [],  # Порожній кошик.
        [{"sku": "a1", "quantity": 1}],  # SKU містить малу літеру.
        [{"sku": "", "quantity": 1}],  # Порожній SKU.
        [{"sku": "A1", "quantity": 0}],  # Кількість не може дорівнювати нулю.
        [{"sku": "A1", "quantity": 1.5}],  # Кількість повинна бути цілим числом.
        [{"sku": "A1", "quantity": 1}] * 11,  # Більше 10 позицій у кошику.
    ],
)
def test_validation_returns_422_without_stock_calls(client, calls, items):
    """
    Перевіряє валідацію вхідних даних.

    Для некоректного запиту FastAPI повинен повернути 422,
    не надсилаючи жодного запиту до Stock Service.
    """
    resp = post(client, items)
    assert resp.status_code == 422

    # Переконуємося, що Stock Service взагалі не викликався.
    assert not calls