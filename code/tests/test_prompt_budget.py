import unittest

from tools.prompt_generator import PromptGenerator


class PromptBudgetTest(unittest.TestCase):
    def test_case_prompt_contains_adaptive_limit(self):
        generator = PromptGenerator("./templates", ["condition4case"])
        prompt = generator.generate_single(
            "condition4case",
            {
                "method_name": "sample(int)",
                "class_name": "Sample",
                "class_code": "class Sample {}",
                "max_test_cases": 17,
            },
        )
        self.assertIn("at most 17 unique test cases", prompt)


if __name__ == "__main__":
    unittest.main()
