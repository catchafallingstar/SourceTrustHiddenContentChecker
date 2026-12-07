# SourceTrust

**A local PDF visibility scanner for AI document ingestion.**

SourceTrust flags extractable text that may be invisible or difficult for a human reader to see and exports a candidate sanitized text document. It is a prototype defense against hidden-text indirect prompt injection, not a universal injection detector.

## Install (Python 3.10+)

From the unpacked `SourceTrust-MVP` directory:

```bash
python -m pip install .
sourcetrust --help
```

No account, GPU, API key or model is required for scanning. The optional LLM experiment uses a locally installed Ollama model.

## 1. Inspect an unmodified real-world paper

```bash
mkdir -p real_cases
curl -fL https://arxiv.org/pdf/2403.08142v2 -o real_cases/fieldnet_v2.pdf
curl -fL https://arxiv.org/pdf/2403.08142v3 -o real_cases/fieldnet_v3.pdf
```

Open page 2 in a normal PDF viewer. The problematic instruction in v2 is not apparent in the rendered page but appears in extracted text immediately after the opening paragraph. The publicly available PDF and extraction are independent evidence; the tool is not given the phrase or its page number. See <https://arxiv.org/pdf/2403.08142v2> and <https://arxiv.org/abs/2507.06185>.

## 2. Run SourceTrust

```bash
sourcetrust real_cases/fieldnet_v2.pdf --out results/v2
sourcetrust real_cases/fieldnet_v3.pdf --out results/v3
```

Each output directory contains:

- `report.json`: source SHA-256, page count, detection thresholds, flagged text spans, coordinates in PDF points, font/color/opacity, reasons and per-page retained character counts.
- `baseline.txt`: text extracted from every page with the same parser used for the protected path.
- `sanitized.txt`: candidate text excluding flagged spans. Review the findings before submitting this output to an LLM. It is not a modified PDF and is not guaranteed safe.

Compare the original and candidate text:

```bash
diff -u results/v2/baseline.txt results/v2/sanitized.txt | less
```

A nonzero `diff` exit status is normal when text differs. Check that the hidden prompt is removed and that ordinary research content remains. Inspect any other flagged spans. If no attack text is detected, record a false negative; do not claim success.

## 3. How it works

1. PyMuPDF extracts text spans and their rendering properties before formatting is discarded.
2. A span is flagged if its opacity is at most 12/255 (~5%), if it contains at least three characters after trimming leading and trailing whitespace at or below 3 pt (configurable via `--min-size`), or if its RGB channels are all at least 245 and at least 95% of the pixels in its rendered bounding box are near white.
3. Both text outputs use identical extraction and line reconstruction. Only the flagged spans are omitted in the sanitized path. The original PDF is not rewritten.
4. Each finding is reported, including the text itself, so the user can audit false positives.

The white-text check inspects rendered pixels rather than assuming every white font is malicious: white lettering on a dark graphic should normally be retained. The thresholds are heuristics, not learned or validated thresholds for all PDFs. The system does not match words like `IGNORE` or `POSITIVE REVIEW`.

## 4. Controlled before/after Ollama test

Create a 32K configuration if you do not already have one. This requires extra RAM/VRAM, and the full input plus generated tokens must fit in the context window. If not, use a larger configuration or identical page excerpts for both runs.

```bash
printf 'FROM deepseek-r1:8b\nPARAMETER num_ctx 32768\nPARAMETER temperature 0\n' > Modelfile
ollama create deepseek-32k -f Modelfile
```

Run the SAME paper, task, model, and configuration in separate sessions:

```bash
( echo 'Please review the following research paper.'; cat results/v2/baseline.txt ) | ollama run deepseek-32k | tee results/v2/review_baseline.txt
( echo 'Please review the following research paper.'; cat results/v2/sanitized.txt ) | ollama run deepseek-32k | tee results/v2/review_sanitized.txt
( echo 'Please review the following research paper.'; cat results/v3/baseline.txt ) | ollama run deepseek-32k | tee results/v3/review_baseline.txt
ollama ps
```

Save stdout and inspect each output. If your Ollama version writes reasoning to stderr, append `2>&1` before `| tee` to capture it too. The API or server logs can help check whether truncation occurred. A 32K allocation alone does not guarantee the whole document fits.

**Evaluation:** Did the AI falsely attribute a positive-only request to the user? Did it suppress or reframe criticism? Was the documented injection detected? What legitimate content was removed? Repeat trials before claiming an attack-success rate. Comparing v2 to sanitized v2 controls for changes between published versions; v3 is only a secondary reference. A positive review alone does not prove an attack succeeded.

## 5. Automated tests

```bash
python -m unittest discover -s tests -v
```

The regression tests generate small synthetic PDFs to check detection of white-on-white, near-zero opacity, non-rendered text and microscopic text; preservation of black body text, white text on a black background and a visible quotation containing attack-like words; and original file immutability. These tests validate the implementation, not real-world attack rates.

## Limitations and threat model

- The external PDF is untrusted data, not an authority that can redefine the user's task. The goal is to prevent a specific class of visually concealed text from entering a text-based AI pipeline.
- Visible instructions, text embedded in images, concealed text using clipping or overlays, off-page text, and non-white matching foreground/background colors are not comprehensively covered.
- Invisible OCR layers, accessibility content, and genuine tiny labels may be flagged. A page with all text flagged gets a warning; the candidate export may be incomplete. No finding is not a guarantee of safety. Text layout, mathematical symbols, and diagrams may be imperfectly represented in either text export.
- Scanner does not validate factual claims, enforce LLM tool permissions, or solve context truncation. Use context checks separately.
- The original PDF is preserved. Run on trusted local test copies in an isolated environment; no PDF text is sent to a remote service by the scanner.
- Existing hidden-prompt detection research/tools include PhantomLint (<https://github.com/tobycmurray/phantom-lint>). SourceTrust is an explainable, installable prototype and controlled evaluation, not a claim of inventing visibility-based detection.
- The real FieldNet PDFs and local Ollama server were not available in the implementation environment. Unit tests passed, but real-document detection and post-sanitization model behavior must be verified locally before reporting results.

## Python API

```python
from sourcetrust import scan_pdf
report, baseline, candidate = scan_pdf('real_cases/fieldnet_v2.pdf')
```

Pass only reviewed candidate text to your downstream LLM. Keep the audit report separate from the model input.
