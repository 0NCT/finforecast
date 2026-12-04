import unittest

import numpy as np

from core.quant.portfolio import (PortfolioError, efficient_frontier,
                                  frontier_constants, max_sharpe, min_variance,
                                  portfolio_stats, random_portfolios)

MU = np.array([0.06, 0.10, 0.14])
VOL = np.array([0.10, 0.20, 0.30])
CORR = np.array([[1, 0.3, 0.2], [0.3, 1, 0.5], [0.2, 0.5, 1]])
COV = np.outer(VOL, VOL) * CORR
RF = 0.02


class UnconstrainedTests(unittest.TestCase):
    def test_gmv_known_values(self):
        w = min_variance(MU, COV, long_only=False)
        np.testing.assert_allclose(w, [0.890625, 0.09375, 0.015625], atol=1e-9)
        r, s = portfolio_stats(w, MU, COV)
        self.assertAlmostEqual(r, 0.065, places=9)
        self.assertAlmostEqual(s, 0.097788, places=5)

    def test_frontier_formula_matches_weights(self):
        a, b, c, d = frontier_constants(MU, COV)
        self.assertGreater(d, 0)
        w = min_variance(MU, COV, 0.10, long_only=False)
        r, s = portfolio_stats(w, MU, COV)
        self.assertAlmostEqual(r, 0.10, places=12)
        self.assertAlmostEqual(s ** 2, (a * 0.10 ** 2 - 2 * b * 0.10 + c) / d, places=12)
        np.testing.assert_allclose(w, [0.34375, 0.3125, 0.34375], atol=1e-9)

    def test_two_fund_theorem(self):
        w1 = min_variance(MU, COV, 0.08, long_only=False)
        w2 = min_variance(MU, COV, 0.12, long_only=False)
        w_mid = min_variance(MU, COV, 0.10, long_only=False)
        np.testing.assert_allclose(w_mid, 0.5 * w1 + 0.5 * w2, atol=1e-10)

    def test_tangency_known_values(self):
        w = max_sharpe(MU, COV, RF, long_only=False)
        np.testing.assert_allclose(w, [0.625, 0.2, 0.175], atol=1e-9)
        r, s = portfolio_stats(w, MU, COV)
        self.assertAlmostEqual((r - RF) / s, 0.54015, places=4)
        a, b, c, d = frontier_constants(MU, COV)
        e = MU - RF
        self.assertAlmostEqual((r - RF) / s, np.sqrt(e @ np.linalg.solve(COV, e)), places=9)


class LongOnlyTests(unittest.TestCase):
    def test_weights_valid(self):
        for r in (0.07, 0.10, 0.13):
            w = min_variance(MU, COV, r, long_only=True)
            self.assertAlmostEqual(w.sum(), 1.0, places=9)
            self.assertTrue(np.all(w >= 0))
            self.assertAlmostEqual(w @ MU, r, places=7)

    def test_tangency_matches_unconstrained_when_weights_positive(self):
        np.testing.assert_allclose(max_sharpe(MU, COV, RF, True), [0.625, 0.2, 0.175], atol=1e-5)

    def test_constraint_costs_variance_when_short_would_help(self):
        mu = np.array([0.05, 0.20])
        cov = np.array([[0.01, 0.0216], [0.0216, 0.09]])
        free = min_variance(mu, cov, 0.20, long_only=False)
        long = min_variance(mu, cov, 0.20, long_only=True)
        v = lambda w: w @ cov @ w
        self.assertLessEqual(v(free), v(long) + 1e-12)
        self.assertTrue(np.all(long >= 0))

    def test_unreachable_target(self):
        with self.assertRaises(PortfolioError):
            min_variance(MU, COV, 0.20, long_only=True)

    def test_extreme_target_returns_corner_portfolio(self):
        np.testing.assert_array_equal(min_variance(MU, COV, 0.14, long_only=True), [0, 0, 1])
        np.testing.assert_array_equal(min_variance(MU, COV, 0.06, long_only=True), [1, 0, 0])

    def test_single_asset(self):
        np.testing.assert_array_equal(min_variance([0.1], [[0.04]]), [1.0])
        np.testing.assert_array_equal(max_sharpe([0.1], [[0.04]], 0.02), [1.0])


class FrontierTests(unittest.TestCase):
    def test_monotone_and_starts_at_gmv(self):
        f = efficient_frontier(MU, COV, 30, long_only=True)
        self.assertTrue(np.all(np.diff(f.returns) > 0))
        self.assertTrue(np.all(np.diff(f.vols) > -1e-9))
        np.testing.assert_allclose(f.weights[0], min_variance(MU, COV, long_only=True), atol=1e-6)
        np.testing.assert_allclose(f.weights.sum(axis=1), 1.0, atol=1e-8)
        self.assertTrue(np.all(f.weights >= -1e-9))

    def test_last_point_is_best_asset(self):
        f = efficient_frontier(MU, COV, 10, long_only=True)
        np.testing.assert_allclose(f.weights[-1], [0, 0, 1], atol=1e-6)

    def test_many_points_do_not_fail(self):
        f = efficient_frontier(MU, COV, 200, long_only=True)
        self.assertEqual(f.weights.shape, (200, 3))


class RandomPortfolioTests(unittest.TestCase):
    def test_valid_weights(self):
        p = random_portfolios(MU, COV, 2000, seed=1)
        np.testing.assert_allclose(p.weights.sum(axis=1), 1.0, atol=1e-12)
        self.assertTrue(np.all(p.weights >= 0))

    def test_uniform_mean_weights(self):
        p = random_portfolios(MU, COV, 200_000, seed=2)
        np.testing.assert_allclose(p.weights.mean(axis=0), 1 / 3, atol=0.005)

    def test_no_random_portfolio_beats_the_frontier(self):
        a, b, c, d = frontier_constants(MU, COV)
        p = random_portfolios(MU, COV, 20_000, seed=3)
        min_var = (a * p.returns ** 2 - 2 * b * p.returns + c) / d
        self.assertTrue(np.all(p.vols ** 2 >= min_var - 1e-12))

    def test_no_random_portfolio_beats_max_sharpe(self):
        w = max_sharpe(MU, COV, RF, True)
        r, s = portfolio_stats(w, MU, COV)
        p = random_portfolios(MU, COV, 20_000, seed=4)
        self.assertTrue(np.all((p.returns - RF) / p.vols <= (r - RF) / s + 1e-9))

    def test_reproducible(self):
        a = random_portfolios(MU, COV, 10, seed=7).weights
        b = random_portfolios(MU, COV, 10, seed=7).weights
        np.testing.assert_array_equal(a, b)


class ValidationTests(unittest.TestCase):
    def test_bad_covariance(self):
        with self.assertRaises(PortfolioError):
            min_variance(MU, COV[:2, :2])
        with self.assertRaises(PortfolioError):
            min_variance(MU, COV + np.triu(np.ones((3, 3)), 1))
        with self.assertRaises(PortfolioError):
            min_variance([0.1, 0.1], [[1, 1], [1, 1]])
        with self.assertRaises(PortfolioError):
            min_variance([0.1, np.nan], np.eye(2))

    def test_no_asset_above_risk_free(self):
        with self.assertRaises(PortfolioError):
            max_sharpe([0.01, 0.015], np.eye(2) * 0.04, 0.05)


if __name__ == "__main__":
    unittest.main()