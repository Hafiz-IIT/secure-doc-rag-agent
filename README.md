# Secure Document RAG Agent

<p align="center"><strong>Evidence-Grounded Retrieval for Sensitive Documents</strong><br/><sub>Retrieve only what the evidence supports—and preserve where it came from.</sub></p>

<p align="center"><a href="https://github.com/Hafiz-IIT/secure-doc-rag-agent/actions"><img src="https://img.shields.io/github/actions/workflow/status/Hafiz-IIT/secure-doc-rag-agent/ci.yml?label=CI" alt="CI"/></a> <img src="https://img.shields.io/badge/status-reproducible%20prototype-blue" alt="Prototype"/></p>

## Research question

**How can a document agent remain useful without turning weak retrieval into confident unsupported answers?**

## Pipeline

```
Document chunks + metadata
        ↓
Sensitivity filter
        ↓
Lexical retrieval
        ↓
Ranked evidence
        ↓
Minimum-evidence gate
        ↓
Citation-preserving draft / NO ANSWER
```

## Try it

```bash
python secure_doc_rag_agent.py
python -m unittest discover -s tests -v
```

`grounded_response.py` adds a citation-preserving extractive response layer and deliberately returns no answer when the evidence threshold is not met.

## Implemented

- chunk ingestion
- source/provenance metadata
- sensitivity-aware filtering
- token-overlap retrieval
- ranked hits
- evidence packets
- minimum-evidence gate
- citation-preserving drafts
- deterministic tests + CI

## Security and implementation boundaries

This repository is an inspectable retrieval prototype, not a production secure-RAG service.

- Retrieval is lexical token-overlap ranking, not semantic/vector search or hybrid retrieval.
- The response layer concatenates retrieved source snippets extractively; it does not call an LLM or independently verify that a snippet entails the query.
- Explicit retrieval scopes now require an HMAC-signed, expiring capability issued by RetrievalAuthority and verified by SecureDocRAG. Unsigned, tampered, expired, or unverifiable capabilities fail closed.
- The capability signature protects scope claims in transit; it does **not** authenticate the human or service principal. The trusted issuer must authenticate identity and policy before issuing a capability, and keys must be managed outside untrusted request handlers.
- Tenant and sensitivity filtering remain in-memory application controls, not a substitute for a deployed identity provider, policy engine, database isolation and storage boundary.
- The implementation is in-memory. It does not provide encrypted persistence, production key rotation/KMS integration, OCR, document malware scanning, redaction, or formal privacy guarantees.
- Source/provenance fields are supplied metadata; they are not cryptographic proof of origin or truth.

Do not load real confidential customer documents into this prototype as though it were a hardened production environment.

## Redacted real-world evidence retrieval fixtures

The repository now includes a transformed, redacted evidence-chunk set from five inspected EXIM packets. Tests check that retrieval preserves both sides of a conflicting LC reference, does not turn “not above 50” into “less than 50”, reports an undisclosed measured value as undisclosed, and does not infer physical cargo observations from documents. See [`examples/real_world_redacted_chunks.json`](examples/real_world_redacted_chunks.json). These are research fixtures, not raw customer documents; do not ingest the original confidential PDFs into this prototype.

## 2021–2022 multi-shipment LC evidence

The real-world retrieval fixtures now include a three-partial-shipment wheat-bran LC series. Tests verify aggregate quantity/value reconciliation while preserving missing originals, draft-only origin certificates, unverified phytosanitary issuer authority and partial customs-record coverage. The additional radiation certificate is explicitly treated as not required by the reviewed credit. See [`examples/real_world_redacted_chunks.json`](examples/real_world_redacted_chunks.json).

## Boundary

This is a controlled retrieval prototype—not a production enterprise RAG platform and not a claim of secure handling of arbitrary confidential data.

Related: [Memory Governor](https://github.com/Hafiz-IIT/memory-governor) · [EXIM Document Truth Bench](https://github.com/Hafiz-IIT/exim-document-truth-bench)
