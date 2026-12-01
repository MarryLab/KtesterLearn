import re
from dataclasses import dataclass


DECISION_PATTERNS = (
    r"\bif\s*\(",
    r"\bcase\b",
    r"\bcatch\s*\(",
    r"\bwhile\s*\(",
    r"\bfor\s*\(",
    r"&&",
    r"\|\|",
)


@dataclass(frozen=True)
class TestBudget:
    max_cases: int
    decision_points: int


def count_decision_points(method_code: str) -> int:
    if not method_code:
        return 0
    return sum(len(re.findall(pattern, method_code)) for pattern in DECISION_PATTERNS)


def estimate_test_budget(
    method_code: str,
    minimum: int,
    maximum: int,
    cases_per_decision: int,
) -> TestBudget:
    minimum = max(1, minimum)
    maximum = max(minimum, maximum)
    points = count_decision_points(method_code)
    estimated = minimum + points * max(1, cases_per_decision)
    return TestBudget(max_cases=min(estimated, maximum), decision_points=points)
