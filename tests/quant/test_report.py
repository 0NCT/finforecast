import unittest

import matplotlib
matplotlib.use("Agg")
import numpy as np
from matplotlib.figure import Figure

from core.quant.report import analyze, demo_prices, format_report
from core.quant.report_plot import draw_report
from core.quant.returns import DataError


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.names, cls.prices = demo_prices()
        cls.rep = analyze(cls.prices, cls.names, n_paths=1000, n_random=300)

    def test_weights_are_a_long_only_portfolio(self):
        w = self.rep.weights
        self.assertAlmostEqual(w.sum(), 1.0, places=8)
        self.assertTrue(np.all(w >= -1e-9))

    def test_risk_measures_are_ordered(self):
        self.assertGreaterEqual(self.rep.cvar, self.rep.var)
        lo, hi = self.rep.var_ci
        self.assertLessEqual(lo, hi)

    def test_percentile_fan_is_monotone(self):
        q = self.rep.percentiles
        self.assertTrue(np.all(np.diff(q, axis=0) >= -1e-9))
        self.assertTrue(np.allclose(q[:, 0], self.rep.capital))

    def test_probability_and_pvalue_in_range(self):
        self.assertTrue(0 <= self.rep.prob_loss <= 1)
        self.assertIsNotNone(self.rep.kupiec)
        self.assertTrue(0 <= self.rep.kupiec[1] <= 1)

    def test_var_scales_linearly_with_capital(self):
        a = analyze(self.prices, self.names, capital=1e6, n_paths=500, n_random=50, seed=1)
        b = analyze(self.prices, self.names, capital=3e6, n_paths=500, n_random=50, seed=1)
        self.assertAlmostEqual(b.var, 3 * a.var, delta=1e-6 * abs(a.var) + 1e-6)

    def test_reproducible(self):
        a = analyze(self.prices, self.names, n_paths=400, n_random=50, seed=5)
        b = analyze(self.prices, self.names, n_paths=400, n_random=50, seed=5)
        self.assertEqual(a.var, b.var)

    def test_text_mentions_key_numbers(self):
        text = format_report(self.rep)
        for word in ("VaR", "CVaR", "Купика", "портфель"):
            self.assertIn(word, text)

    def test_falls_back_when_no_asset_beats_risk_free(self):
        rep = analyze(self.prices, self.names, risk_free=5.0, n_paths=300, n_random=30)
        self.assertTrue(rep.used_fallback)
        self.assertAlmostEqual(rep.weights.sum(), 1.0, places=8)

    def test_rejects_bad_input(self):
        with self.assertRaises(DataError):
            analyze(self.prices[:, :1], self.names[:1])
        with self.assertRaises(DataError):
            analyze(self.prices, self.names[:2])
        with self.assertRaises(ValueError):
            analyze(self.prices, self.names, capital=-5)

    def test_short_history_skips_backtest(self):
        rep = analyze(self.prices[:60], self.names, n_paths=300, n_random=30)
        self.assertIsNone(rep.kupiec)


class PlotTests(unittest.TestCase):
    def test_draw_report_makes_four_axes_and_can_redraw(self):
        names, prices = demo_prices()
        rep = analyze(prices, names, n_paths=500, n_random=100)
        fig = Figure(figsize=(9, 6))
        draw_report(fig, rep)
        draw_report(fig, rep)
        self.assertGreaterEqual(len(fig.axes), 4)


if __name__ == "__main__":
    unittest.main()
