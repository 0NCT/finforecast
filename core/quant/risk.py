"""Меры риска: VaR и CVaR (Expected Shortfall).

Потери L положительны при убытке. VaR_a = inf{x: F(x) >= a}; CVaR_a вычисляется по формуле
Рокафеллара - Урясева: CVaR = VaR + E[(L - VaR)+] / (1 - a), она верна и для выборок с совпадающими значениями.
"""
from dataclasses import dataclass
from math import exp, sqrt

import numpy as np
from scipy.special import xlogy
from scipy.stats import chi2, norm


class RiskError(ValueError):
    """Некорректные входные данные для расчёта риска."""


@dataclass(frozen=True)
class RiskMeasures:
    var: float
    cvar: float


def _check_alpha(alpha):
    if not 0 < alpha < 1:
        raise RiskError("alpha должна лежать строго между 0 и 1")


def _losses(losses):
    x = np.asarray(losses, dtype=float).ravel()
    if x.size < 2:
        raise RiskError("Нужно минимум 2 значения потерь")
    if not np.all(np.isfinite(x)):
        raise RiskError("Потери содержат NaN или бесконечность")
    return x


def losses_from_terminal(s0, terminal_values):
    """Потери по позиции стоимостью s0: L = s0 - S_T (положительное значение - убыток)."""
    return s0 - np.asarray(terminal_values, dtype=float)


def historical(losses, alpha=0.95):
    """Исторический (эмпирический) метод, он же метод Монте-Карло для симулированных потерь."""
    _check_alpha(alpha)
    x = _losses(losses)
    var = float(np.quantile(x, alpha, method="inverted_cdf"))
    cvar = var + float(np.mean(np.maximum(x - var, 0.0))) / (1 - alpha)
    return RiskMeasures(var, float(cvar))


def parametric_normal(mean, std, alpha=0.95):
    """Потери ~ N(mean, std^2): VaR = m + s z, CVaR = m + s phi(z) / (1 - a)."""
    _check_alpha(alpha)
    if std < 0:
        raise RiskError("std не может быть отрицательным")
    z = norm.ppf(alpha)
    return RiskMeasures(float(mean + std * z), float(mean + std * norm.pdf(z) / (1 - alpha)))


def gbm_exact(s0, mu, sigma, horizon, alpha=0.95):
    """Точные VaR и CVaR позиции s0 в активе с GBM за horizon лет (потери L = S0 - S_T)."""
    _check_alpha(alpha)
    if s0 <= 0 or sigma < 0 or horizon <= 0:
        raise RiskError("Нужно s0 > 0, sigma >= 0, horizon > 0")
    z = norm.ppf(alpha)
    root = sigma * sqrt(horizon)
    m = (mu - 0.5 * sigma ** 2) * horizon
    var = s0 * (1 - exp(m - root * z))
    cvar = s0 * (1 - exp(mu * horizon) * norm.cdf(-z - root) / (1 - alpha))
    return RiskMeasures(float(var), float(cvar))


def bootstrap_ci(losses, alpha=0.95, n_boot=1000, level=0.95, seed=None):
    """Бутстрэп-интервалы для VaR и CVaR. Возвращает ((var_lo, var_hi), (cvar_lo, cvar_hi))."""
    _check_alpha(alpha)
    if not 0 < level < 1 or n_boot < 10:
        raise RiskError("level должен быть в (0, 1), n_boot не меньше 10")
    x = _losses(losses)
    rng = np.random.default_rng(seed)
    vars_, cvars = np.empty(n_boot), np.empty(n_boot)
    for i in range(n_boot):
        m = historical(rng.choice(x, size=x.size, replace=True), alpha)
        vars_[i], cvars[i] = m.var, m.cvar
    lo, hi = (1 - level) / 2, 1 - (1 - level) / 2
    return ((float(np.quantile(vars_, lo)), float(np.quantile(vars_, hi))),
            (float(np.quantile(cvars, lo)), float(np.quantile(cvars, hi))))


def kupiec_test(exceedances, n_obs, alpha=0.95):
    """Тест Купца (POF): правдоподобна ли доля превышений VaR величине p = 1 - alpha.
    Возвращает (LR, p_value); гипотеза о корректной модели отвергается при малом p_value."""
    _check_alpha(alpha)
    if n_obs < 1 or not 0 <= exceedances <= n_obs:
        raise RiskError("Нужно 0 <= exceedances <= n_obs и n_obs >= 1")
    p = 1 - alpha
    x, t = exceedances, n_obs
    ll_null = xlogy(t - x, 1 - p) + xlogy(x, p)
    ll_alt = xlogy(t - x, 1 - x / t) + xlogy(x, x / t)
    lr = float(max(-2 * (ll_null - ll_alt), 0.0))
    return lr, float(chi2.sf(lr, df=1))