"""Command-line export of reviewed resume and cover-letter content."""

import argparse
import json
from pathlib import Path

from .render import render_documents


def _reject_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Export a reviewed CV, cover letter, or both to PDF."
    )
    parser.add_argument(
        "--input", required=True, type=Path, help="Document JSON, not a raw career profile"
    )
    parser.add_argument("--output", type=Path, default=Path("private/exports/v001"))
    parser.add_argument("--paper", choices=("A4", "Letter"), default="A4")
    parser.add_argument("--font", type=Path, help="Local TrueType font for additional scripts")
    parser.add_argument(
        "--bold-font", type=Path, help="Optional bold TrueType font used with --font"
    )
    parser.add_argument(
        "--shape", action="store_true", help="Enable complex text shaping with a custom font"
    )
    parser.add_argument("--one-page", action="store_true", help="Require a one-page CV")
    args = parser.parse_args()
    try:
        data = json.loads(
            args.input.read_text(encoding="utf-8"), object_pairs_hook=_reject_duplicates
        )
        report = render_documents(
            data,
            args.output,
            args.paper,
            font=args.font,
            bold_font=args.bold_font,
            shape=args.shape,
            one_page=args.one_page,
        )
    except (ValueError, OSError) as error:
        parser.exit(1, f"Export failed: {error}\n")
    print(
        f"Exported {len(report['documents'])} PDF(s) to {args.output}. Visual and candidate review remain pending."
    )
    for name, result in report["documents"].items():
        print(f"  {name}: {result['pages']} page(s); basic text check {result['basic_text_check']}")


if __name__ == "__main__":
    main()
