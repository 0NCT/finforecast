"""Монте-Карло для геометрического броуновского движения (GBM).

Используется точная схема шага: S_{t+dt} = S_t * exp((mu - sigma^2/2) dt + sigma sqrt(dt) Z).
Модель считает волатильность постоянной, доходности нормальными и без скачков.
"""
from dataclasses import dataclass

import numpy as np

MAX_CELLS = 50_000_000  # защита от случайной нехватки памяти


class SimulationError(ValueError):
    """Некорректные параметры симуляции."""


def _check(s0, sigma, horizon, steps, n_paths):
    if np.any(np.asarray(s0) <= 0):
        raise SimulationError("Начальная цена должна быть положительной")
    if np.any(np.asarray(sigma) < 0):
        raise SimulationError("Волатильность не может быть отрицательной")
    if horizon <= 0 or steps < 1 or n_paths < 1:
        raise SimulationError("horizon, steps и n_paths должны быть положительными")


def _normals(rng, n_paths, steps, n_assets, antithetic):
    shape = (n_paths, steps, n_assets)
    if not antithetic:
        return rng.standard_normal(shape)
    if n_paths % 2:
        raise SimulationError("При antithetic=True число траекторий должно быть чётным")
    half = rng.standard_normal((n_paths // 2, steps, n_assets))
    return np.concatenate([half, -half])  # вторая половина: зеркальные шоки


def simulate_gbm_paths(s0, mu, sigma, horizon, steps, n_paths, seed=None, antithetic=True):
    """Траектории одного актива, массив (n_paths, steps + 1). Горизонт в годах."""
    _check(s0, sigma, horizon, steps, n_paths)
    if n_paths * (steps + 1) > MAX_CELLS:
        raise SimulationError("Слишком большая симуляция, уменьшите n_paths или steps")
    rng = np.random.default_rng(seed)
    dt = horizon / steps
    z = _normals(rng, n_paths, steps, 1, antithetic)[:, :, 0]
    log_steps = (mu - 0.5 * sigma ** 2) * dt + sigma * np.sqrt(dt) * z
    log_paths = np.concatenate([np.zeros((n_paths, 1)), np.cumsum(log_steps, axis=1)], axis=1)
    return s0 * np.exp(log_paths)


def simulate_correlated_gbm(s0, mu, cov, horizon, steps, n_paths, seed=None, antithetic=True):
    """Несколько коррелированных активов, массив (n_paths, steps + 1, n_assets).

    mu - дрейфы GBM (не средние лог-доходностей), cov - ковариация шумов (годовая):
    cov[i, i] = sigma_i^2, cov[i, j] = rho_ij sigma_i sigma_j.
    Коррелированный шум получаем как L @ Z, где cov = L L^T (разложение Холецкого).
    """
    s0, mu, cov = np.asarray(s0, float), np.asarray(mu, float), np.asarray(cov, float)
    n = s0.size
    if mu.shape != (n,) or cov.shape != (n, n):
        raise SimulationError("Размеры s0, mu и cov не согласованы")
    if not np.allclose(cov, cov.T):
        raise SimulationError("Ковариационная матрица должна быть симметричной")
    _check(s0, np.sqrt(np.clip(np.diag(cov), 0, None)), horizon, steps, n_paths)
    if n_paths * (steps + 1) * n > MAX_CELLS:
        raise SimulationError("Слишком большая симуляция, уменьшите n_paths или steps")
    try:
        chol = np.linalg.cholesky(cov)
    except np.linalg.LinAlgError as exc:
        raise SimulationError("Ковариационная матрица не положительно определена") from exc
    rng = np.random.default_rng(seed)
    dt = horizon / steps
    z = _normals(rng, n_paths, steps, n, antithetic)
    shocks = z @ chol.T  # строки Z превращаются в шоки с ковариацией cov
    drift = (mu - 0.5 * np.diag(cov)) * dt
    log_steps = drift + np.sqrt(dt) * shocks
    zero = np.zeros((n_paths, 1, n))
    log_paths = np.concatenate([zero, np.cumsum(log_steps, axis=1)], axis=1)
    return s0 * np.exp(log_paths)


@dataclass(frozen=True)
class MCEstimate:
    mean: float
    std_error: float

    def interval(self, z=1.96):
        return self.mean - z * self.std_error, self.mean + z * self.std_error


def estimate_mean(samples, antithetic=True):
    """Среднее и стандартная ошибка. При antithetic=True выборка должна быть собрана
    simulate_*: первая половина и вторая половина - зеркальные пары, поэтому
    ошибку считаем по средним пар, иначе она будет завышена."""
    x = np.asarray(samples, float)
    if x.size < 2:
        raise SimulationError("Нужно минимум 2 значения")
    if antithetic:
        if x.size % 2:
            raise SimulationError("Для антитетической выборки нужно чётное число значений")
        half = x.size // 2
        x = (x[:half] + x[half:]) / 2
    return MCEstimate(float(x.mean()), float(x.std(ddof=1) / np.sqrt(x.size)))


def gbm_mean(s0, mu, t):
    return s0 * np.exp(mu * t)


def gbm_variance(s0, mu, sigma, t):
    return s0 ** 2 * np.exp(2 * mu * t) * (np.exp(sigma ** 2 * t) - 1)


def gbm_median(s0, mu, sigma, t):
    return s0 * np.exp((mu - 0.5 * sigma ** 2) * t)