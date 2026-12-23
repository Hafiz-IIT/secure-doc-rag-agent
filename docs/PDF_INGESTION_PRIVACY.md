# Private PDF ingestion and evidence-preserving RAG

## What is implemented

`pdf_ingestion.py` extracts text from local PDFs with PyMuPDF, falls back to Tesseract OCR for pages with insufficient embedded text, and emits one provenance-bearing chunk per extracted page. Each document receives a SHA-256 identifier; each chunk retains its page number, extraction method, tenant and sensitivity. Structured identifiers (GSTIN, PAN, container numbers, email addresses and Indian mobile numbers) are pseudonymized with a caller-held HMAC key. The same identifier maps to the same token across documents when the same key is used, preserving cross-document matching without storing the original identifier in the RAG chunks.

The page chunks can be added directly to the existing `SecureDocRAG`; sensitivity and tenant authorization are still enforced by the RAG layer.

## Local use

Install Python dependencies and the Tesseract system binary if OCR is needed:

```bash
python -m pip install -r requirements.txt
# Install Tesseract OCR using the operating system's package manager.
export EXIM_PDF_REDACTION_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python pdf_ingestion.py ./private-documents/invoice.pdf --document-type invoice --tenant-id exim-pilot
python -m unittest discover -s tests -v
```

The command writes a manifest to `private_ingest/`. Source PDFs and manifests are ignored by Git. The redaction key must be kept in a password manager or secret manager; do not commit it or paste it into chat.

## Privacy boundary

This is **not complete anonymization**. Regex pseudonymization only covers the identifier classes listed in the code. It does not reliably remove names, postal addresses, free-text descriptions, signatures, stamps, handwritten notes, bank/LC details, or all country-specific identifiers. A human privacy review is mandatory before any data is shared, annotated by external reviewers, or published. Preserve the raw PDF only in the authorized private environment; do not add raw documents or extracted manifests to the public repository.

## OCR and evidence boundary

OCR output is a model-derived transcription, not verified ground truth. Every chunk records whether it came from embedded PDF text or OCR. Downstream evaluation must compare extracted fields against independently adjudicated labels, not treat OCR output as truth. Pages with no extractable text fail closed rather than silently generating empty evidence.

## Security boundary

The HMAC key pseudonymizes repeated identifiers but does not authenticate the source document, prove the document is genuine, or authorize the business user. Tenant and sensitivity authorization remain dependent on the existing trusted application boundary and signed retrieval-scope capability. A production deployment still needs authenticated identity, managed key custody/rotation, encrypted storage, access logging, malware scanning, backup/deletion policy and a security review.
