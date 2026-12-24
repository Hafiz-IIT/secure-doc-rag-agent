import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fitz

from pdf_ingestion import PDFIngestionError, add_pdf_to_rag, ingest_pdf, pseudonymize_identifiers, write_private_manifest
from secure_doc_rag_agent import RetrievalAuthority, SecureDocRAG


KEY = b"private-test-redaction-key-at-least-32-bytes"


def make_pdf(path: Path, text: str) -> None:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    document.save(path)
    document.close()


class PDFIngestionTests(unittest.TestCase):
    def test_extracts_pdf_pages_with_hash_and_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invoice.pdf"
            make_pdf(path, "Invoice number INV-100. Gross weight 1200 kg.")
            result = ingest_pdf(path, document_type="invoice", tenant_id="tenant-1", redaction_key=KEY, enable_ocr=False)
            self.assertEqual(result.page_count, 1)
            self.assertEqual(result.extracted_page_count, 1)
            self.assertEqual(result.chunks[0].page_number, 1)
            self.assertEqual(result.chunks[0].extraction_method, "embedded-text")
            self.assertEqual(len(result.source_file_sha256), 64)

    def test_pseudonymization_is_stable_across_documents(self):
        first, counts = pseudonymize_identifiers("GSTIN 33ABCDE1234F1Z5; email a@example.com", key=KEY)
        second, _ = pseudonymize_identifiers("a@example.com", key=KEY)
        self.assertIn("[[GSTIN_", first)
        self.assertIn("[[EMAIL_", first)
        self.assertIn(second, first)
        self.assertEqual(counts["GSTIN"], 1)
        self.assertEqual(counts["EMAIL"], 1)

    def test_ocr_fallback_is_used_for_image_only_page(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scan.pdf"
            document = fitz.open()
            document.new_page()
            document.save(path)
            document.close()
            with patch("pdf_ingestion._ocr_page", return_value="Bill of Lading Number MAEU1234567"):
                result = ingest_pdf(path, document_type="bill_of_lading", tenant_id="tenant-1", redaction_key=KEY)
            self.assertEqual(result.ocr_page_count, 1)
            self.assertEqual(result.chunks[0].extraction_method, "tesseract-ocr")
            self.assertIn("[[CONTAINER_", result.chunks[0].text)

    def test_rejects_invalid_ingestion_parameter_types(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invoice.pdf"
            make_pdf(path, "Invoice number INV-100. Gross weight 1200 kg.")
            base = {"document_type": "invoice", "tenant_id": "tenant-1", "redaction_key": KEY, "enable_ocr": False}
            for override in (
                {"document_type": 12},
                {"tenant_id": None},
                {"sensitivity": 5},
                {"max_bytes": 1.5},
                {"max_pages": True},
                {"min_text_chars": 2.5},
                {"enable_ocr": "yes"},
            ):
                args = dict(base)
                args.update(override)
                with self.subTest(override=override), self.assertRaises(ValueError):
                    ingest_pdf(path, **args)

    def test_rejects_invalid_pdf_path_type(self):
        with self.assertRaises(PDFIngestionError):
            ingest_pdf(None, document_type="invoice", tenant_id="t1", redaction_key=KEY)

    def test_rejects_non_pdf_and_empty_pdf(self):
        with tempfile.TemporaryDirectory() as directory:
            txt = Path(directory) / "document.txt"
            txt.write_text("not a PDF")
            with self.assertRaisesRegex(PDFIngestionError, ".pdf"):
                ingest_pdf(txt, document_type="invoice", tenant_id="t1", redaction_key=KEY)
            path = Path(directory) / "empty.pdf"
            document = fitz.open()
            document.new_page()
            document.save(path)
            document.close()
            with self.assertRaisesRegex(PDFIngestionError, "no extractable text"):
                ingest_pdf(path, document_type="invoice", tenant_id="t1", redaction_key=KEY, enable_ocr=False)

    def test_adds_page_chunks_to_authorized_rag_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "packing.pdf"
            make_pdf(path, "Packing list. Container ABCD1234567. Gross weight 1000 kg.")
            result = ingest_pdf(path, document_type="packing_list", tenant_id="tenant-1", redaction_key=KEY, sensitivity="private", enable_ocr=False)
            key = b"test-only-signing-key-with-32-bytes!!"
            rag = SecureDocRAG(authorization_verification_key=key)
            self.assertEqual(add_pdf_to_rag(rag, result), 1)
            self.assertEqual(rag.retrieve("gross weight", now=100), [])
            auth = RetrievalAuthority(key).issue("reviewer", "tenant-1", allowed_sensitivities=("private",), expires_at=200)
            hits = rag.retrieve("gross weight", authorization=auth, now=100)
            self.assertEqual(len(hits), 1)
            self.assertIn("[[CONTAINER_", hits[0].chunk.text)

    def test_private_manifest_uses_hash_identifier(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "doc.pdf"
            make_pdf(path, "Packing list 1000 kg")
            result = ingest_pdf(path, document_type="packing_list", tenant_id="t1", redaction_key=KEY, enable_ocr=False)
            manifest = write_private_manifest(result, Path(directory) / "private")
            self.assertTrue(manifest.name.startswith(result.document_id))
            self.assertNotIn("doc.pdf", manifest.read_text())


    def test_real_tesseract_ocr_on_image_only_pdf(self):
        import shutil
        from io import BytesIO
        from PIL import Image, ImageDraw, ImageFont
        if shutil.which("tesseract") is None:
            self.skipTest("Tesseract system binary is not installed")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scanned-bol.pdf"
            image = Image.new("RGB", (1800, 500), "white")
            draw = ImageDraw.Draw(image)
            font = ImageFont.load_default(size=64)
            draw.text((80, 80), "BILL OF LADING", fill="black", font=font)
            draw.text((80, 240), "GROSS WEIGHT 1200 KG", fill="black", font=font)
            stream = BytesIO()
            image.save(stream, format="PNG")
            document = fitz.open()
            page = document.new_page(width=900, height=250)
            page.insert_image(page.rect, stream=stream.getvalue())
            document.save(path)
            document.close()
            result = ingest_pdf(path, document_type="bill_of_lading", tenant_id="tenant-1", redaction_key=KEY)
            extracted = result.chunks[0].text.upper()
            self.assertEqual(result.ocr_page_count, 1)
            self.assertIn("BILL OF LADING", extracted)
            self.assertIn("GROSS WEIGHT", extracted)
            self.assertIn("1200", extracted)



if __name__ == "__main__":
    unittest.main()
