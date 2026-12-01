import unittest

from evaluations.usage_statistics import calculate_usage_summary


class UsageStatisticsTest(unittest.TestCase):
    def test_weekend_uses_off_peak_price(self):
        summary = calculate_usage_summary([
            {
                "timestamp": "2026-11-29 10:00:00",
                "model": "deepseek-flash",
                "prompt_tokens": 1_000_000,
                "cached_tokens": 0,
                "completion_tokens": 1_000_000,
                "total_tokens": 2_000_000,
            }
        ])
        self.assertEqual(summary["cost_cny"], 5.0)

    def test_weekday_peak_uses_peak_price(self):
        summary = calculate_usage_summary([
            {
                "timestamp": "2026-11-30 10:00:00",
                "model": "deepseek-flash",
                "prompt_tokens": 1_000_000,
                "cached_tokens": 0,
                "completion_tokens": 1_000_000,
                "total_tokens": 2_000_000,
            }
        ])
        self.assertEqual(summary["cost_cny"], 10.0)


if __name__ == "__main__":
    unittest.main()
