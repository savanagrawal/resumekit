# Working on ResumeKit

- For application work, follow [the application skill](.agents/skills/job-application-studio/SKILL.md).
- Store real candidate files and outputs in ignored `private/` or a separate private workspace. Use fictional data in commits, examples, tests and issue reports.
- Keep the repo usable from an independent clone. Use relative paths and keep private skill collections out of the source.
- Run `python -m unittest discover -s tests -v` after exporter changes and `python scripts/check_public_files.py` before committing. Render and inspect PDFs after layout changes.
