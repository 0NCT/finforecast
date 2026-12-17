"""Портфель Марковица: эффективная граница, минимальная дисперсия, максимум Шарпа.

mu - вектор ожидаемых доходностей за период, cov - ковариационная матрица за тот же период.
Без ограничений на знак (long_only=False) решение аналитическое, с запретом коротких позиций (long_only=True)
задача решается численно (SLSQP). Подробности: материал "Модель 4" в документации.
"""
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize


class PortfolioError(ValueError):
    """Некорректные данные или невозможная задача оптимизации."""


@dataclass(frozen=True)
class Frontier:
    returns: np.ndarray
    vols: np.ndarray
    weights: np.ndarray  # (n_points, n_assets)


def _prepare(mu, cov):
    mu = np.asarray(mu, dtype=float).ravel()
    cov = np.atleast_2d(np.asarray(cov, dtype=float))
    n = mu.size
    if n < 1 or cov.shape != (n, n):
        raise PortfolioError("Размеры mu и cov не согласованы")
    if not (np.all(np.isfinite(mu)) and np.all(np.isfinite(cov))):
        raise PortfolioError("mu и cov должны быть конечными числами")
    if not np.allclose(cov, cov.T, atol=1e-12):
        raise PortfolioError("Ковариационная матрица должна быть симметричной")
    if np.linalg.eigvalsh((cov + cov.T) / 2).min() <= 1e-14:
        raise PortfolioError("Ковариационная матрица должна быть положительно определённой")
    return mu, (cov + cov.T) / 2


def portfolio_stats(weights, mu, cov):
    """Доходность и волатильность портфеля."""
    mu, cov = _prepare(mu, cov)
    w = np.asarray(weights, dtype=float).ravel()
    if w.size != mu.size:
        raise PortfolioError("Число весов не совпадает с числом активов")
    return float(w @ mu), float(np.sqrt(max(w @ cov @ w, 0.0)))


def frontier_constants(mu, cov):
    """A, B, C, D из аналитической границы: sigma^2(r) = (A r^2 - 2 B r + C) / D."""
    mu, cov = _prepare(mu, cov)
    inv = np.linalg.inv(cov)
    one = np.ones(mu.size)
    a, b, c = one @ inv @ one, one @ inv @ mu, mu @ inv @ mu
    return float(a), float(b), float(c), float(a * c - b * b)


def _solve(objective, constraints, bounds, x0):
    """SLSQP с несколькими допусками. Решение принимается, если оптимизатор сообщил об успехе
    либо ограничения выполнены с точностью 1e-6: на некоторых версиях SciPy SLSQP сообщает об ошибке
    линейного поиска уже в оптимуме, особенно при слишком жёстком допуске."""
    last = None
    for ftol in (1e-12, 1e-10, 1e-8):
        res = minimize(objective, x0, method="SLSQP", bounds=bounds, constraints=constraints,
                       options={"ftol": ftol, "maxiter": 1000})
        last, x = res, res.x
        feasible = (np.all(np.isfinite(x)) and np.all(x >= -1e-8)
                    and all(abs(c["fun"](x)) < 1e-6 for c in constraints))
        if feasible and (res.success or res.status == 8):
            w = np.clip(x, 0.0, None)
            return w / w.sum()
    raise PortfolioError("Оптимизация не сошлась: " + str(last.message))


def min_variance(mu, cov, target_return=None, long_only=True):
    """Портфель минимальной дисперсии. Если target_return не задан, это GMV."""
    mu, cov = _prepare(mu, cov)
    n = mu.size
    if n == 1:
        return np.ones(1)
    if not long_only:
        inv = np.linalg.inv(cov)
        one = np.ones(n)
        if target_return is None:
            w = inv @ one
            return w / w.sum()
        a, b, c, d = frontier_constants(mu, cov)
        r = target_return
        return inv @ (((a * r - b) / d) * mu + ((c - b * r) / d) * one)
    if target_return is not None:
        if not (mu.min() - 1e-12 <= target_return <= mu.max() + 1e-12):
            raise PortfolioError("Целевая доходность недостижима без коротких позиций")
        for idx in (int(np.argmax(mu)), int(np.argmin(mu))):
            if abs(target_return - mu[idx]) <= 1e-12:  # допустимое множество - одна вершина симплекса
                corner = np.zeros(n)
                corner[idx] = 1.0
                return corner
    cons = [{"type": "eq", "fun": lambda w: w.sum() - 1}]
    if target_return is not None:
        cons.append({"type": "eq", "fun": lambda w: w @ mu - target_return})
    scale = 1.0 / np.mean(np.diag(cov))
    return _solve(lambda w: 0.5 * scale * (w @ cov @ w), cons, [(0.0, 1.0)] * n, np.ones(n) / n)


def max_sharpe(mu, cov, risk_free=0.0, long_only=True):
    """Портфель максимального коэффициента Шарпа (тангенциальный)."""
    mu, cov = _prepare(mu, cov)
    excess = mu - risk_free
    if excess.max() <= 0:
        raise PortfolioError("Нет актива с доходностью выше безрисковой ставки")
    n = mu.size
    if n == 1:
        return np.ones(1)
    if not long_only:
        w = np.linalg.solve(cov, excess)
        if abs(w.sum()) < 1e-12:
            raise PortfolioError("Тангенциальный портфель не определён")
        return w / w.sum()

    def neg_sharpe(w):
        return -(w @ excess) / np.sqrt(w @ cov @ w)

    cons = [{"type": "eq", "fun": lambda w: w.sum() - 1}]
    return _solve(neg_sharpe, cons, [(0.0, 1.0)] * n, np.ones(n) / n)


def efficient_frontier(mu, cov, n_points=50, long_only=True):
    """Эффективная граница от портфеля GMV до портфеля с максимальной доходностью."""
    mu, cov = _prepare(mu, cov)
    if n_points < 2:
        raise PortfolioError("n_points должно быть не меньше 2")
    w_gmv = min_variance(mu, cov, None, long_only)
    r_lo = float(w_gmv @ mu)
    r_hi = float(mu.max()) if long_only else float(mu.max() + (mu.max() - r_lo))
    weights = [w_gmv]
    for r in np.linspace(r_lo, r_hi, n_points)[1:]:
        weights.append(min_variance(mu, cov, float(r), long_only))
    weights = np.array(weights)
    rets = weights @ mu
    vols = np.sqrt(np.einsum("ij,jk,ik->i", weights, cov, weights))
    return Frontier(rets, vols, weights)


def random_portfolios(mu, cov, n_samples=5000, concentration=1.0, seed=None):
    """Случайные портфели без коротких позиций из распределения Дирихле.
    concentration = 1 даёт равномерное распределение на симплексе, меньше 1 - разреженные портфели."""
    mu, cov = _prepare(mu, cov)
    if n_samples < 1 or concentration <= 0:
        raise PortfolioError("n_samples должно быть положительным, concentration больше 0")
    rng = np.random.default_rng(seed)
    w = rng.dirichlet(np.full(mu.size, concentration), size=n_samples)
    rets = w @ mu
    vols = np.sqrt(np.einsum("ij,jk,ik->i", w, cov, w))
    return Frontier(rets, vols, w)