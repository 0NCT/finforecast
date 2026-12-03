import tempfile
import unittest
from pathlib import Path

import numpy as np

from core.quant.returns import (DataError, annual_moments, estimate_gbm,
                                load_prices_csv, log_returns)


def simulate_gbm(mu, sigma, n, dt, seed, s0=100.0):
    rng = np.random.default_rng(seed)
    z = rng.standard_normal(n)
    steps = (mu - 0.5 * sigma ** 2) * dt + sigma * np.sqrt(dt) * z
    return s0 * np.exp(np.concatenate(([0.0], np.cumsum(steps))))


class ReturnsTests(unittest.TestCase):
    def test_log_returns_values(self):
        r = log_returns([100, 110, 121])
        np.testing.assert_allclose(r, [np.log(1.1)] * 2)

    def test_invalid_prices(self):
        for bad in ([100, 0, 50], [100, -1, 5], [1, 2], [1, np.nan, 3]):
            with self.assertRaises(DataError):
                log_returns(bad)


class EstimateTests(unittest.TestCase):
    def test_recovers_known_parameters(self):
        dt = 1 / 252
        prices = simulate_gbm(0.08, 0.20, 200_000, dt, seed=42)
        p = estimate_gbm(prices, dt)
        self.assertAlmostEqual(p.sigma, 0.20, delta=0.005)
        self.assertAlmostEqual(p.mu, 0.08, delta=0.03)

    def test_constant_prices_zero_sigma(self):
        p = estimate_gbm([100.0] * 10)
        self.assertEqual(p.sigma, 0.0)
        self.assertEqual(p.mu, 0.0)

    def test_bad_dt(self):
        with self.assertRaises(DataError):
            estimate_gbm([1, 2, 3], dt=0)


class MomentsTests(unittest.TestCase):
    def test_covariance_shape_and_symmetry(self):
        dt = 1 / 252
        a = simulate_gbm(0.05, 0.1, 5000, dt, seed=1)
        c = simulate_gbm(0.09, 0.3, 5000, dt, seed=2)
        mean, cov = annual_moments(np.column_stack([a, c]))
        self.assertEqual(mean.shape, (2,))
        self.assertEqual(cov.shape, (2, 2))
        np.testing.assert_allclose(cov, cov.T)
        self.assertAlmostEqual(np.sqrt(cov[1, 1]), 0.3, delta=0.02)


class CsvTests(unittest.TestCase):
    def write(self, text):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = Path(d.name) / "p.csv"
        p.write_text(text, encoding="utf-8")
        return p

    def test_with_date_column_and_comma_decimal(self):
        p = self.write("date,A,B\n2026-01-01,100,50\n"
                       "2026-01-02,101,51\n2026-01-03,102,\"52,5\"\n")
        names, prices = load_prices_csv(p)
        self.assertEqual(names, ["A", "B"])
        self.assertEqual(prices.shape, (3, 2))
        self.assertEqual(prices[2, 1], 52.5)

    def test_bad_files(self):
        with self.assertRaises(DataError):
            load_prices_csv(self.write("A\n1\n"))
        with self.assertRaises(DataError):
            load_prices_csv(self.write("A\n1\nx\n3\n"))


if __name__ == "__main__":
    unittest.main()