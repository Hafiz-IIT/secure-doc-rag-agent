# Security and retrieval boundaries

- Retrieval capabilities are HMAC-authenticated and scoped to a principal, tenant, allowed sensitivity labels, and expiry time. The application must authenticate the principal before issuing a capability.
- Each chunk is tenant-scoped and owner-scoped. A principal can retrieve a chunk only when they are its owner or appear in its explicit allowed-reader list.
- The library does not authenticate uploaders or principals. Tenant and principal identities must come from a verified application session, never arbitrary request-body fields.
- The capability signing key must remain outside untrusted request handlers and be protected by a secret-management boundary.
- Sensitivity labels are caller-supplied metadata; this prototype does not enforce an external classification authority.
- Retrieval uses Unicode-normalized token overlap, not embeddings, semantic retrieval, BM25, or a calibrated relevance score.
- Evidence packets include source text. Do not expose them to users who are not authorized for every returned chunk.
- This is an in-memory demonstration, not a persistent encrypted multi-tenant document store. It has no authenticated uploader, durable audit log, key rotation service, deletion propagation, or production isolation certification.
