# ResumeKit walkthrough: one CV, three job applications

Maya and the employers in this example are fictional. Compare her [original CV](variants/general-draft/resume.pdf) and [letter](variants/general-draft/cover-letter.pdf) with the [CV](export/resume.pdf) and [letter](export/cover-letter.pdf) tailored to [the payments job](job-description.md).

## Try the same workflow

Open ResumeKit in Codex and [set up the PDF commands](../../docs/CODEX.md#install-the-pdf-commands). Select `$job-application-studio` in the composer, then use the [original CV](variants/general-draft/resume.pdf) and paste this prompt:

> Use Maya Chen’s fictional CV to prepare three separate applications. For Aster Vale, focus on checkout performance and reliable refund retries. For Vela Infrastructure, focus on CI/CD and rollback checks. For Meridian Analytics, focus on SQL ingestion, validation and reconciliation. Ask me to confirm details missing from the CV. Keep her past titles and dates, then review and export a CV and cover letter for each job.

Use the conversation below for the checkout and refund questions. For the other two jobs, Maya confirms that she moved two services to GitHub Actions and brought deployments from 18 minutes to 7, and that her Airflow job reconciled 120,000 payment records a day. The separately saved facts let Codex reuse the same evidence in later chats.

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

## Compare the three applications

| Job | What leads the CV | What the letter explains | Finished PDFs |
| --- | --- | --- | --- |
| Software Engineer, Payments at Aster Vale | p95 checkout latency fell from 420 ms to 190 ms | How Maya found the extra database queries and tested refund retries | [CV](export/resume.pdf) · [Cover letter](export/cover-letter.pdf) |
| Platform Engineer at Vela Infrastructure | Deployments went from 18 minutes to 7 | The rollback checks, alerts and runbook behind the change | [CV](variants/platform-engineer/resume.pdf) · [Cover letter](variants/platform-engineer/cover-letter.pdf) |
| Data Engineer at Meridian Analytics | An Airflow job reconciled 120,000 records a day | How Maya flagged unmatched transactions and validated CSV imports | [CV](variants/data-engineer/resume.pdf) · [Cover letter](variants/data-engineer/cover-letter.pdf) |

Each version keeps Maya’s two past jobs and their dates. The opening and first bullet change with the vacancy. The letter adds context about the work.

[Watch the demo](three-job-demo.gif) · [See the static diagram](one-profile-three-jobs.png) · [Read the payments vacancy](job-description.md)

## Re-export the exact examples

The demo uses the checked-in PDFs. To reproduce those files from the reviewed drafts, run these commands from the repo root after setup:

```sh
resumekit --input examples/fictional-application/application.json --output tmp/demo/payments
resumekit --input examples/fictional-application/variants/platform-engineer.json --output tmp/demo/platform
resumekit --input examples/fictional-application/variants/data-engineer.json --output tmp/demo/data
```

Use new output folders on subsequent runs. Each folder includes the PDFs, extracted text and an export manifest.
