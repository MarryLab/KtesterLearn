import unittest

from procedure.generation_budget import count_decision_points, estimate_test_budget
from procedure.generate_code import FormattedTestcase


class GenerationBudgetTest(unittest.TestCase):
    def test_counts_branch_like_constructs(self):
        method = """
        if (value > 0 && enabled) {
            switch (kind) {
                case A: return 1;
                case B: return 2;
            }
        }
        try {
            return value > 1 ? 3 : 4;
        } catch (Exception ignored) {
            return 5;
        }
        """
        self.assertGreaterEqual(count_decision_points(method), 5)

    def test_budget_is_bounded(self):
        self.assertEqual(
            estimate_test_budget("if (a) {}", 12, 40, 1).max_cases,
            13,
        )
        self.assertEqual(estimate_test_budget("", 12, 40, 1).max_cases, 12)
        self.assertEqual(
            estimate_test_budget("if (a) { if (b) {} }", 12, 40, 1).max_cases,
            14,
        )

    def test_case_merge_honors_budget(self):
        cases = FormattedTestcase()
        group = {
            "group": "sample",
            "cases": [
                {
                    "input": [{"parameter": "value", "value": str(index)}],
                    "expected": "ok",
                    "description": "sample",
                }
                for index in range(10)
            ],
        }
        cases.merge_test_cases([group], max_cases=4)
        self.assertEqual(len(cases.to_list()[0]["cases"]), 4)


if __name__ == "__main__":
    unittest.main()
