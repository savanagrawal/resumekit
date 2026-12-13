# Use ResumeKit in Codex

1. Clone ResumeKit and open the repository folder as a project in Codex. The [skill](../.agents/skills/job-application-studio/SKILL.md) is already in the repo’s `.agents/skills/` directory.
2. Start a new Codex conversation. Select `$job-application-studio` in the composer or ask Codex to read the skill.
3. Share your CV or career notes and the job posting. Codex asks follow-up questions and drafts the application. Install the commands below once per clone for PDF exports and saved records.

The skill runs through the conversation. Codex calls the local `resumekit` exporter and `resumekit-workspace` when needed. In a new thread, open the same working folder to reuse its saved evidence.

## Several jobs from one profile

Paste the job descriptions together and ask:

> Use my saved candidate profile. For each posting, select the relevant confirmed evidence, write a tailored CV and cover letter, review both, and export them to separate job folders. Show me each PDF pair, the key evidence gap and the next action.

Codex drafts and reviews each pair, then passes the reviewed content to the local PDF exporter. Follow-up questions and model response times vary by application. The [private workspace](WORKSPACE.md) keeps evidence, revisions and application status.

In a local macOS test, three one-page CV and cover-letter pairs exported in a median 0.52 seconds over five trials. Each trial ran the CLI once per job from prepared fictional JSON. The timing covers PDF export, extracted text and manifests.

## Install the PDF commands

From the repo root with Python 3.10 or later:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

On Windows PowerShell, use `py -3 -m venv .venv` and `.venv\Scripts\Activate.ps1` for the first two commands. Try the [sample export](DOCUMENT_FORMAT.md).

You can ask Codex to run this setup for you. If its shell cannot find the commands, it can call them directly from `.venv/bin/` on macOS or Linux or `.venv\Scripts\` on Windows.
