# Maya applies to Aster Vale

Maya and the employers in this example are fictional. Compare her [original CV](variants/general-draft/resume.pdf) and [letter](variants/general-draft/cover-letter.pdf) with the [CV](export/resume.pdf) and [letter](export/cover-letter.pdf) tailored to [the payments job](job-description.md).

## Example conversation

**Maya:** I’ve been working on checkout and refunds at Kestrel Commerce. The Aster Vale job asks about performance and reliability. My CV just says I improved API performance.

**Codex:** Do you remember one slow request you investigated? What did you find and what did you change?

**Maya:** Checkout got slower as people added items to their carts. The payment service ran a PostgreSQL query for each item, so I changed it to look up the items in one batch.

**Codex:** Was there a before-and-after measurement?

**Maya:** Yes. We compared p95 checkout API latency using the same measure before and after. It went from 420 milliseconds to 190.

**Codex:** That’s worth putting near the top of your CV. The letter can explain how you found the extra queries. Do you have a separate example about reliability?

**Maya:** Refund requests could time out after we’d already processed them. I added idempotency keys so a retry wouldn’t process the same refund twice. I wrote integration tests for duplicate requests and timeouts.

**Codex:** I’ll use that for the reliability example. Do you have a measured change in duplicate refunds?

**Maya:** No. I can explain what the tests cover, but I don’t have a production number.

**Codex:** Then the letter will describe the change and the tests. I’ll keep the deployment and reconciliation work in your career record so we can lead with those if you apply for platform or data jobs.

## Example review

The payments draft scores **95/100** in this illustrative review.

| Check | Score | Feedback |
| --- | ---: | --- |
| Relevance | 29/30 | Lead with checkout latency and refunds. Keep the Airflow work below those two bullets. |
| Accuracy | 25/25 | The job titles and dates match the source. The refund example makes no claim about a measured drop in duplicates. |
| Evidence | 18/20 | The checkout bullet says what Maya changed and gives the before and after. If she knows the measurement window or traffic conditions, add them to her notes for the interview. |
| Readability | 13/15 | The first bullet is clear at a glance. Trim the profile if space is tight. |
| PDF quality | 10/10 | The CV fits on one A4 page. Its headings, dates and bullets are selectable and read in order. |

## The other applications

| Job | What it asks for | Files |
| --- | --- | --- |
| Platform Engineer at Fictional Vela Infrastructure | CI/CD, safe rollbacks and developer tooling | [CV](variants/platform-engineer/resume.pdf) · [Letter](variants/platform-engineer/cover-letter.pdf) |
| Data Engineer at Fictional Meridian Analytics | SQL, ingestion, validation and reconciliation | [CV](variants/data-engineer/resume.pdf) · [Letter](variants/data-engineer/cover-letter.pdf) |

The [source JSON](application.json) and [other drafts](variants/) work with the [PDF export command](../../docs/DOCUMENT_FORMAT.md).
