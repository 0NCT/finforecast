"""Курсы валют ЦБ РФ: асинхронная загрузка, разбор, кэш и конвертация."""
import asyncio
import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

JSON_URL = "https://www.cbr-xml-daily.ru/daily_json.js"
XML_URL = "https://www.cbr.ru/scripts/XML_daily.asp"
CACHE_PATH = Path.home() / ".finforecast" / "rates.json"
SUPPORTED = ("RUB", "USD", "EUR")


class RatesError(Exception):
    """Не удалось получить или разобрать курсы."""


@dataclass
class RatesResult:
    rates: dict          # сколько рублей стоит 1 единица валюты
    rate_date: date
    source: str          # json, xml или cache
    stale: bool = False  # True, если курс взят из кэша после ошибки сети


def _to_rate(value, nominal):
    try:
        rate = Decimal(str(value).replace(",", ".")) / Decimal(str(nominal))
    except (InvalidOperation, ZeroDivisionError) as exc:
        raise RatesError("Некорректное значение курса") from exc
    if rate <= 0:
        raise RatesError("Курс должен быть положительным")
    return rate


def _finish(rates, rate_date, source):
    missing = [c for c in SUPPORTED if c != "RUB" and c not in rates]
    if missing:
        raise RatesError(f"В ответе нет валют: {', '.join(missing)}")
    rates = {c: rates[c] for c in SUPPORTED if c != "RUB"}
    rates["RUB"] = Decimal("1")
    return RatesResult(rates, rate_date, source)


def parse_json(text):
    try:
        data = json.loads(text)
        rate_date = datetime.fromisoformat(data["Date"]).date()
        rates = {code: _to_rate(item["Value"], item["Nominal"])
                 for code, item in data["Valute"].items() if code in SUPPORTED}
    except RatesError:
        raise
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise RatesError("Не удалось разобрать JSON ответа") from exc
    return _finish(rates, rate_date, "json")


def parse_xml(content):
    """content: bytes, чтобы ElementTree учёл кодировку windows-1251 из заголовка XML."""
    try:
        root = ET.fromstring(content)
        rate_date = datetime.strptime(root.attrib["Date"], "%d.%m.%Y").date()
        rates = {}
        for item in root.findall("Valute"):
            code = item.findtext("CharCode")
            if code in SUPPORTED:
                rates[code] = _to_rate(item.findtext("Value"), item.findtext("Nominal"))
    except RatesError:
        raise
    except (ET.ParseError, KeyError, ValueError, TypeError) as exc:
        raise RatesError("Не удалось разобрать XML ответа") from exc
    return _finish(rates, rate_date, "xml")


def save_cache(result, path=CACHE_PATH):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"date": result.rate_date.isoformat(),
               "rates": {k: str(v) for k, v in result.rates.items()}}
    path.write_text(json.dumps(payload), encoding="utf-8")


def load_cache(path=CACHE_PATH):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        rates = {k: Decimal(v) for k, v in data["rates"].items()}
        return RatesResult(rates, date.fromisoformat(data["date"]), "cache", stale=True)
    except (OSError, ValueError, KeyError, TypeError, InvalidOperation):
        return None


async def fetch_bytes(url, timeout=10):
    """Реальный асинхронный HTTP-запрос. aiohttp импортируется здесь, чтобы тесты шли без сети."""
    import aiohttp
    client_timeout = aiohttp.ClientTimeout(total=timeout)
    async with aiohttp.ClientSession(timeout=client_timeout) as session:
        async with session.get(url) as response:
            response.raise_for_status()
            return await response.read()


async def get_rates(fetch=fetch_bytes, cache_path=CACHE_PATH):
    """Порядок: JSON-зеркало, затем официальный XML, затем кэш. Падает, только если нет вообще ничего."""
    errors = []
    for url, parser in ((JSON_URL, lambda raw: parse_json(raw.decode("utf-8"))),
                        (XML_URL, parse_xml)):
        try:
            result = parser(await fetch(url))
            save_cache(result, cache_path)
            return result
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            errors.append(f"{url}: {exc}")
    cached = load_cache(cache_path)
    if cached:
        return cached
    raise RatesError("Курсы недоступны: " + "; ".join(errors))


def convert(amount, from_currency, to_currency, rates):
    if from_currency not in rates or to_currency not in rates:
        raise ValueError("Неизвестная валюта")
    value = Decimal(str(amount)) * rates[from_currency] / rates[to_currency]
    return value.quantize(Decimal("0.01"))