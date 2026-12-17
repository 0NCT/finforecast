import unittest

import numpy as np

from core.quant.risk import (RiskError, bootstrap_ci, gbm_exact, historical,
                             kupiec_test, losses_from_terminal,
                             parametric_normal)


class HistoricalTests(unittest.TestCase):
    def test_hand_computed(self):
        m = historical(np.arange(1, 101), 0.95)
        self.assertEqual(m.var, 95.0)
        self.assertAlmostEqual(m.cvar, 98.0)

    def test_cvar_not_below_var_and_monotone_in_alpha(self):
        x = np.random.default_rng(1).standard_normal(10_000)
        prev = None
        for a in (0.9, 0.95, 0.99):
            m = historical(x, a)
            self.assertGreaterEqual(m.cvar, m.var)
            if prev:
                self.assertGreater(m.var, prev.var)
                self.assertGreater(m.cvar, prev.cvar)
            prev = m

    def test_invalid_input(self):
        for bad_alpha in (0, 1, -0.1, 1.5):
            with self.assertRaises(RiskError):
                historical([1, 2, 3], bad_alpha)
        with self.assertRaises(RiskError):
            historical([1.0], 0.95)
        with self.assertRaises(RiskError):
            historical([1.0, float("nan")], 0.95)

    def test_loss_helper(self):
        np.testing.assert_allclose(losses_from_terminal(100, [90, 110]), [10, -10])


class AgainstFormulaTests(unittest.TestCase):
    def test_normal_standard_values(self):
        m = parametric_normal(0, 1, 0.95)
        self.assertAlmostEqual(m.var, 1.6449, places=3)
        self.assertAlmostEqual(m.cvar, 2.0627, places=3)

    def test_historical_matches_normal_formula(self):
        x = np.random.default_rng(2).standard_normal(1_000_000)
        h, p = historical(x, 0.95), parametric_normal(0, 1, 0.95)
        self.assertAlmostEqual(h.var, p.var, delta=0.01)
        self.assertAlmostEqual(h.cvar, p.cvar, delta=0.02)

    def test_gbm_exact_known_numbers(self):
        m = gbm_exact(100, 0.08, 0.20, 1.0, 0.95)
        self.assertAlmostEqual(m.var, 23.58, places=2)
        self.assertAlmostEqual(m.cvar, 29.52, places=2)

    def test_gbm_exact_matches_simulation(self):
        z = np.random.default_rng(3).standard_normal(2_000_000)
        s_t = 100 * np.exp((0.08 - 0.02) + 0.2 * z)
        h = historical(losses_from_terminal(100, s_t), 0.95)
        e = gbm_exact(100, 0.08, 0.20, 1.0, 0.95)
        self.assertAlmostEqual(h.var, e.var, delta=0.1)
        self.assertAlmostEqual(h.cvar, e.cvar, delta=0.15)


class CoherenceTests(unittest.TestCase):
    def test_var_not_subadditive_but_cvar_is(self):
        single = np.array([0.0] * 9600 + [100.0] * 400)
        total = np.array([0.0] * 9216 + [100.0] * 768 + [200.0] * 16)
        v1 = historical(single, 0.95)
        vs = historical(total, 0.95)
        self.assertEqual(v1.var, 0.0)
        self.assertEqual(vs.var, 100.0)
        self.assertGreater(vs.var, 2 * v1.var)
        self.assertLessEqual(vs.cvar, 2 * v1.cvar)


class BootstrapTests(unittest.TestCase):
    def test_interval_contains_truth_and_is_reproducible(self):
        x = np.random.default_rng(4).standard_normal(5000)
        a = bootstrap_ci(x, 0.95, n_boot=300, seed=9)
        b = bootstrap_ci(x, 0.95, n_boot=300, seed=9)
        self.assertEqual(a, b)
        (v_lo, v_hi), (c_lo, c_hi) = a
        self.assertLess(v_lo, v_hi)
        self.assertLess(v_lo, 1.6449 + 0.1)
        self.assertGreater(v_hi, 1.6449 - 0.1)
        self.assertLess(c_lo, c_hi)

    def test_invalid_parameters(self):
        with self.assertRaises(RiskError):
            bootstrap_ci([1, 2, 3], 0.95, n_boot=5)


class KupiecTests(unittest.TestCase):
    def test_expected_exceedances_not_rejected(self):
        lr, p = kupiec_test(10, 1000, 0.99)
        self.assertAlmostEqual(lr, 0.0, places=9)
        self.assertGreater(p, 0.99)

    def test_too_many_exceedances_rejected(self):
        lr, p = kupiec_test(30, 1000, 0.99)
        self.assertGreater(lr, 3.84)
        self.assertLess(p, 0.001)

    def test_edge_cases_have_no_nan(self):
        for x in (0, 1000):
            lr, p = kupiec_test(x, 1000, 0.99)
            self.assertTrue(np.isfinite(lr) and np.isfinite(p))

    def test_invalid(self):
        with self.assertRaises(RiskError):
            kupiec_test(5, 4, 0.95)


if __name__ == "__main__":
    unittest.main()