# Evaluations

The December 2026 pilot recorded a passing live Codex run for each of 18 fictional cases, spanning 12 profession families and seven career stages. It covered first CVs, style references, dense one-page CVs, cover letters, academic CVs, anonymous statements and corrected evidence. Some cases were rerun after harness fixes.

The [case file](cases.json) lists every check. Results measure the workflow on those fixtures. Writing quality has a separate review score. The [pilot data](results/pilot.csv) contains one selected passing run per case, including turns and elapsed Codex time. It describes this pilot, not a speed benchmark or first-attempt pass rate.

## Run the suite

Install with `python -m pip install -e '.[dev]'`. Live runs use your signed-in Codex CLI and its usage limits. CI uses a scripted agent without credentials.

```sh
python -m evals.run --list --suite all
python -m evals.run --live --suite all
python -m evals.run --live --case revisit-application --repeat 3
python -m evals.report tmp/evals/<run>/report.json
```

Reports and traces go to ignored `tmp/evals/`. Use `--discover` for implicit skill selection or `--case-file` for additional fictional cases. For a baseline, use `--project <checkout>` with matching cases and model, then compare reports with `evals.report --baseline <report>`.

## Review writing quality

Pass `--quality <file>` to the report command. The JSON maps case ID to repeat number as a string, then rubric key to `{"points": 0, "evidence": "Transcript turn or artifact passage"}`. Use `null` points and a reason when a criterion falls outside the case.

| Criterion | Points |
| --- | ---: |
| Intake and questioning (`intake`) | 20 |
| Accuracy, ownership and privacy (`evidence`) | 25 |
| Structure and vacancy fit (`format`) | 20 |
| Writing and relevance (`writing`) | 20 |
| Verified delivery and next actions (`delivery`) | 15 |
