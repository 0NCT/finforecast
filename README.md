# FinForecast

Приложение для учёта личных финансов: хранит доходы и расходы, считает аналитику и пересчитывает суммы по курсам ЦБ РФ.

## Возможности

- Учёт транзакций (доходы и расходы) с категориями.
- Аналитика по транзакциям: итоги, баланс, расходы по категориям (модуль `core/analytics.py`).
- Курсы валют ЦБ РФ (RUB, USD, EUR) с запасным источником и кэшем на случай отсутствия сети (модуль `core/currency.py`).
- Хранение данных в базе (в разработке).
- Графический интерфейс и графики (в разработке).

## Требования

- Python 3.10 или новее
- Git
- Библиотека `aiohttp`

## Установка

```bat
git clone <адрес-репозитория>
cd finforecast
python -m venv .venv
.venv\Scripts\activate
python -m pip install aiohttp
```

На macOS и Linux вместо `.venv\Scripts\activate` используйте `source .venv/bin/activate`.

## Запуск тестов

```bat
python -m unittest -v
```

Тесты курсов валют работают без интернета: сетевые ответы в них подменены.

## Проверка курсов валют

```bat
python -c "import asyncio; from core.currency import get_rates; r = asyncio.run(get_rates()); print(r.source, r.rate_date, r.rates)"
```

Источники по порядку:

1. JSON-зеркало `cbr-xml-daily.ru`.
2. Официальный XML ЦБ РФ.
3. Локальный кэш `~/.finforecast/rates.json`. Результат из кэша помечается `stale=True`.

Если недоступно всё сразу, выбрасывается `RatesError`.

## Структура проекта

```text
finforecast/
├── core/
│   ├── models.py       # модель транзакции
│   ├── analytics.py    # расчёты по транзакциям
│   └── currency.py     # курсы валют и конвертация
├── tests/
│   ├── test_analytics.py
│   └── test_currency.py
└── README.md
```

## Работа с Git

Команда работает через feature-ветки и pull request. Прямые коммиты в `main` не делаются.

1. Обновить `main`: `git switch main`, затем `git pull --ff-only`.
2. Создать ветку: `git switch -c feature/<название>`.
3. Сделать коммиты и отправить ветку: `git push -u origin feature/<название>`.
4. Открыть pull request в `main` и получить approve от второго участника.
5. После слияния удалить ветку.

Формат сообщений коммитов: `feat:` (новая функция), `fix:` (исправление), `docs:` (документация), `test:` (тесты), `chore:` (прочее).

## Команда

- Амид: аналитика, курсы валют, документация.
- Владимир: база данных, формы интерфейса, графики.