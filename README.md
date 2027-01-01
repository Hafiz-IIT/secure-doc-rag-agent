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
Lexical retrieval / optional hybrid ranking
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
- Unicode-aware token-overlap retrieval, with optional cosine-similarity hybrid ranking via an injected embedding provider
- in-memory tenant and principal/owner filtering, including explicit allowed-reader sharing
- ranked hits
- evidence packets
- minimum-evidence gate
- citation-preserving drafts
- deterministic tests + CI

## Security and implementation boundaries

This repository is an inspectable retrieval prototype, not a production secure-RAG service.

- Default retrieval is lexical token-overlap ranking. An optional embedding provider implementing `embed(text)` enables in-memory hybrid lexical/cosine ranking. The test exercises an injected provider; no external embedding service, vector database, or real-model retrieval benchmark is implied.
- The response layer concatenates retrieved source snippets extractively; it does not call an LLM or independently verify that a snippet entails the query.
- Explicit retrieval scopes now require an HMAC-signed, expiring capability issued by RetrievalAuthority and verified by SecureDocRAG. Unsigned, tampered, expired, or unverifiable capabilities fail closed.
- The capability signature protects scope claims in transit; it does **not** authenticate the human or service principal. The trusted issuer must authenticate identity and policy before issuing a capability, and keys must be managed outside untrusted request handlers.
- Tenant, principal/owner, allowed-reader and sensitivity filtering remain in-memory application controls, not a substitute for a deployed identity provider, policy engine, database isolation and storage boundary.
- The implementation is in-memory. It does not provide encrypted persistence, production key rotation/KMS integration, OCR, document malware scanning, redaction, or formal privacy guarantees.
- Source/provenance fields are supplied metadata; they are not cryptographic proof of origin or truth.

Do not load real confidential customer documents into this prototype as though it were a hardened production environment.

## Redacted real-world evidence retrieval fixtures

The repository now includes 144 transformed, redacted evidence chunks derived from 60 source-case identifiers (RWD-EXIM-001 through RWD-EXIM-060), spanning 2021–2026. Tests cover cross-document weight and invoice arithmetic, conflicting LC references, stale workbook tabs, unsigned certificates, missing original transport documents, SWIFT corrections, DGFT authorization validity and cumulative usage, and strict radiation-threshold wording. The source PDFs remain private; these are document-supported evidence fixtures, not raw customer records or independently adjudicated gold labels. See [`examples/real_world_redacted_chunks.json`](examples/real_world_redacted_chunks.json). Do not ingest original confidential PDFs into this prototype.

## 2021–2022 multi-shipment LC evidence

The fixtures also preserve linked shipment sequences where cumulative authorization usage advances exactly by a preceding shipment quantity, alongside cases where authorization arithmetic or validity claims do not reconcile. Missing documents are scoped to the inspected email packet rather than asserted absent from the entire transaction.

## Boundary

This is a controlled retrieval prototype—not a production enterprise RAG platform and not a claim of secure handling of arbitrary confidential data.

Related: [Memory Governor](https://github.com/Hafiz-IIT/memory-governor) · [EXIM Document Truth Bench](https://github.com/Hafiz-IIT/exim-document-truth-bench)
