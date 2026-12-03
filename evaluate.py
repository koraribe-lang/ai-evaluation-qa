"""Validate human-scored model evaluations and summarize rubric outcomes."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

CRITERIA = ("factuality", "instruction_following", "clarity")
PASS_SCORE = 4


def validate(row):
    if not isinstance(row, dict):
        return "invalid_record"
    for field in ("evaluation_id", "model", "rationale"):
        if not isinstance(row.get(field), str) or not row[field].strip():
            return "invalid_" + field
    scores = row.get("scores")
    if not isinstance(scores, dict) or scores.keys() != set(CRITERIA):
        return "invalid_rubric"
    if any(type(value) is not int or not 1 <= value <= 5
           for value in scores.values()):
        return "invalid_score"
    return None


def summarize(scores):
    if not scores:
        return {"count": 0, "pass_count": 0, "pass_rate": None,
                "criterion_means": {criterion: None for criterion in CRITERIA}}
    passes = sum(all(score >= PASS_SCORE for score in row.values())
                 for row in scores)
    return {
        "count": len(scores),
        "pass_count": passes,
        "pass_rate": passes / len(scores),
        "criterion_means": {
            criterion: mean(row[criterion] for row in scores)
            for criterion in CRITERIA
        },
    }


def evaluate(lines):
    seen = set()
    models = defaultdict(list)
    accepted = []
    issues = []
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
        except (ValueError, RecursionError):
            issues.append({"line": number, "code": "invalid_json"})
            continue
        issue = validate(row)
        if issue is None:
            evaluation_id = row["evaluation_id"].strip()
            if evaluation_id in seen:
                issue = "duplicate_id"
            else:
                seen.add(evaluation_id)
                scores = row["scores"]
                accepted.append(scores)
                models[row["model"].strip()].append(scores)
        if issue is not None:
            issues.append({"line": number, "code": issue})

    total = len(accepted) + len(issues)
    return {
        "threshold_per_criterion": PASS_SCORE,
        "quality": {
            "rows": total,
            "valid": len(accepted),
            "rejected": len(issues),
            "valid_rate": len(accepted) / total if total else None,
            "rejections_by_code": dict(sorted(Counter(
                issue["code"] for issue in issues
            ).items())),
            "issues": issues,
        },
        "overall": summarize(accepted),
        "by_model": {name: summarize(models[name]) for name in sorted(models)},
    }


def markdown(report):
    quality = report["quality"]
    lines = [
        "# AI Evaluation Quality Report",
        "",
        f"Rows: {quality['rows']} | Valid: {quality['valid']} | Rejected: {quality['rejected']}",
        f"Valid rate: {percent(quality['valid_rate'])}",
        f"Passing requires at least {PASS_SCORE}/5 on every criterion.",
        "",
        "| Scope | Model | Valid | Passed | Pass rate | Factuality | Instruction following | Clarity |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for scope, name, summary in [
        ("Overall", "—", report["overall"]),
        *(("Model", escape_cell(name), summary)
          for name, summary in report["by_model"].items()),
    ]:
        means = ["—" if score is None else f"{score:.2f}"
                 for score in summary["criterion_means"].values()]
        cells = [scope, name, str(summary["count"]), str(summary["pass_count"]),
                 percent(summary["pass_rate"]), *means]
        lines.append("| " + " | ".join(cells) + " |")
    if quality["issues"]:
        lines.extend(["", "## Rejected rows", ""])
        lines.extend(f"- Line {item['line']}: `{item['code']}`"
                     for item in quality["issues"])
    return "\n".join(lines)


def percent(value):
    return "—" if value is None else f"{value:.1%}"


def escape_cell(value):
    return (value.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace("|", "&#124;")
            .replace("\\", "&#92;").replace("`", "&#96;")
            .replace("\r", " ").replace("\n", " "))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON Lines with one evaluation per line")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("--strict", action="store_true", help="Exit 1 after reporting rejected rows")
    args = parser.parse_args()
    try:
        with args.input.open(encoding="utf-8-sig") as source:
            report = evaluate(source)
    except (OSError, UnicodeError) as error:
        parser.error(f"Could not read input: {error}")
    print(markdown(report) if args.format == "markdown"
          else json.dumps(report, indent=2, allow_nan=False))
    return int(args.strict and report["quality"]["rejected"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
