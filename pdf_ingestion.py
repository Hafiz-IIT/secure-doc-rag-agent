"""Local PDF ingestion with page provenance and keyed identifier pseudonymization.

No documents are uploaded. Keep source PDFs, extracted manifests and keys out
of Git. This is an extraction pipeline, not a legal anonymization guarantee.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import fitz

from secure_doc_rag_agent import Chunk, SecureDocRAG


class PDFIngestionError(ValueError):
    pass


PATTERNS = {
    "GSTIN": re.compile(r"(?<![A-Z0-9])[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z](?![A-Z0-9])", re.I),
    "PAN": re.compile(r"(?<![A-Z0-9])[A-Z]{5}[0-9]{4}[A-Z](?![A-Z0-9])", re.I),
    "CONTAINER": re.compile(r"(?<![A-Z0-9])[A-Z]{4}[0-9]{7}(?![A-Z0-9])", re.I),
    "EMAIL": re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}(?![\w.-])"),
    "PHONE": re.compile(r"(?<!\d)(?:\+91[ -]?)?[6-9]\d{9}(?!\d)"),
}


@dataclass(frozen=True)
class PDFChunk:
    chunk_id: str
    source: str
    page_number: int
    extraction_method: str
    text: str
    sensitivity: str
    tenant_id: str


@dataclass(frozen=True)
class PDFIngestionResult:
    document_id: str
    source_file_sha256: str
    page_count: int
    extracted_page_count: int
    ocr_page_count: int
    redaction_counts: dict[str, int]
    chunks: list[PDFChunk]


def _pseudonym(kind: str, value: str, key: bytes) -> str:
    digest = hmac.new(key, value.casefold().encode("utf-8"), hashlib.sha256).hexdigest()[:16]
    return f"[[{kind}_{digest}]]"


def pseudonymize_identifiers(text: str, *, key: bytes) -> tuple[str, dict[str, int]]:
    """Replace selected structured identifiers with stable, keyed tokens.

    Stable HMAC tokens preserve equality across documents while preventing
    publication of the original value. This is not full PII anonymization.
    """
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("redaction key must contain at least 32 bytes")
    counts: dict[str, int] = {}
    output = text
    for kind, pattern in PATTERNS.items():
        output, count = pattern.subn(lambda match: _pseudonym(kind, match.group(0), key), output)
        if count:
            counts[kind] = count
    return output, counts


def _ocr_page(page: Any) -> str:
    try:
        import pytesseract
        from PIL import Image
        import io
    except ImportError as exc:
        raise PDFIngestionError("OCR requires Pillow and pytesseract; install them and the Tesseract system binary") from exc
    pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
    image = Image.open(io.BytesIO(pixmap.tobytes("png")))
    try:
        return pytesseract.image_to_string(image, lang="eng")
    except Exception as exc:
        raise PDFIngestionError(f"OCR failed: {exc}") from exc


def ingest_pdf(
    pdf_path: str | Path,
    *,
    document_type: str,
    tenant_id: str,
    sensitivity: str = "private",
    redaction_key: bytes,
    enable_ocr: bool = True,
    min_text_chars: int = 12,
    max_bytes: int = 50 * 1024 * 1024,
    max_pages: int = 500,
) -> PDFIngestionResult:
    if not isinstance(pdf_path, (str, Path)) or not str(pdf_path).strip():
        raise PDFIngestionError("pdf_path must be a non-empty path")
    path = Path(pdf_path)
    if not path.is_file() or path.suffix.lower() != ".pdf":
        raise PDFIngestionError("pdf_path must point to an existing .pdf file")
    for name, value in (("document_type", document_type), ("tenant_id", tenant_id), ("sensitivity", sensitivity)):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty string")
    for name, value in (("max_bytes", max_bytes), ("max_pages", max_pages), ("min_text_chars", min_text_chars)):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer")
    if not isinstance(enable_ocr, bool):
        raise ValueError("enable_ocr must be a boolean")
    if path.stat().st_size > max_bytes:
        raise PDFIngestionError("PDF exceeds configured maximum size")
    if not isinstance(redaction_key, bytes) or len(redaction_key) < 32:
        raise ValueError("redaction_key must contain at least 32 bytes")

    raw = path.read_bytes()
    source_hash = hashlib.sha256(raw).hexdigest()
    document_id = source_hash[:20]
    chunks: list[PDFChunk] = []
    counts: dict[str, int] = {}
    ocr_count = 0

    try:
        with fitz.open(stream=raw, filetype="pdf") as document:
            if document.needs_pass:
                raise PDFIngestionError("encrypted PDFs are not supported without an explicit password workflow")
            page_count = document.page_count
            if page_count < 1 or page_count > max_pages:
                raise PDFIngestionError(f"PDF page count must be between 1 and {max_pages}")
            for index, page in enumerate(document, start=1):
                text = page.get_text("text").strip()
                method = "embedded-text"
                if len(text) < min_text_chars and enable_ocr:
                    text = _ocr_page(page).strip()
                    method = "tesseract-ocr"
                    ocr_count += 1
                if not text:
                    continue
                redacted, page_counts = pseudonymize_identifiers(text, key=redaction_key)
                for kind, count in page_counts.items():
                    counts[kind] = counts.get(kind, 0) + count
                chunks.append(PDFChunk(
                    chunk_id=f"{document_id}:page:{index}",
                    source=f"{document_type}:{document_id}",
                    page_number=index,
                    extraction_method=method,
                    text=redacted,
                    sensitivity=sensitivity,
                    tenant_id=tenant_id,
                ))
    except PDFIngestionError:
        raise
    except Exception as exc:
        raise PDFIngestionError(f"could not parse PDF: {exc}") from exc

    if not chunks:
        raise PDFIngestionError("no extractable text found; enable OCR or inspect the PDF")
    return PDFIngestionResult(
        document_id=document_id,
        source_file_sha256=source_hash,
        page_count=page_count,
        extracted_page_count=len(chunks),
        ocr_page_count=ocr_count,
        redaction_counts=counts,
        chunks=chunks,
    )


def add_pdf_to_rag(rag: SecureDocRAG, result: PDFIngestionResult) -> int:
    if not isinstance(rag, SecureDocRAG) or not isinstance(result, PDFIngestionResult):
        raise TypeError("rag and result must be SecureDocRAG and PDFIngestionResult")
    for chunk in result.chunks:
        rag.add(Chunk(
            chunk.chunk_id,
            chunk.source,
            chunk.text,
            sensitivity=chunk.sensitivity,
            provenance=chunk.extraction_method,
            tenant_id=chunk.tenant_id,
        ))
    return len(result.chunks)


def write_private_manifest(result: PDFIngestionResult, output_dir: str | Path = "private_ingest") -> Path:
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{result.document_id}.json"
    target.write_text(json.dumps(asdict(result), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf")
    parser.add_argument("--document-type", required=True)
    parser.add_argument("--tenant-id", required=True)
    parser.add_argument("--sensitivity", default="private")
    parser.add_argument("--redaction-key-env", default="EXIM_PDF_REDACTION_KEY")
    parser.add_argument("--output-dir", default="private_ingest")
    parser.add_argument("--no-ocr", action="store_true")
    args = parser.parse_args()
    key_hex = os.environ.get(args.redaction_key_env, "")
    try:
        key = bytes.fromhex(key_hex)
    except ValueError as exc:
        raise SystemExit(f"{args.redaction_key_env} must contain a hex-encoded key") from exc
    result = ingest_pdf(
        args.pdf,
        document_type=args.document_type,
        tenant_id=args.tenant_id,
        sensitivity=args.sensitivity,
        redaction_key=key,
        enable_ocr=not args.no_ocr,
    )
    path = write_private_manifest(result, args.output_dir)
    print(json.dumps({
        "document_id": result.document_id,
        "source_file_sha256": result.source_file_sha256,
        "page_count": result.page_count,
        "extracted_page_count": result.extracted_page_count,
        "ocr_page_count": result.ocr_page_count,
        "redaction_counts": result.redaction_counts,
        "manifest_path": str(path),
    }, indent=2))


if __name__ == "__main__":
    main()
