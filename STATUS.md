# Status

## Implemented
- chunk ingestion with non-empty metadata validation
- duplicate chunk-ID rejection within a tenant
- tenant-filtered retrieval
- explicit RetrievalAuthorization context and HMAC-signed expiring capability issuance/verification
- default-deny behaviour for private/restricted sensitivity labels
- Unicode-aware lexical tokenization, including combining marks
- deterministic top-k ranking
- traceable retrieval hits and source-preserving evidence packets
- positive-integer validation for top_k, min_hits and max_snippets
- minimum-hit sufficiency gate
- extractive citation-preserving response layer
- 109 redacted evidence chunks across 27 cross-referenced real-source case records; no raw PDFs committed
- 101 tests passed in GitHub Actions run 52607386696
- tests + GitHub Actions CI

## Security boundary
The HMAC capability protects scope claims in transit but does not authenticate the human or service principal. The host must authenticate identity and policy before issuing capabilities. Tenant/sensitivity filtering is in-memory application logic, not enterprise IAM or database isolation.

## Not claimed
- semantic/vector retrieval quality or calibrated relevance thresholds
- authenticated identity, enterprise IAM or production key management
- field-level redaction or encryption at rest
- source authenticity or cryptographic proof of truth
- LLM answer correctness or prompt-injection immunity
- production security

## Boundary
Controlled lexical retrieval prototype only. No hardened production confidential-document service, OCR, malware scanning, encrypted persistence or formal privacy guarantees.
