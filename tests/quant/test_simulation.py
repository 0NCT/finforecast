import unittest

import numpy as np

from core.quant.simulation import (SimulationError, estimate_mean, gbm_mean,
                                   gbm_median, gbm_variance,
                                   simulate_correlated_gbm, simulate_gbm_paths)

S0, MU, SIGMA, T = 100.0, 0.08, 0.20, 1.0


class PathsTests(unittest.TestCase):
    def test_shape_start_positive(self):
        p = simulate_gbm_paths(S0, MU, SIGMA, T, 12, 1000, seed=1)
        self.assertEqual(p.shape, (1000, 13))
        self.assertTrue(np.all(p[:, 0] == S0))
        self.assertTrue(np.all(p > 0))

    def test_reproducible_with_seed(self):
        a = simulate_gbm_paths(S0, MU, SIGMA, T, 5, 100, seed=7)
        b = simulate_gbm_paths(S0, MU, SIGMA, T, 5, 100, seed=7)
        np.testing.assert_array_equal(a, b)

    def test_zero_volatility_is_deterministic_growth(self):
        p = simulate_gbm_paths(S0, MU, 0.0, T, 4, 10, seed=1)
        np.testing.assert_allclose(p[:, -1], S0 * np.exp(MU * T))

    def test_invalid_parameters(self):
        with self.assertRaises(SimulationError):
            simulate_gbm_paths(-1, MU, SIGMA, T, 12, 10)
        with self.assertRaises(SimulationError):
            simulate_gbm_paths(S0, MU, -0.1, T, 12, 10)
        with self.assertRaises(SimulationError):
            simulate_gbm_paths(S0, MU, SIGMA, T, 12, 11, antithetic=True)
        with self.assertRaises(SimulationError):
            simulate_gbm_paths(S0, MU, SIGMA, T, 12, 10**9)


class AgainstTheoryTests(unittest.TestCase):
    def test_mean_matches_formula_within_4_standard_errors(self):
        p = simulate_gbm_paths(S0, MU, SIGMA, T, 12, 200_000, seed=42)
        est = estimate_mean(p[:, -1])
        self.assertLess(abs(est.mean - gbm_mean(S0, MU, T)), 4 * est.std_error)

    def test_variance_matches_formula(self):
        p = simulate_gbm_paths(S0, MU, SIGMA, T, 12, 400_000, seed=3)
        self.assertAlmostEqual(p[:, -1].var(ddof=1) / gbm_variance(S0, MU, SIGMA, T), 1.0, delta=0.05)

    def test_median_matches_formula(self):
        p = simulate_gbm_paths(S0, MU, SIGMA, T, 12, 200_000, seed=5)
        self.assertAlmostEqual(np.median(p[:, -1]) / gbm_median(S0, MU, SIGMA, T), 1.0, delta=0.01)

    def test_terminal_law_does_not_depend_on_step_count(self):
        coarse = simulate_gbm_paths(S0, MU, SIGMA, T, 1, 100_000, seed=8)[:, -1]
        fine = simulate_gbm_paths(S0, MU, SIGMA, T, 252, 100_000, seed=9)[:, -1]
        expected = np.log(S0) + (MU - 0.5 * SIGMA ** 2) * T
        for sample in (coarse, fine):
            self.assertAlmostEqual(np.log(sample).mean(), expected, delta=4 * SIGMA / np.sqrt(sample.size))

    def test_antithetic_reduces_standard_error(self):
        plain = estimate_mean(simulate_gbm_paths(S0, MU, SIGMA, T, 1, 100_000, seed=11, antithetic=False)[:, -1], antithetic=False)
        anti = estimate_mean(simulate_gbm_paths(S0, MU, SIGMA, T, 1, 100_000, seed=11, antithetic=True)[:, -1], antithetic=True)
        self.assertLess(anti.std_error, plain.std_error)

    def test_error_shrinks_like_inverse_sqrt_n(self):
        e1 = estimate_mean(simulate_gbm_paths(S0, MU, SIGMA, T, 1, 10_000, seed=1, antithetic=False)[:, -1], False)
        e2 = estimate_mean(simulate_gbm_paths(S0, MU, SIGMA, T, 1, 160_000, seed=1, antithetic=False)[:, -1], False)
        self.assertAlmostEqual(e1.std_error / e2.std_error, 4.0, delta=0.4)


class CorrelatedTests(unittest.TestCase):
    def setUp(self):
        s1, s2, rho = 0.2, 0.3, 0.6
        self.cov = np.array([[s1 ** 2, rho * s1 * s2], [rho * s1 * s2, s2 ** 2]])

    def test_shape(self):
        p = simulate_correlated_gbm([100, 50], [0.05, 0.07], self.cov, 1, 6, 1000, seed=1)
        self.assertEqual(p.shape, (1000, 7, 2))

    def test_sample_covariance_matches_target(self):
        p = simulate_correlated_gbm([100, 50], [0.05, 0.07], self.cov, 1, 1, 200_000, seed=2)
        r = np.log(p[:, -1, :] / p[:, 0, :])
        np.testing.assert_allclose(np.cov(r, rowvar=False), self.cov, atol=0.002)
        self.assertAlmostEqual(np.corrcoef(r, rowvar=False)[0, 1], 0.6, delta=0.01)

    def test_marginal_mean_matches_formula(self):
        p = simulate_correlated_gbm([100, 50], [0.05, 0.07], self.cov, 1, 4, 200_000, seed=3)
        est = estimate_mean(p[:, -1, 1])
        self.assertLess(abs(est.mean - gbm_mean(50, 0.07, 1)), 4 * est.std_error)

    def test_invalid_covariance(self):
        with self.assertRaises(SimulationError):
            simulate_correlated_gbm([1, 1], [0, 0], [[1, 2], [2, 1]], 1, 2, 10)
        with self.assertRaises(SimulationError):
            simulate_correlated_gbm([1, 1], [0, 0], [[1, 0.5], [0.4, 1]], 1, 2, 10)


if __name__ == "__main__":
    unittest.main()