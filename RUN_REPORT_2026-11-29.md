# KTester DeepSeek Baseline Run

Run date: 2026-11-29

## Environment

- Java: OpenJDK 17.0.12
- Maven: 3.9.16
- Python: 3.13.14
- LLM: `deepseek-flash`, thinking mode disabled
- Dataset: 10 projects, 111 focal methods, 61 unique classes
- Project index: reused from `data/project_index`; not rebuilt
- Existing `evaluation/` directory was backed up before the run

## API Usage

| Metric | Value |
|---|---:|
| API calls | 763 |
| Input tokens | 5,051,251 |
| Cached input tokens | 985,468 |
| Output tokens | 2,723,560 |
| Total tokens | 7,774,811 |
| Cache hit rate | 19.51% |
| Actual cost | 15.9455 CNY |

The run was on Sunday, so all calls used DeepSeek off-peak pricing.

## Generation

- 111 test classes were generated.
- 81 methods entered the first LLM repair.
- 67 methods entered the second repair.
- 60 methods reached the third repair.
- Generation and repair took about 37.3 minutes.
- The generation log contains 235 compilation failures across repair attempts.

## Coverage Results

| Project | Methods | Compile errors | Test cases | Passed | Instruction coverage | Branch coverage |
|---|---:|---:|---:|---:|---:|---:|
| batch-processing-gateway | 6 | 1 | 214 | 151 | 69.17% | 72.33% |
| commons-cli | 2 | 0 | 86 | 86 | 100.00% | 100.00% |
| commons-codec | 18 | 0 | 1090 | 918 | 87.33% | 85.67% |
| commons-collections | 14 | 1 | 531 | 504 | 83.79% | 79.36% |
| commons-csv | 6 | 1 | 228 | 141 | 74.33% | 74.17% |
| datafaker | 6 | 0 | 187 | 175 | 92.50% | 93.33% |
| gson | 20 | 4 | 719 | 530 | 75.95% | 73.35% |
| jdom2 | 21 | 1 | 750 | 532 | 85.95% | 82.52% |
| ruler | 16 | 5 | 678 | 405 | 52.19% | 47.00% |
| windward | 2 | 0 | 107 | 107 | 99.50% | 96.50% |

Overall:

- Compile pass rate: 87.69%
- Execution pass rate: 77.32%
- Average instruction coverage: 78.55%
- Average branch coverage: 76.01%
- Correct-test instruction coverage: 73.85%
- Correct-test branch coverage: 70.40%
- Total generated test cases: 4,590
- Total passed test cases: 3,549

## Storage

- Final `evaluation/` size: 611.21 MB
- JaCoCo HTML: 541 MB
- JaCoCo CSV: 3.33 MB
- HTML is roughly 88.5% of the run directory.

## Innovations Added

### Adaptive generation budget

`code/procedure/generation_budget.py` estimates the number of decision points in a
focal method and limits generated test cases to a configurable range. The current
policy is `12 + decision_points`, capped at 40.

Applying this cap to the baseline output would reduce test cases from 4,590 to
2,976, a 35.16% reduction in generated tests.

### Compact coverage reports

KTester now parses method-level coverage directly from JaCoCo XML. XML and CSV are
saved by default, while HTML is optional. In a single-method validation, two HTML
report trees used 3,812 KB, while two XML reports and two CSV files used 1,123 KB.

### Usage accounting

Every model response is recorded in `evaluation/llm_usage.jsonl`. The new
`evaluation.py --operation usage` command produces `evaluation/usage_summary.json`
with token totals, cache hit rate, and model cost.

## Remaining Bottlenecks

1. Test over-generation remains the main cost driver.
2. Rule-based import repair can remove needed static imports.
3. The Java repair merger often rejects partial DeepSeek responses.
4. Ruler and Gson have the lowest compile pass rates.
5. Baselines still use the older HTML reporting path.

## Reproduction

```powershell
$env:JAVA_HOME = "D:\JDK_17\jdk-17.0.12_windows-x64_bin\jdk-17.0.12"
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
cd E:\KTester-main\code
..\.venv\Scripts\python.exe preparation.py -W
..\.venv\Scripts\python.exe generate_unit_test.py -F ..\logs\generation.log
..\.venv\Scripts\python.exe evaluation.py --operation coverage -F ..\logs\coverage.log
..\.venv\Scripts\python.exe evaluation.py --operation usage
```
