import asyncio
import json
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from core import currency
from core.currency import RatesError, convert, get_rates, parse_json, parse_xml

JSON_TEXT = json.dumps({"Date": "2026-12-03T11:30:00+03:00", "Valute": {
    "USD": {"Nominal": 1, "Value": 80.5},
    "EUR": {"Nominal": 1, "Value": 90.25},
    "JPY": {"Nominal": 100, "Value": 50.0}}})
XML_TEXT = ('<?xml version="1.0" encoding="windows-1251"?>'
            '<ValCurs Date="03.12.2026" name="Foreign Currency Market">'
            '<Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Value>80,5000</Value></Valute>'
            '<Valute><CharCode>EUR</CharCode><Nominal>1</Nominal><Value>90,2500</Value></Valute>'
            '<Valute><CharCode>тест</CharCode><Nominal>10</Nominal><Value>1,0</Value></Valute>'
            '</ValCurs>').encode("windows-1251")


class ParseTests(unittest.TestCase):
    def test_json(self):
        r = parse_json(JSON_TEXT)
        self.assertEqual(r.rates["USD"], Decimal("80.5"))
        self.assertEqual(r.rates["RUB"], 1)
        self.assertEqual(r.rate_date, date(2026, 12, 3))

    def test_xml_comma_and_encoding(self):
        r = parse_xml(XML_TEXT)
        self.assertEqual(r.rates["EUR"], Decimal("90.25"))

    def test_nominal(self):
        text = json.dumps({"Date": "2026-12-03T00:00:00", "Valute": {
            "USD": {"Nominal": 10, "Value": 800}, "EUR": {"Nominal": 1, "Value": 90}}})
        self.assertEqual(parse_json(text).rates["USD"], Decimal("80"))

    def test_bad_input(self):
        for bad in ("not json", "{}", '{"Date": "2026-01-01", "Valute": {}}'):
            with self.assertRaises(RatesError):
                parse_json(bad)
        with self.assertRaises(RatesError):
            parse_xml(b"<broken")


class ConvertTests(unittest.TestCase):
    rates = {"RUB": Decimal(1), "USD": Decimal("80"), "EUR": Decimal("90")}

    def test_convert(self):
        self.assertEqual(convert(2, "USD", "RUB", self.rates), Decimal("160.00"))
        self.assertEqual(convert(90, "RUB", "EUR", self.rates), Decimal("1.00"))

    def test_unknown(self):
        with self.assertRaises(ValueError):
            convert(1, "GBP", "RUB", self.rates)


class GetRatesTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = Path(self.tmp.name) / "rates.json"

    def tearDown(self):
        self.tmp.cleanup()

    async def test_primary(self):
        async def fetch(url):
            return JSON_TEXT.encode()
        r = await get_rates(fetch, self.cache)
        self.assertEqual((r.source, r.stale), ("json", False))
        self.assertTrue(self.cache.exists())

    async def test_fallback_to_xml(self):
        async def fetch(url):
            if url == currency.JSON_URL:
                raise OSError("mirror down")
            return XML_TEXT
        r = await get_rates(fetch, self.cache)
        self.assertEqual(r.source, "xml")

    async def test_cache_when_offline(self):
        async def ok(url):
            return JSON_TEXT.encode()
        await get_rates(ok, self.cache)

        async def offline(url):
            raise OSError("no network")
        r = await get_rates(offline, self.cache)
        self.assertEqual((r.source, r.stale), ("cache", True))
        self.assertEqual(r.rates["USD"], Decimal("80.5"))

    async def test_nothing_available(self):
        async def offline(url):
            raise OSError("no network")
        with self.assertRaises(RatesError):
            await get_rates(offline, self.cache)

    async def test_timeout_is_handled(self):
        async def slow(url):
            raise asyncio.TimeoutError()
        with self.assertRaises(RatesError):
            await get_rates(slow, self.cache)


if __name__ == "__main__":
    unittest.main()