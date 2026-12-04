"""Математика FinForecast: сглаживание, доли категорий, тренд и прогноз."""
from collections import defaultdict
from decimal import Decimal, ROUND_FLOOR


def moving_average(values, window=7):
    """Скользящая средняя. В начале ряда окно короче, чтобы длина результата сохранялась."""
    if window < 1:
        raise ValueError("Окно должно быть не меньше 1")
    numbers = [float(v) for v in values]
    result = []
    for i in range(len(numbers)):
        part = numbers[max(0, i - window + 1):i + 1]
        result.append(sum(part) / len(part))
    return result


def category_shares(transactions):
    """Доли расходов по категориям в процентах; сумма равна 100.00."""
    totals = defaultdict(Decimal)
    for item in transactions:
        if item.get("type", "expense") != "expense":
            continue
        amount = Decimal(str(item["amount"]))
        if amount < 0:
            raise ValueError("Сумма расхода не может быть отрицательной")
        totals[item["category"]] += amount
    total = sum(totals.values(), Decimal("0"))
    if total == 0:
        return {}
    cent = Decimal("0.01")
    raw = {k: v * 100 / total for k, v in totals.items()}
    shares = {k: x.quantize(cent, rounding=ROUND_FLOOR) for k, x in raw.items()}
    missing = int((Decimal("100.00") - sum(shares.values())) / cent)
    for key in sorted(raw, key=lambda k: raw[k] - shares[k], reverse=True)[:missing]:
        shares[key] += cent
    return {k: float(v) for k, v in sorted(shares.items(), key=lambda p: -p[1])}


def linear_regression(ys):
    """Прямая y = slope * x + intercept по точкам x = 0, 1, 2 ..."""
    n = len(ys)
    if n < 2:
        raise ValueError("Для регрессии нужно минимум 2 точки")
    xs = range(n)
    mean_x = (n - 1) / 2
    mean_y = sum(ys) / n
    denominator = sum((x - mean_x) ** 2 for x in xs)
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denominator
    return slope, mean_y - slope * mean_x


def forecast_next(period_totals):
    """Прогноз следующего периода. Если данных мало, возвращает None; значение не ниже нуля."""
    values = [float(v) for v in period_totals]
    if len(values) < 2:
        return None
    slope, intercept = linear_regression(values)
    return max(0.0, slope * len(values) + intercept)