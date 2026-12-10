"""Отчёт по рискам и портфелю: связывает returns, simulation, risk и portfolio.

Идея: по таблице цен нескольких активов оценить параметры, найти оптимальный портфель,
смоделировать его будущую стоимость методом Монте-Карло, посчитать VaR/CVaR и записать выводы словами.
"""
from dataclasses import dataclass, field

import numpy as np

from core.quant.portfolio import (PortfolioError, efficient_frontier, max_sharpe,
                                  min_variance, portfolio_stats, random_portfolios)
from core.quant.returns import DataError, annual_moments
from core.quant.risk import bootstrap_ci, historical, kupiec_test, losses_from_terminal
from core.quant.simulation import simulate_correlated_gbm

DEMO_NAMES = ["Акции A", "Облигации B", "Золото C", "Индекс D"]
DEMO_MU = np.array([0.15, 0.07, 0.09, 0.12])
DEMO_VOL = np.array([0.30, 0.08, 0.17, 0.21])
DEMO_CORR = np.array([[1.0, 0.1, 0.0, 0.7],
                      [0.1, 1.0, 0.2, 0.2],
                      [0.0, 0.2, 1.0, 0.1],
                      [0.7, 0.2, 0.1, 1.0]])


def demo_prices(n_days=756, seed=7):
    """Демонстрационные цены четырёх активов (несколько лет дневных данных)."""
    cov = np.outer(DEMO_VOL, DEMO_VOL) * DEMO_CORR
    paths = simulate_correlated_gbm(np.full(4, 100.0), DEMO_MU, cov, n_days / 252, n_days,
                                    2, seed=seed, antithetic=False)
    return list(DEMO_NAMES), paths[0]


def money(x):
    return f"{x:,.0f}".replace(",", " ") + " ₽"


@dataclass
class RiskReport:
    names: list
    capital: float
    horizon: float
    alpha: float
    mu: np.ndarray
    vol: np.ndarray
    cov: np.ndarray
    weights: np.ndarray
    gmv_weights: np.ndarray
    used_fallback: bool
    frontier: object
    cloud: object
    time_grid: np.ndarray
    percentiles: np.ndarray       # строки: 5, 25, 50, 75, 95 процентов
    terminal: np.ndarray
    var: float
    cvar: float
    var_ci: tuple
    cvar_ci: tuple
    prob_loss: float
    port_return: float
    port_vol: float
    equal_return: float
    equal_vol: float
    kupiec: tuple = None          # (LR, p-value) или None, если данных мало
    exceedances: int = 0
    n_backtest: int = 0
    conclusions: list = field(default_factory=list)


