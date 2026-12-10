# FinForecast — контракт данных v0.1

Согласовано между Мной (Владимир) (data + GUI) и Амидом (analytics + currency).

## Transaction (транзакция)
- `id`: integer
- `user_id`: integer
- `category_id`: integer
- `operation_type`: `"expense"` | `"income"`
- `amount_minor`: integer > 0, минимальные единицы валюты (12345 = 123.45)
- `currency`: string, ISO 4217, 3 символа (`RUB`, `USD`, `EUR`)
- `occurred_on`: string `YYYY-MM-DD`
- `comment`: string | null
- `created_at`: string, datetime

## Category (категория)
- `id`: integer
- `user_id`: integer
- `name`: string
- `operation_type`: `"expense"` | `"income"`

## ExchangeRate (курс валют)
- `rate_date`: string `YYYY-MM-DD`
- `base_currency`: string, 3 символа
- `quote_currency`: string, 3 символа
- `rate`: decimal > 0
- `fetched_at`: string, datetime

## Договорённости
- Все суммы пишутся в `amount_minor` (целое), на форме делим на 100.
- Все даты — ISO-строки.
- Удаление категории с транзакциями запрещено (RESTRICT).
- Правило «`user_id` транзакции = `user_id` категории» и «`operation_type` совпадает» проверяет `repository.py`.
- `PRAGMA foreign_keys = ON` при каждом подключении к БД.

## Ветки
- `feature/database`, `feature/currency`, `feature/analytics`, `feature/ui-forms`, `feature/charts`, `feature/integration`.
- Прямых коммитов в `main` нет. Только PR + review + зелёные тесты.
