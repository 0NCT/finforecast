"""Общая модель данных, которую используют все модули."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

TRANSACTION_TYPES = ("income", "expense")
CURRENCIES = ("RUB", "USD", "EUR")

@dataclass
class Transaction:
    date: date
    amount: Decimal
    currency: str
    category: str
    type: str = "expense"
    note: str = ""
    id: int | None = None

    def __post_init__(self):
        self.amount = Decimal(str(self.amount))
        if self.amount <= 0:
            raise ValueError("Сумма должна быть больше нуля")
        if self.currency not in CURRENCIES:
            raise ValueError(f"Неизвестная валюта: {self.currency}")
        if self.type not in TRANSACTION_TYPES:
            raise ValueError("Тип должен быть income или expense")
        if not self.category.strip():
            raise ValueError("Категория не может быть пустой")