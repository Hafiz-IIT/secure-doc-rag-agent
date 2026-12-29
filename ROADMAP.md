# Roadmap

## Completed
- [x] Tenant-filtered lexical retrieval and deterministic ranking
- [x] HMAC-signed, expiring retrieval capability checks with default-deny sensitivity labels
- [x] Provenance-preserving evidence packets and extractive citation-grounded responses
- [x] PDF ingestion and privacy/security boundary documentation
- [x] Redacted operational EXIM evidence chunks with source-case references
- [x] Regression tests for real-world evidence retrieval and CI

## Remaining local engineering
1. Add a vector-search adapter behind the existing authorization and provenance boundary; retain lexical fallback.
2. Add prompt-injection and malicious-document tests, including instructions embedded in retrieved content.
3. Add field-level redaction and encrypted-at-rest storage interfaces with explicit key-management assumptions.
4. Add citation/claim coverage evaluation and adversarial retrieval tests.
5. Verify tenant isolation at the storage/query boundary before claiming multi-tenant security.

The current system is a controlled lexical retrieval prototype. It does not authenticate identities, provide enterprise IAM, guarantee source truth, or establish production security.
