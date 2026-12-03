# AI Evaluation QA

A Python command-line tool for auditing human-scored AI response evaluations
and reporting rubric outcomes. The demo uses fictional models and synthetic data.

## Run

Requires Python 3.10 or later. No third-party dependencies.

```sh
python evaluate.py examples/reviews.jsonl --format markdown
python evaluate.py examples/reviews.jsonl > report.json
python -m unittest -v
```

Use `--strict` to return exit status 1 when any row is rejected. The report is
still printed. Input or usage errors return status 2.

## Input and scoring

Provide one JSON object per line. Each needs a unique `evaluation_id`, a
`model`, a short `rationale`, and a `scores` object. Each score is an integer
from 1 (major problem) to 5 (fully meets the criterion). The rubric covers
factuality against a reference, instruction following against the prompt,
and clarity for the intended reader. Human reviewers assign the scores
using the prompt, response and reference evidence outside the tool.

Missing fields, empty lines, invalid scores and malformed records are
reported with line numbers and rejection codes. The first valid occurrence
of an ID wins. Subsequent valid occurrences are excluded as duplicates.
Input IDs and rationales stay out of generated reports.

## KPIs

- Valid rate = valid rows / all physical input rows.
- Pass rate = passing valid rows / valid rows. All three scores must be at least 4.
- Criterion mean = sum of valid scores / valid rows, overall and by model.
- An empty denominator yields JSON null or an em dash in Markdown.

The sample contains 5 rows. Three are valid (60%), two of those pass (66.7%),
and the factuality mean is 11/3. The row with a factuality score of 2 fails
even with scores of 5 on both other criteria. A score of 6 and a duplicate
ID are rejected before KPI calculation.

## Design and limitations

The CLI streams the input, tracks IDs in a set and groups accepted scores by
model in a dictionary. The report retains scores and issues in memory, so
memory scales linearly with input size. Reports contain model labels, counts,
and line numbers. Use neutral labels when sharing reports publicly.

The tool summarizes supplied ratings. Comparing models requires comparable
examples and consistent scoring. The sample demonstrates the calculations
with deliberately small, unmatched groups.


## Duplicate ID test

I ran the duplicate ID test on Windows, then temporarily disabled the duplicate check in a local copy. The test failed because the report included both `demo` and `other`, when only `demo` should appear. I restored the check and ran the full suite again. All 9 tests passed.
