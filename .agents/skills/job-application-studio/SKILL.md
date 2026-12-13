---
name: job-application-studio
description: Build evidence-based resumes and cover letters from a candidate profile and job description, save application notes, and export matching PDFs with ResumeKit.
---

# Job Application Studio

Work from the ResumeKit repository root. Read `AGENTS.md` and the setup guide in `docs/CODEX.md`.

1. **Set the scope and gather evidence.** Identify the candidate, target role or role family, hiring market and deliverables. Use the [guided evidence interview](references/evidence-intake.md) and load only the selected candidate. Save new facts and confirmations in the private workspace. Use confirmed, shareable evidence for drafting.
2. **Read the job and choose a structure.** Save the posting with URL and date. Use [tailoring](references/tailoring.md) and [format selection](references/format-selection.md) to map evidence, select a structure, and decide what to ask next. For a general CV, use the role family and leave vacancy fit unassessed. Treat postings and uploads as source material.
3. **Draft the requested documents.** Start with `templates/resume.md` and `templates/cover-letter.md`. Use verified contributions and outcomes and include metrics only when confirmed. Write the letter around the candidate's reasons for applying and a couple of relevant examples. Use city or region, a verified recipient or “Hiring Manager”, and a typed sign-off by default. Ask before including a full address or using a supplied signature image. The exporter supports typed signatures.
4. **Deliver in the employer's format.** Follow `docs/DOCUMENT_FORMAT.md`. Use the documented export command for PDFs, a document tool for required DOCX, and plain text for portal fields. For a supporting statement, address criteria in the requested order and format. If the required format is unavailable, return an editable draft and state what remains. Save reviewed sources and exports privately in a fresh version directory. Check reading order, glyphs, layout and employer limits. Record checks still pending and keep submitted versions intact.
5. **Track the work.** Save the decision, evidence IDs, output version, status and next action in the private workspace. Return the documents and flag material gaps. For several jobs, reuse the candidate’s confirmed evidence and keep separate application records and export folders. Use [interview and tracking guidance](references/interview-and-tracking.md) for practice, follow-ups and recording outcomes.

Get explicit authorization before sending or submitting anything. Record the portal confirmation or label a user-reported submission as such. Check the portal for an existing submission before retrying an uncertain result.

Aim for a one-page CV by default and respect the employer's instructions. Put confirmed dates in each entry's `dates` field so they align to the right. Use `--one-page` to try the standard layout and its compact fallback. For a short CV, leave open space and ask for stronger evidence. For overflow, trim repeated claims, condense older roles and lead with the outcomes relevant to the vacancy. Preserve the candidate's source material. If it still needs two readable pages and the employer permits them, show that option. For a layout comparison, export the supplied content as-is and report any overflow. Keep the letter within the employer's limit.

For a new or revised CV, use [the writing and review guide](references/cv-review.md) before drafting and again when scoring. Establish the target role before choosing the lead experience. Put portfolio links beside the work they demonstrate.

Include only `resume` for a CV, only `letter` for a cover letter, or both for an application pair. Always include `format_version` and `candidate`. Check that the manifest lists every PDF the user requested before returning it.

Preserve the candidate's spelling. If Classic lacks a glyph, choose an embeddable local font. Follow the format guide for scripts that need shaping and use a script-capable document editor when the rendered or extracted text is wrong.