def analyze(prices, names, capital=1_000_000.0, horizon=1.0, alpha=0.95, risk_free=0.05,
            n_paths=4000, n_random=1500, seed=42):
    prices = np.asarray(prices, dtype=float)
    if prices.ndim != 2 or prices.shape[1] < 2:
        raise DataError("Нужно минимум два актива")
    if len(names) != prices.shape[1]:
        raise DataError("Число названий не совпадает с числом столбцов")
    if capital <= 0 or horizon <= 0 or not 0 < alpha < 1:
        raise ValueError("Капитал и горизонт должны быть положительными, уровень в (0, 1)")

    mean_log, cov = annual_moments(prices)
    mu = mean_log + 0.5 * np.diag(cov)        # дрейф GBM = ожидаемая доходность актива
    vol = np.sqrt(np.diag(cov))

    gmv = min_variance(mu, cov, None, True)
    try:
        weights, fallback = max_sharpe(mu, cov, risk_free, True), False
    except PortfolioError:
        weights, fallback = gmv, True         # ни один актив не обгоняет безрисковую ставку
    frontier = efficient_frontier(mu, cov, 40, True)
    cloud = random_portfolios(mu, cov, n_random, seed=seed)

    steps = min(max(12, int(round(52 * horizon))), 104)
    n_paths = max(500, min(n_paths, 1_000_000 // ((steps + 1) * len(mu)))) // 2 * 2
    paths = simulate_correlated_gbm(np.ones(len(mu)), mu, cov, horizon, steps, n_paths, seed=seed)
    values = capital * (paths * weights).sum(axis=2)
    terminal = values[:, -1]
    losses = losses_from_terminal(capital, terminal)
    risk = historical(losses, alpha)
    var_ci, cvar_ci = bootstrap_ci(losses, alpha, n_boot=300, seed=seed)
    pct = np.percentile(values, [5, 25, 50, 75, 95], axis=0)

    equal = np.full(len(mu), 1 / len(mu))
    p_ret, p_vol = portfolio_stats(weights, mu, cov)
    e_ret, e_vol = portfolio_stats(equal, mu, cov)

    daily = prices[1:] / prices[:-1] - 1
    day_losses = -(daily @ weights)
    split = int(0.7 * len(day_losses))
    n_back = len(day_losses) - split
    kup, exc = None, 0
    if split >= 100 and n_back >= 30:
        var_day = historical(day_losses[:split], alpha).var
        exc = int(np.sum(day_losses[split:] > var_day))
        kup = kupiec_test(exc, n_back, alpha)

    rep = RiskReport(list(names), capital, horizon, alpha, mu, vol, cov, weights, gmv, fallback,
                     frontier, cloud, np.linspace(0, horizon, steps + 1), pct, terminal,
                     risk.var, risk.cvar, var_ci, cvar_ci, float(np.mean(terminal < capital)),
                     p_ret, p_vol, e_ret, e_vol, kup, exc, n_back)
    rep.conclusions = write_conclusions(rep)
    return rep


def _period(h):
    if h == 1:
        return "год"
    if abs(h - round(h)) < 1e-9:
        n = int(round(h))
        return f"{n} года" if n in (2, 3, 4) else f"{n} лет"
    return f"{h:g} года"


def write_conclusions(r):
    p = round(r.alpha * 100)
    tail = round((1 - r.alpha) * 100)
    out = []
    top = sorted(zip(r.names, r.weights), key=lambda x: -x[1])
    mix = ", ".join(f"{n} {w * 100:.0f}%" for n, w in top if w >= 0.005)
    if r.used_fallback:
        out.append(f"Ни один актив не обгоняет безрисковую ставку, поэтому взят портфель минимального риска: {mix}.")
    else:
        out.append(f"Оптимальный портфель (максимальный коэффициент Шарпа): {mix}.")
    out.append(f"Его ожидаемая доходность {r.port_return * 100:.1f}% годовых при волатильности {r.port_vol * 100:.1f}%. "
               f"Для сравнения, поровну между всеми активами: {r.equal_return * 100:.1f}% при {r.equal_vol * 100:.1f}%.")
    med, lo, hi = r.percentiles[2, -1], r.percentiles[0, -1], r.percentiles[4, -1]
    out.append(f"Через {_period(r.horizon)} капитал {money(r.capital)} в типичном сценарии вырастет до {money(med)}; "
               f"в 90% сценариев итог будет между {money(lo)} и {money(hi)}.")
    if r.var <= 0:
        out.append(f"В {p}% сценариев капитал за {_period(r.horizon)} не уменьшается: VaR отрицателен ({money(r.var)}). "
                   f"Среднее по худшим {tail}% сценариев (CVaR): {money(r.cvar)}.")
    else:
        out.append(f"С вероятностью {p}% потери за {_period(r.horizon)} не превысят {money(r.var)} (VaR). "
                   f"В худших {tail}% сценариев средний убыток составит {money(r.cvar)} (CVaR).")
    out.append(f"Вероятность закончить период с убытком: {r.prob_loss * 100:.0f}%. "
               f"Доверительный интервал VaR (бутстрэп): от {money(r.var_ci[0])} до {money(r.var_ci[1])}.")
    if r.kupiec is not None:
        lr, pv = r.kupiec
        expected = (1 - r.alpha) * r.n_backtest
        verdict = ("модель риска согласуется с историей" if pv >= 0.05
                   else "история расходится с моделью, оценку риска стоит считать приблизительной")
        out.append(f"Проверка на истории (тест Купика): за {r.n_backtest} дней превышений дневного VaR {r.exceedances} "
                   f"при ожидаемых {expected:.1f}, p-значение {pv:.2f}, {verdict}.")
    else:
        out.append("Данных мало для проверки модели на истории (нужно не менее 150 дней).")
    out.append("Расчёт учебный: цены считаются геометрическим броуновским движением, будущее не повторяет прошлое. "
               "Это не инвестиционная рекомендация.")
    return out


def format_report(r):
    return "\n\n".join(r.conclusions)


if __name__ == "__main__":
    names_, prices_ = demo_prices()
    print(format_report(analyze(prices_, names_)))
