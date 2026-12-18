# Pickup check

FastAPI-сервіс `POST /pickup/check`: перевіряє, чи можна забрати весь кошик в одному магазині.
Залишки беруться із зовнішнього сервісу `GET /stock/{sku}` (`stock.py`, без змін).

## Запуск
```bash
docker compose up --build
```

API: http://localhost:8000 (документація: http://localhost:8000/docs, http://localhost:8000/redoc).
Сервіс залишків працює у внутрішній мережі compose за адресою `http://stock-sevice:8000`,
API читає її зі змінної середовища `STOCK_URL`.

## Тести
```bash
pip install -r requirements-dev.txt
pytest
```

Сервіс залишків у тестах підміняється через `httpx.MockTransport`.

## Приклад запиту

```bash
curl -X POST http://localhost:8000/pickup/check \
  -H "Content-Type: application/json" \
  -d '{"items":[{"sku":"A1","quantity":2},{"sku":"C3","quantity":1},{"sku":"A1","quantity":2}]}'
```

Очікувана відповідь:

```json
{"can_pickup": false, "items": [
  {"sku": "A1", "quantity": 4, "available": 3, "status": "insufficient"},
  {"sku": "C3", "quantity": 1, "available": 2, "status": "ok"}
]}
```

## Правила
- `available = max(0, physical - reserved - 1)`
- Дублікати sku об'єднуються, порядок за першою появою; на кожен унікальний sku один запит, усі запити одночасно, тайм-аут 1 с.
- Некоректні дані: 422. Усі позиції `unavailable`: 503.
Ти — senior Python-розробник. Напиши pytest-тести для FastAPI-сервісу самовивозу.


