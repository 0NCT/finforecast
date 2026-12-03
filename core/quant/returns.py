"""Доходности и оценка параметров модели GBM."""
import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np

TRADING_DAYS = 252


class DataError(ValueError):
    """Некорректные входные данные."""


@dataclass(frozen=True)
class GBMParams:
    mu: float     # годовой дрейф GBM (в формуле dS = mu*S*dt + sigma*S*dW)
    sigma: float  # годовая волатильность


def log_returns(prices):
    """Лог-доходности r_t = ln(S_t / S_{t-1}). Для матрицы (T, N) считает по оси 0."""
    p = np.asarray(prices, dtype=float)
    if p.ndim not in (1, 2) or p.shape[0] < 3:
        raise DataError("Нужно минимум 3 цены")
    if not np.all(np.isfinite(p)) or np.any(p <= 0):
        raise DataError("Цены должны быть конечными и положительными")
    return np.diff(np.log(p), axis=0)


def estimate_gbm(prices, dt=1 / TRADING_DAYS):
    """Оценка (mu, sigma) для одного актива.

    Для GBM лог-доходность ~ N((mu - sigma^2/2)*dt, sigma^2*dt), поэтому
    sigma = std(r)/sqrt(dt), а mu = mean(r)/dt + sigma^2/2.
    """
    if dt <= 0:
        raise DataError("dt должен быть положительным")
    r = log_returns(prices)
    if r.ndim != 1:
        raise DataError("Для одного актива нужен одномерный ряд цен")
    sigma = float(np.std(r, ddof=1) / np.sqrt(dt))
    mu = float(np.mean(r) / dt + 0.5 * sigma ** 2)
    return GBMParams(mu=mu, sigma=sigma)


def annual_moments(prices, periods_per_year=TRADING_DAYS):
    """Годовые среднее лог-доходностей и ковариационная матрица для набора активов."""
    r = log_returns(prices)
    if r.ndim != 2:
        raise DataError("Нужна матрица цен (периоды x активы)")
    mean = r.mean(axis=0) * periods_per_year
    cov = np.cov(r, rowvar=False, ddof=1) * periods_per_year
    return mean, np.atleast_2d(cov)


def load_prices_csv(path):
    """CSV: заголовок с именами активов; первый столбец date/дата необязателен.
    Возвращает (имена, матрица цен T x N)."""
    with open(Path(path), newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    if len(rows) < 4:
        raise DataError("В файле слишком мало строк")
    header, body = [h.strip() for h in rows[0]], rows[1:]
    start = 1 if header[0].lower() in ("date", "дата") else 0
    names = header[start:]
    if not names:
        raise DataError("Не найдены столбцы с ценами")
    try:
        prices = np.array([[float(x.replace(",", ".")) for x in row[start:]] for row in body])
    except ValueError as exc:
        raise DataError("В ценах есть нечисловые значения") from exc
    if prices.shape[1] != len(names):
        raise DataError("Число значений не совпадает с заголовком")
    return names, prices