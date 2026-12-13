# Export PDFs

After [setup](CODEX.md#install-the-pdf-commands), try a fictional CV and cover letter.

```sh
resumekit --input examples/fictional-application/application.json --output tmp/demo-v001
```

Copy the [sample JSON](../examples/fictional-application/application.json) into `private/` for real work and set `fictional` to `false`. Keep `format_version` set to `1` and include `candidate` with a name and contact list. Include `resume` for `resume.pdf`, `letter` for `cover-letter.pdf`, or both. The sample shows entry dates, contact links and typed signatures.

Use a fresh output folder for each revision. ResumeKit writes the PDFs, extracted text and a manifest with page counts, hashes and a basic text check. Review the rendered pages and text before sending.

- **Paper** defaults to A4. Use `--paper Letter` for US Letter.
- **One page** uses `--one-page`. It tries the standard and compact CV layouts, then reports overflow with the source intact. Shorten the content if the employer requires one page.
- **Fonts** default to bundled Vera. Use an embeddable TrueType font with `--font` and optional `--bold-font` for extra glyphs. For complex scripts install `.[shaping]` and pass `--shape`. Check the rendering and extraction. Use a suitable local editor if the script requires right-to-left layout or the output fails review.
- **Other formats** use a document editor for DOCX or plain text for portal fields. Follow the employer’s criteria and length limits for supporting statements. If conversion is unavailable, deliver the editable draft and identify the remaining step.

Drafting aids are available for the [CV](../templates/resume.md) and [cover letter](../templates/cover-letter.md).
