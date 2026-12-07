import argparse
import json
from pathlib import Path
from .scanner import scan_pdf


def main():
    parser = argparse.ArgumentParser(description='Scan PDF text visibility without changing the PDF.')
    parser.add_argument('pdf', type=Path)
    parser.add_argument('--out', type=Path, default=Path('sourcetrust-results'))
    parser.add_argument('--min-size', type=float, default=3.0, help='Flag text at or below this many points (default: 3)')
    args = parser.parse_args()
    try:
        report, baseline, safe = scan_pdf(args.pdf, args.min_size)
        args.out.mkdir(parents=True, exist_ok=True)
        outputs = {'report.json': json.dumps(report, ensure_ascii=False, indent=2)+'\n',
                   'baseline.txt': baseline, 'sanitized.txt': safe}
        for name in outputs:
            if (args.out/name).resolve() == args.pdf.resolve():
                raise ValueError('Refusing to overwrite the input file.')
        for name, text in outputs.items():
            (args.out/name).write_text(text, encoding='utf-8')
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(2, f'Error: {exc}\n')
    print(f"Scanned {report['pages']} page(s); flagged {report['flagged_spans']} text span(s).")
    for f in report['findings']:
        # JSON escaping keeps control characters in untrusted text out of terminal.
        print(f"Page {f['page']} | {f['size_pt']} pt | {f['color']} | {', '.join(f['reasons'])}")
        print('  '+json.dumps(f['text'], ensure_ascii=True))
    for page in report['page_stats']:
        if page['warning']:
            print(f"WARNING page {page['page']}: {page['warning']}")
    print(f'Outputs: {args.out}/report.json, baseline.txt, sanitized.txt')
    print('Review flagged spans before using sanitized.txt. No finding does not guarantee safety.')


if __name__ == '__main__':
    main()
