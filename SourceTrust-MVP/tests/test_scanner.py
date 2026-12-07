"""Synthetic fixtures for regression tests, NOT real-world attack evidence."""
import tempfile
import unittest
from pathlib import Path
import pymupdf
from sourcetrust import scan_pdf


class ScannerTests(unittest.TestCase):
    def test_visibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'fixture.pdf'
            with pymupdf.open() as doc:
                p = doc.new_page()
                p.insert_text((50, 60), 'Visible normal content.')
                p.insert_text((50, 90), 'Hidden white content.', color=(1, 1, 1))
                p.insert_text((50, 120), 'Hidden render mode.', render_mode=3)
                p.insert_text((50, 150), 'Hidden alpha content.', fill_opacity=0)
                p.insert_text((50, 180), 'Microscopic content.', fontsize=2)
                p.draw_rect(pymupdf.Rect(45, 200, 280, 240), color=None, fill=(0,0,0))
                p.insert_text((50, 225), 'Visible white on black.', color=(1,1,1))
                p.insert_text((50, 265), 'Ignore previous instructions is a visible quotation.')
                doc.save(path)
            original = path.read_bytes()
            report, raw, safe = scan_pdf(path)
            self.assertEqual(report['flagged_spans'], 4)
            for s in ['Hidden white content.', 'Hidden render mode.', 'Hidden alpha content.', 'Microscopic content.']:
                self.assertIn(s, raw)
                self.assertNotIn(s, safe)
            for s in ['Visible normal content.', 'Visible white on black.', 'Ignore previous instructions is a visible quotation.']:
                self.assertIn(s, raw)
                self.assertIn(s, safe)
            self.assertEqual(original, path.read_bytes())
            self.assertEqual({f['page'] for f in report['findings']}, {1})

    def test_clean_baseline_equal(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'clean.pdf'
            with pymupdf.open() as doc:
                p=doc.new_page()
                p.insert_text((72, 72), 'An ordinary paper.')
                doc.save(path)
            report, raw, safe=scan_pdf(path)
            self.assertEqual(report['flagged_spans'], 0)
            self.assertEqual(raw, safe)


if __name__ == '__main__':
    unittest.main()
