import io
import tempfile
import unittest
from pathlib import Path

import pymupdf as fitz
from PIL import Image
from pdf_gorsel_editoru import Placement, constrain, export_pdf, load_image


class EditorTests(unittest.TestCase):
    def test_constrain(self):
        self.assertEqual(constrain(-10, 500, 200, 100, 100, 100, 2), (0, 50, 100, 50))
        with self.assertRaises(ValueError):
            constrain(0, 0, -5, 10, 100, 100)

    def test_transparent_png(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.png'
            Image.new('RGBA', (20, 10), (0, 100, 200, 128)).save(path)
            image, stream = load_image(path)
            self.assertEqual(image.mode, 'RGBA')
            self.assertEqual(Image.open(io.BytesIO(stream)).getpixel((0, 0))[3], 128)

    def test_export_rotated_pages(self):
        image = Image.new('RGB', (30, 20), (255, 0, 0))
        data = io.BytesIO()
        image.save(data, 'PNG')
        with tempfile.TemporaryDirectory() as directory:
            src, dst = Path(directory) / 'source.pdf', Path(directory) / 'out.pdf'
            with fitz.open() as doc:
                for rotation in (0, 90, 180, 270):
                    page = doc.new_page(width=200, height=300)
                    page.insert_text((15, 20), 'Original text')
                    page.set_rotation(rotation)
                doc.save(src)
            before = src.read_bytes()
            placements = {i: [Placement('test.png', image, data.getvalue(), 40, 50, 60, 40)] for i in range(4)}
            export_pdf(before, '', placements, dst)
            self.assertEqual(src.read_bytes(), before)
            with fitz.open(dst) as doc:
                self.assertEqual(len(doc), 4)
                for i, page in enumerate(doc):
                    self.assertEqual(page.rotation, i * 90)
                    self.assertIn('Original text', page.get_text())
                    self.assertEqual(page.get_pixmap().pixel(70, 70)[:3], (255, 0, 0))


if __name__ == '__main__':
    unittest.main()
