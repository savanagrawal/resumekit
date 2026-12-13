# Private workspace

The local, unencrypted database defaults to the ignored `private/workspace.sqlite3`. Pass `--db <path>` before the subcommand to use another private location.

Pass `--input <file>` or `--input -` for stdin. Use stable lowercase IDs. Reusing an ID adds a revision for that candidate.

## Record examples

Candidate:

```json
{"candidate_id":"fictional-maya","display_name":"Maya Chen","target":"Software engineering","market":"UK"}
```

Evidence:

```json
{
  "candidate_id":"fictional-maya","id":"checkout-latency","kind":"employment",
  "context":"Checkout API performance",
  "contribution":"Batched per-item PostgreSQL lookups",
  "scope":"Checkout payment service","outcome":"p95 latency fell from 420 ms to 190 ms",
  "source":"Candidate confirmation, Dec 2026","status":"confirmed","shareable":true
}
```

Application:

```json
{
  "candidate_id":"fictional-maya","id":"aster-vale","employer":"Aster Vale Technologies",
  "role":"Software Engineer, Payments","status":"drafting","evidence_ids":["checkout-latency"],
  "next_action":"Check the cover letter against the job posting",
  "document_version":"v001","deadline":"2027-01-15T17:00:00Z"
}
```

Evidence kinds: `employment`, `study`, `project`, `volunteering`, `independent`, `other`. Evidence can be `pending`, `confirmed`, or `disputed`. Use `shareable: false` for information excluded from applications. Application states: `planning`, `drafting`, `ready`, `submitted`, `interview`, `offer`, `closed`, `withdrawn`. For submitted, interview and offer records include `submitted_on`, `document_version` and `submission_source`. Keep the actual files and confirmation separately under the private application folder.

```sh
resumekit-workspace save candidate --input private/profile.json
resumekit-workspace save evidence --input private/evidence.json
resumekit-workspace show evidence --candidate fictional-maya --usable
resumekit-workspace save application --input private/application-record.json
resumekit-workspace show application --candidate fictional-maya --id aster-vale --history
```

The `--usable` view shows current confirmed, shareable evidence. Mark reviewed packages `ready` with a document version and evidence IDs to pin those revisions. Use a new version to revise an application. Keep submitted files and interview notes in the private application folder.

## Format recommendation

```json
{"profession":"technology","stage":"experienced","relevant_history":true,"page_limit":1}
```

Run `resumekit-workspace format --input private/format.json`. Available stages are `first-job`, `student`, `internship`, `experienced`, `career-change`, `returner` and `founder`. Use `profession` from the [format rules](../src/resumekit/formats.py). Optional fields are `relevant_history`, `recent_education`, `relevant_projects`, `relevant_activities`, `spread_evidence`, `page_limit` and `deliverable`. Explicit deliverables include `cv`, `academic-cv`, `portfolio`, `application-form` and `supporting-statement`. The recommendation keeps an employer's page limit separate from ResumeKit's suggested page target.
