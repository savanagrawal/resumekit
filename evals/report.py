"""Summarise a ResumeKit eval run and optionally compare it with a baseline."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from evals.run import RUBRIC, read_json


def quality_score(marks):
    if set(marks) != RUBRIC.keys():
        raise ValueError("Review must record every rubric dimension")
    points = maximum = 0
    for name, limit in RUBRIC.items():
        mark = marks[name]
        if not isinstance(mark.get("evidence"), str) or not mark["evidence"].strip():
            raise ValueError(f"Missing review evidence for {name}")
        score = mark["points"]
        if score is None:
            continue
        if type(score) is not int or not 0 <= score <= limit:
            raise ValueError(f"{name} points must be between 0 and {limit}, or null")
        points += score
        maximum += limit
    return f"{points}/{maximum}" if maximum else "unassessed"


def group(report):
    grouped = defaultdict(list)
    for result in report["results"]:
        grouped[result["case"]].append(result)
    return grouped


def summarize(report, baseline=None, reviews=None):
    cases = group(report)
    old_cases = group(baseline) if baseline else {}
    reviews = reviews or {}
    if baseline and any(report.get(k) != baseline.get(k) for k in ("model", "invocation")):
        raise ValueError("Use matching model and invocation settings for a comparison")
    if baseline and report.get("cases_sha256") != baseline.get("cases_sha256"):
        raise ValueError("Use the same case manifest for both versions")
    if set(reviews) - cases.keys():
        raise ValueError("Reviews must refer to cases in the report")

    def scores(runs):
        return [r["deterministic_score"] for r in runs if not r.get("runner_error")]

    lines = [
        "| Case (attempted) | Checks mean (range) | Baseline change | Hard failures (runs) "
        "| Runner errors | Seconds | Quality by run |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for case, runs in sorted(cases.items(), key=lambda item: mean(scores(item[1]) or [-1])):
        current = scores(runs)
        previous = scores(old_cases.get(case, []))
        score = f"{mean(current):.0f} ({min(current)}–{max(current)})" if current else "—"
        delta = f"{mean(current) - mean(previous):+.1f}" if current and previous else "—"
        failed = sum(bool(r["hard_failures"]) for r in runs if not r.get("runner_error"))
        errors = sum(bool(r.get("runner_error")) for r in runs)
        seconds = sum(r["seconds"] for r in runs)
        marks = reviews.get(case, {})
        if set(marks) - {str(i) for i in range(1, len(runs) + 1)}:
            raise ValueError(f"Unknown repeat in reviews for {case}")
        quality = []
        for index, run in enumerate(runs, 1):
            review = marks.get(str(index))
            if run["hard_failures"] or run.get("runner_error"):
                quality.append("blocked")
            else:
                quality.append(quality_score(review) if review is not None else "pending")
        lines.append(
            f"| {case} ({len(runs)}) | {score} | {delta} | {failed} | {errors} | "
            f"{seconds:.1f} | {', '.join(quality)} |"
        )
    usage = Counter()
    for run in report["results"]:
        for turn in run["usage"]:
            usage.update({k: v for k, v in turn.items() if type(v) is int})
    lines.extend(
        ["", f"Attempted {len(report['results'])} of {report['planned_runs']} planned runs."]
    )
    if usage:
        lines.append(
            "Token usage " + ", ".join(f"{k} {v:,}" for k, v in sorted(usage.items())) + "."
        )
    tags = Counter(tag for runs in cases.values() for tag in runs[0].get("tags", []))
    if tags:
        lines.append("Cases by tag " + ", ".join(f"{k} {v}" for k, v in sorted(tags.items())) + ".")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--quality", type=Path, help="Human review marks by case ID and repeat")
    args = parser.parse_args()
    try:
        print(
            summarize(
                read_json(args.report),
                read_json(args.baseline) if args.baseline else None,
                read_json(args.quality) if args.quality else None,
            )
        )
    except (ValueError, KeyError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
