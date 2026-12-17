import unittest
import numpy as np
import pandas as pd

# Import the production module without running its main function.
from scripts.refresh_data import rsi, indicators

class IndicatorTests(unittest.TestCase):
    def test_rsi_is_bounded(self):
        close = pd.Series(np.linspace(10, 30, 60))
        result = rsi(close)
        self.assertTrue(result.dropna().between(0, 100).all())

    def test_indicator_output_requires_history(self):
        frame = pd.DataFrame({
            "Close": np.arange(1, 100, dtype=float),
            "High": np.arange(2, 101, dtype=float),
            "Low": np.arange(0, 99, dtype=float),
            "Volume": np.full(99, 1000.0)
        }, index=pd.date_range("2024-01-01", periods=99))
        self.assertIsNone(indicators(frame))

    def test_indicator_output_has_expected_fields(self):
        close = pd.Series(np.linspace(100, 300, 260))
        frame = pd.DataFrame({
            "Close": close.values,
            "High": close.values + 2,
            "Low": close.values - 2,
            "Volume": np.full(260, 1000.0)
        }, index=pd.date_range("2024-01-01", periods=260))
        result = indicators(frame)
        self.assertIsNotNone(result)
        for key in ("sma20", "sma50", "sma200", "rsi14", "atr14", "return3m", "return6m",
                    "avg_traded_value20_cr", "up_down_volume_ratio20"):
            self.assertIn(key, result)
        # Average traded value = mean(close × volume) / 1 crore.
        expected_turnover = np.mean(close.tail(20).values * 1000) / 1e7
        self.assertAlmostEqual(result["avg_traded_value20_cr"], round(expected_turnover, 3))
        # A monotonic rising series has no down-volume observations, so the ratio is unavailable.
        self.assertIsNone(result["up_down_volume_ratio20"])

if __name__ == "__main__":
    unittest.main()
