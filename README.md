# ResumeKit

![ResumeKit logo](docs/assets/resumekit-mark.svg)

[![MIT license](docs/assets/mit-license.svg)](LICENSE)
[![CI status](https://github.com/savanagrawal/resumekit/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/savanagrawal/resumekit/actions/workflows/ci.yml)

**An open-source resume and cover letter builder for Codex.**

Share your CV or career notes and a job description. ResumeKit asks about gaps, drafts a CV and cover letter for the role, then exports both as PDFs with selectable text. Reuse your confirmed experience for the next application.

[Quick start](#try-it) · [Three-job demo](#applying-for-more-than-one-job) · [Test results](#test-results)

## See an application

Maya Chen is a software engineer applying to the payments team at Aster Vale Technologies, a fictional multinational. Here’s what she’d send.

| [One-page CV (PDF)](examples/fictional-application/export/resume.pdf) | [Cover letter (PDF)](examples/fictional-application/export/cover-letter.pdf) |
| --- | --- |
| ![Maya Chen’s full software engineering CV](examples/fictional-application/export/resume-preview.png) | ![Maya Chen’s cover letter for the payments team at Aster Vale](examples/fictional-application/export/cover-letter-preview.png) |

[Job posting and example conversation](examples/fictional-application/README.md)

### What changed in the draft?

Maya’s first CV said, “Improved the performance of the checkout API.”

**Codex:** What did you change, and how did you measure it?

**Maya:** We ran a PostgreSQL query for each item in the cart. I batched the lookups, and p95 checkout latency fell from 420 ms to 190 ms.

That became this bullet:

> Cut p95 checkout API latency from 420 ms to 190 ms by batching PostgreSQL queries in the payment service.

The letter had room for the story behind the number, including how Maya found the query running once per cart item.

![Before and after excerpts from Maya’s CV and cover letter](examples/fictional-application/before-after.png)

**Sample review: 95/100.** Lead with the checkout result. Before an interview, check how long the team measured latency and whether traffic was similar before and after the change.

[Original CV](examples/fictional-application/variants/general-draft/resume.pdf) · [Original letter](examples/fictional-application/variants/general-draft/cover-letter.pdf) · [Full score breakdown](examples/fictional-application/README.md#example-review)

### Applying for more than one job?

Maya used the same work history for three applications. For payments she led with checkout latency. For platform engineering she led with deployment time. For data engineering she led with payment reconciliation. Her past job titles and dates stayed the same.

![Animated demo showing Maya’s original CV and the tailored CV and cover letter for each of three jobs](examples/fictional-application/three-job-demo.gif)

[Follow the walkthrough in Codex](examples/fictional-application/README.md#try-the-same-workflow) · [See the static diagram](examples/fictional-application/one-profile-three-jobs.png)

| Role | Files |
| --- | --- |
| Software Engineer, Payments | [CV](examples/fictional-application/export/resume.pdf) · [Letter](examples/fictional-application/export/cover-letter.pdf) |
| Platform Engineer | [CV](examples/fictional-application/variants/platform-engineer/resume.pdf) · [Letter](examples/fictional-application/variants/platform-engineer/cover-letter.pdf) |
| Data Engineer | [CV](examples/fictional-application/variants/data-engineer/resume.pdf) · [Letter](examples/fictional-application/variants/data-engineer/cover-letter.pdf) |

## What’s included

- **CV writing.** Start from notes, an old CV or a reference. Turn real examples into bullets with one point each. Aim for one line when it reads well.
- **Format and job fit.** Choose a chronological, hybrid, skills-based, academic or portfolio CV. See where you meet the job criteria and what you still need to confirm.
- **Review and ATS checks.** Get a score with specific edits. Check that headings, dates and bullets survive PDF text extraction and read in order. Employer ATS behaviour varies.
- **Exports.** Make a CV, a cover letter or both in A4 or US Letter. Prepare a supporting statement or portal response when the job asks for one.
- **Private workspace.** Save confirmed facts, drafts, deadlines and application history locally. Use the submitted version to prepare for interviews or draft a follow-up.

## Test results

All 18 fictional pilot cases had a passing run. They covered 12 kinds of work, seven career stages and cases such as writing a first CV, keeping another candidate’s details out of a draft, and preserving every word of a dense CV.

![Pilot results by suite and elapsed time. Twelve starter and six extended cases passed. Each dot is one selected Codex run, grouped by number of turns.](examples/evaluation/pilot-results.png)

The chart shows elapsed Codex time per case, including any follow-up turn. [How the tests work and how to rerun them](evals/README.md).

## Try it

Clone this repo and open the folder in Codex. Select `$job-application-studio` in the composer, then paste:

> Use ResumeKit. Ask me for my CV or career history and the job posting. Draft a CV and cover letter for the role, ask about anything you can’t verify, then review and export both PDFs.

[Setup](docs/CODEX.md) · [PDF export](docs/DOCUMENT_FORMAT.md) · [CV writing guide](.agents/skills/job-application-studio/references/cv-review.md) · [MIT](LICENSE)
