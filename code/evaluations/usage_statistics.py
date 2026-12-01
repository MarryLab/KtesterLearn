import json
import logging
import os
from datetime import datetime, time

import tools.io_utils as io_utils
from settings import LLMSettings


FLASH_PRICES = {
    "cache_hit": {False: 1.0, True: 2.0},
    "input": {False: 1.0, True: 2.0},
    "output": {False: 4.0, True: 8.0},
}

PRO_PRICES = {
    "cache_hit": {False: 4.5, True: 9.0},
    "input": {False: 4.5, True: 9.0},
    "output": {False: 13.5, True: 27.0},
}


def is_peak_time(timestamp: datetime) -> bool:
    if timestamp.weekday() >= 5:
        return False
    current = timestamp.time()
    return time(9, 0) <= current < time(12, 0) or time(14, 0) <= current < time(18, 0)


def calculate_usage_summary(usage_records: list[dict]) -> dict:
    totals = {
        "calls": 0,
        "prompt_tokens": 0,
        "cached_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "cost_cny": 0.0,
    }
    for record in usage_records:
        prompt_tokens = int(record.get("prompt_tokens", 0))
        cached_tokens = min(int(record.get("cached_tokens", 0)), prompt_tokens)
        completion_tokens = int(record.get("completion_tokens", 0))
        totals["calls"] += 1
        totals["prompt_tokens"] += prompt_tokens
        totals["cached_tokens"] += cached_tokens
        totals["completion_tokens"] += completion_tokens
        totals["total_tokens"] += int(record.get("total_tokens", prompt_tokens + completion_tokens))

        timestamp = datetime.strptime(record["timestamp"], "%Y-%m-%d %H:%M:%S")
        peak = is_peak_time(timestamp)
        prices = PRO_PRICES if "pro" in record.get("model", "") else FLASH_PRICES
        totals["cost_cny"] += (
            (prompt_tokens - cached_tokens) / 1_000_000 * prices["input"][peak]
            + cached_tokens / 1_000_000 * prices["cache_hit"][peak]
            + completion_tokens / 1_000_000 * prices["output"][peak]
        )

    prompt_tokens = totals["prompt_tokens"]
    totals["cache_hit_rate"] = (
        totals["cached_tokens"] / prompt_tokens if prompt_tokens else 0.0
    )
    totals["cost_cny"] = round(totals["cost_cny"], 4)
    return totals


def write_usage_summary(usage_log: str = LLMSettings.USAGE_LOG) -> dict:
    logger = logging.getLogger(__name__)
    records = []
    try:
        with open(usage_log, "r", encoding="utf-8") as usage_file:
            for line in usage_file:
                if line.strip():
                    records.append(json.loads(line))
    except FileNotFoundError:
        logger.warning(f"Usage log not found: {usage_log}")

    summary = calculate_usage_summary(records)
    summary["first_call"] = records[0]["timestamp"] if records else None
    summary["last_call"] = records[-1]["timestamp"] if records else None
    output_path = os.path.join(os.path.dirname(usage_log), "usage_summary.json")
    io_utils.write_json(output_path, summary)
    return summary
