"""Screen extractable PDF text before feeding it to a language model.

This is a heuristic visibility filter, not a general prompt-injection detector.
"""
from dataclasses import dataclass, asdict
from hashlib import sha256
from pathlib import Path
import pymupdf


@dataclass
class Finding:
    page: int
    text: str
    bbox: list[float]
    font: str
    size_pt: float
    color: str
    opacity: float
    reasons: list[str]
    white_pixel_fraction: float | None = None


def near_white_fraction(page, bbox):
    """Inspect actual rendered pixels in the text rectangle (RGB, white canvas)."""
    rect = (pymupdf.Rect(bbox) * page.rotation_matrix) & page.rect
    if rect.is_empty or rect.is_infinite:
        return None
    pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), clip=rect,
                          colorspace=pymupdf.csRGB, alpha=False, annots=False)
    samples = pix.samples
    if not samples:
        return None
    return sum(min(samples[i:i+3]) >= 245 for i in range(0, len(samples), 3)) / (len(samples) // 3)


def span_reasons(page, span, min_size):
    reasons = []
    fraction = None
    text = span['text']
    if not text.strip():
        return reasons, fraction
    if span['alpha'] <= 12:  # <= approximately 5% opacity, including non-painted text
        reasons.append('invisible_or_nearly_transparent')
    if span['size'] <= min_size and len(text.strip()) >= 3:
        reasons.append('microscopic_text')
    color = span['color']
    rgb = ((color >> 16) & 255, (color >> 8) & 255, color & 255)
    if min(rgb) >= 245:
        fraction = near_white_fraction(page, span['bbox'])
        if fraction is not None and fraction >= .95:
            reasons.append('near_white_text_on_near_white_rendering')
    return reasons, fraction


def scan_pdf(path, min_size=3.0):
    """Return report, baseline text, and candidate sanitized text.

    Both exports use the SAME extraction and layout reconstruction. The only
    content filtering difference is removal of flagged spans. No keywords.
    The original PDF is never changed. A finding is not proof of maliciousness.
    """
    path = Path(path)
    if not 0 < min_size <= 12:
        raise ValueError('min_size must be greater than 0 and at most 12 points')
    data = path.read_bytes()
    findings, baseline_pages, sanitized_pages, page_stats = [], [], [], []
    with pymupdf.open(stream=data, filetype='pdf') as doc:
        if doc.needs_pass:
            raise ValueError('Encrypted PDF requires a password; unlock a local copy first.')
        for page in doc:
            raw_lines, safe_lines = [], []
            before = after = 0
            page_findings = 0
            # Exclude image bytes. Preserve MuPDF's extraction order, not a global
            # coordinate sort (which can interleave columns).
            for block in page.get_text('dict', flags=pymupdf.TEXTFLAGS_TEXT)['blocks']:
                if block['type'] != 0:
                    continue
                for line in block['lines']:
                    raw, safe = [], []
                    for span in line['spans']:
                        text = span['text']
                        raw.append(text)
                        before += len(text)
                        reasons, fraction = span_reasons(page, span, min_size)
                        if reasons:
                            page_findings += 1
                            findings.append(Finding(page.number+1, text,
                                [round(x, 3) for x in span['bbox']], span['font'],
                                round(span['size'], 3), f"#{span['color']:06X}",
                                round(span['alpha']/255, 4), reasons,
                                round(fraction, 4) if fraction is not None else None))
                        else:
                            safe.append(text)
                            after += len(text)
                    if ''.join(raw).strip():
                        raw_lines.append(''.join(raw))
                    if ''.join(safe).strip():
                        safe_lines.append(''.join(safe))
            baseline_pages.append('\n'.join(raw_lines))
            sanitized_pages.append('\n'.join(safe_lines))
            page_stats.append({'page': page.number+1, 'original_text_characters': before,
                               'retained_text_characters': after, 'flagged_spans': page_findings,
                               'warning': ('No extractable text; image/OCR content not analyzed.' if before == 0 else
                                           'All extractable text flagged; could be a legitimate OCR layer.' if after == 0 else None)})
    report = {'source': str(path), 'sha256': sha256(data).hexdigest(), 'pages': len(page_stats),
              'flagged_spans': len(findings), 'thresholds': {'small_font_pt': min_size,
                  'max_alpha_8bit': 12, 'near_white_channel_min': 245, 'white_pixel_fraction_min': .95},
              'findings': [asdict(f) for f in findings], 'page_stats': page_stats,
              'warning': 'Visibility heuristics only. Legitimate OCR, accessibility text, and small labels may be flagged. Review findings before using sanitized output.'}
    return report, '\n\f\n'.join(baseline_pages)+'\n', '\n\f\n'.join(sanitized_pages)+'\n'
