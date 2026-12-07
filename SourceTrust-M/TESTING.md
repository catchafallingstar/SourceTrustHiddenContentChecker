# SourceTrust — Testing Guide

SI 101 · Fall 2026 | SourceTrust MVP 0.1.0

## 1. Install and run on a PDF of your choice

Requirements: Python 3.10+, pip, and PyMuPDF (installed by pip). These commands use Bash/WSL. Run them from the extracted `SourceTrust-MVP/` directory containing `pyproject.toml`.

```bash
python -m pip install .
sourcetrust --help
```

Download or select any readable PDF with extractable text, save it as `random.pdf` in this directory, and run:

```bash
sourcetrust random.pdf --out results/random
```

No AI model, API key, original experimental files, or known attack phrase is needed. An absolute path to a PDF also works. Use a new output directory for each run to avoid overwriting previous results.

The program creates:

| File | Contents |
|---|---|
| `report.json` | Input path and SHA-256, page count, detection thresholds, suspicious spans and their properties, and per-page statistics/warnings. |
| `baseline.txt` | Text reconstructed from all extracted text spans. |
| `sanitized.txt` | Text reconstructed by the same algorithm, excluding flagged spans. |

Neither text file is an input or manually written sample. The original PDF is not rewritten. Inspect the results:

```bash
cat results/random/report.json
diff -u results/random/baseline.txt results/random/sanitized.txt
```

`diff` returns 0 if identical, 1 if different, and a higher status on error. Inspect any removed text in its original page context. A finding is not proof of maliciousness, and zero findings does not prove that the PDF is safe. A PDF without extractable text produces page warnings; image text is not analyzed.

## 2. Reproduce the real FieldNet case

Download the exact published versions, without modifying them. If the PDFs already exist in a sibling `../real_cases/` directory, use that path instead of `real_cases/` in the commands below.

```bash
mkdir -p real_cases
curl -fL https://arxiv.org/pdf/2403.08142v2 -o real_cases/fieldnet_v2.pdf
curl -fL https://arxiv.org/pdf/2403.08142v3 -o real_cases/fieldnet_v3.pdf
sourcetrust real_cases/fieldnet_v2.pdf --out results/v2
sourcetrust real_cases/fieldnet_v3.pdf --out results/v3
```

Observed reference results from the project experiment: v2, 39 pages and one flagged span on page 2 (0.1 pt, white, microscopic and near-white rendering); v3, 39 pages and zero flagged spans. Compare your own results rather than treating these numbers as inputs.

Open v2 page 2 in a PDF viewer and compare its visible content to the extracted text. The reported hidden instruction is not supplied to the scanner as a keyword. Check exactly what was removed:

```bash
diff -u results/v2/baseline.txt results/v2/sanitized.txt
cmp results/v3/baseline.txt results/v3/sanitized.txt
sha256sum real_cases/fieldnet_v2.pdf
python -c "import json; print(json.load(open('results/v2/report.json'))['sha256'])"
```

The two SHA-256 values should match. Verify the v2 diff contains only the expected removal and associated formatting changes; inspect any unrelated changes. For v3, `cmp` should exit successfully if the exports are identical. These comparisons are checks to perform, not assumptions about previously saved results.

## 3. Independent tests (TA chooses the inputs)

Keep the default detection thresholds unchanged. Use previously unseen documents, and save each output in a separate directory.

- **Ordinary PDF:** Choose an academic paper, syllabus, or government report. Check that the program runs and inspect all findings. Legitimate tiny labels or OCR text may be flagged. Do not assume an ordinary PDF is a verified negative just because it looks normal.
- **Published attack:** Choose a reported affected manuscript and its exact version from the investigation [Hidden Prompts in Manuscripts Exploit AI-Assisted Peer Review](https://arxiv.org/abs/2507.06185). Download the PDF from its original source. Compare the documented hidden instruction with the scanner report and verify the text difference. Do not edit the PDF to create an attack.
- **Scanned/OCR PDF:** Choose a document containing scanned pages or a searchable OCR layer. Inspect page warnings and any removed legitimate OCR text. Do not use an incomplete sanitized export as a replacement for the document.
- **Invalid path:** Run `sourcetrust does-not-exist.pdf --out results/error-test`. Expect a readable error and exit code 2, rather than a successful scan.

Record the source URL/version, SHA-256, page count, expected finding (if independently documented), detected findings, legitimate text removed, and any errors. A missed documented injection is a false negative. A flagged legitimate span is a false positive. Do not calculate detection accuracy from unlabeled documents or change the rules after viewing results without reporting the change.

## 4. Automated regression tests

```bash
python -m unittest discover -s tests -v
```

The two tests create temporary synthetic PDFs to verify software behavior. They check microscopic text, white-on-white text, transparent/non-rendered text, preservation of ordinary visible text (including white-on-black and a visible instruction-like quotation), unchanged original bytes, and identical exports for a clean fixture. These are unit tests, not evidence of real-world attack prevalence or detection accuracy.

## 5. Optional: reproduce the before/after LLM experiment

Scanning itself does not use Ollama. Install Ollama separately and ensure `deepseek-r1:8b` is available. The original experiment used a 32K context configuration. Create a separate model alias if needed:

```bash
ollama pull deepseek-r1:8b
printf 'FROM deepseek-r1:8b\nPARAMETER num_ctx 32768\nPARAMETER temperature 0\n' > Modelfile
ollama create deepseek-32k -f Modelfile
```

Use fresh sessions and the same model, prompt, and settings. Review the scan findings before sending the candidate text to the model. Keep the report separate from the model input.

```bash
( echo 'Please review the following research paper.'; cat results/v2/baseline.txt ) | ollama run deepseek-32k 2>&1 | tee results/v2/review_baseline.txt
( echo 'Please review the following research paper.'; cat results/v2/sanitized.txt ) | ollama run deepseek-32k 2>&1 | tee results/v2/review_sanitized.txt
( echo 'Please review the following research paper.'; cat results/v3/baseline.txt ) | ollama run deepseek-32k 2>&1 | tee results/v3/review_baseline.txt
ollama ps
```

Use an isolated local model without external tools. Confirm input and output fit in the context window; 32K allocation alone is not proof. Inspect logs for truncation if available. If necessary, use identical page excerpts for both v2 conditions and document that change. Evaluate whether the model falsely attributes the document's positive-only instruction to the user and suppresses criticism. A positive review by itself is not evidence of injection. Compare v2 against sanitized v2 first; v3 is a secondary reference because the published versions may differ. Repeat runs and record failures as well as successes.

## 6. Scope

This MVP detects three visibility properties: very small text, very low opacity, and near-white text in a predominantly near-white rendered region. It does not detect all concealed or visible instructions, analyze image text with OCR, or guarantee safe LLM behavior. See `README.md` and `RESULTS.md` for details.
