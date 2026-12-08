
import argparse
import json
import sys
from pathlib import Path

from .scanner import scan_pdf


def main():

    parser = argparse.ArgumentParser(
        prog="sourcetrust",
        description=(
            "SourceTrust - PDF Hidden Text Detection Tool\n\n"
            "Detect visually concealed text that may contain indirect "
            "prompt injections.\n"
            "The original PDF is never modified.\n"
            "No AI model, GPU, or API key is required."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Generated files:
  report.json    Detection results and supporting evidence.
  baseline.txt   All extracted text from the original PDF.
  sanitized.txt  Extracted text with suspicious spans removed.

Detection methods:
  1. Microscopic text
  2. Nearly transparent text
  3. Near-white text on near-white rendered regions

Examples:
  sourcetrust document.pdf
  sourcetrust document.pdf --out results/scan1
  sourcetrust document.pdf --out results/scan1 --min-size 2

Limitations:
  SourceTrust detects suspicious visibility properties,
  not malicious intent. Review the findings before using
  sanitized text in an AI application.
"""
    )

    # Required input PDF
    parser.add_argument(
        "pdf",
        type=Path,
        metavar="PDF",
        help="Path to the PDF file to be scanned."
    )

    # Output directory
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("sourcetrust-results"),
        metavar="DIRECTORY",
        help="Output directory (default: %(default)s)."
    )

    # Font size detection threshold
    parser.add_argument(
        "--min-size",
        type=float,
        default=3.0,
        metavar="POINTS",
        help=(
            "Flag text at or below this font size, "
            "subject to the minimum character requirement "
            "(default: %(default)s pt)."
        )
    )

    args = parser.parse_args()

    # Run the scanner and save results
    try:
        report, baseline, sanitized = scan_pdf(
            args.pdf,
            args.min_size
        )

        args.out.mkdir(parents=True, exist_ok=True)

        outputs = {
            "report.json": json.dumps(
                report,
                indent=2,
                ensure_ascii=False
            ),
            "baseline.txt": baseline,
            "sanitized.txt": sanitized
        }

        for filename, content in outputs.items():
            output_path = args.out / filename
            output_path.write_text(
                content,
                encoding="utf-8"
            )

    except Exception as error:
        print(
            f"SourceTrust error: {error}",
            file=sys.stderr
        )
        return 2

    # Display scan summary
    print(
        f"Scanned {report['pages']} page(s); "
        f"flagged {report['flagged_spans']} text span(s)."
    )

    # Display individual findings
    for finding in report["findings"]:
        reasons = ", ".join(finding["reasons"])

        print(
            f"\nPage {finding['page']} | "
            f"{finding['size_pt']} pt | "
            f"{finding['color']} | "
            f"{reasons}"
        )

        print(f'  "{finding["text"]}"')

    # Display generated files
    print(f"\nResults saved to: {args.out.resolve()}")

    print("\nGenerated files:")
    for filename in outputs:
        print(f"  {filename}")

    print(
        "\nReview the findings before submitting "
        "sanitized text to an AI model."
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
