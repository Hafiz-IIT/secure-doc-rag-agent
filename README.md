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
- RetrievalAuthorization checks the shape of caller-supplied scope metadata. It does not authenticate the principal, issue signed capabilities, or establish authorization by itself.
- Tenant and sensitivity filtering are application-level controls tested in this prototype, not a substitute for a deployed identity, policy and storage boundary.
- The implementation is in-memory. It does not provide encrypted persistence, key management, OCR, document malware scanning, redaction, or formal privacy guarantees.
- Source/provenance fields are supplied metadata; they are not cryptographic proof of origin or truth.

Do not load real confidential customer documents into this prototype as though it were a hardened production environment.

## Boundary

This is a controlled retrieval prototype—not a production enterprise RAG platform and not a claim of secure handling of arbitrary confidential data.

Related: [Memory Governor](https://github.com/Hafiz-IIT/memory-governor) · [EXIM Document Truth Bench](https://github.com/Hafiz-IIT/exim-document-truth-bench)
