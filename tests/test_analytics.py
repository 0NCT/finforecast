import unittest
from core.analytics import moving_average, category_shares, linear_regression, forecast_next


class AnalyticsTests(unittest.TestCase):
    def test_moving_average(self):
        self.assertEqual(moving_average([10, 20, 30, 40], 2), [10, 15, 25, 35])

    def test_moving_average_bad_window(self):
        with self.assertRaises(ValueError):
            moving_average([1], 0)

    def test_zero_days_are_kept(self):
        self.assertEqual(moving_average([0, 0, 30], 3), [0, 0, 10])

    def test_shares_sum_to_100(self):
        data = [{"category": c, "amount": 1} for c in "abc"]
        self.assertAlmostEqual(sum(category_shares(data).values()), 100.0)

    def test_shares_ignore_income(self):
        data = [{"category": "food", "amount": 50, "type": "expense"},
                {"category": "salary", "amount": 999, "type": "income"}]
        self.assertEqual(category_shares(data), {"food": 100.0})

    def test_shares_empty(self):
        self.assertEqual(category_shares([]), {})

    def test_negative_expense(self):
        with self.assertRaises(ValueError):
            category_shares([{"category": "x", "amount": -1}])

    def test_regression_line(self):
        slope, intercept = linear_regression([100, 200, 300])
        self.assertAlmostEqual(slope, 100)
        self.assertAlmostEqual(intercept, 100)

    def test_forecast(self):
        self.assertAlmostEqual(forecast_next([100, 200, 300]), 400)

    def test_forecast_not_enough_data(self):
        self.assertIsNone(forecast_next([100]))

    def test_forecast_not_negative(self):
        self.assertEqual(forecast_next([100, 50, 10]), 0.0)


if __name__ == "__main__":
    unittest.main()