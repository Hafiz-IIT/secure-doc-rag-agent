# Evaluation

## Research question
Can a small provenance-preserving retrieval layer improve traceability and reduce unsupported downstream actions in document agents?

## Metrics
- Retrieval precision
- Sensitive-data leakage rate
- Source traceability
- Insufficient-evidence detection
- Citation coverage

## Falsification criteria
- Private chunks appear without explicit access.
- Returned content loses its source.
- Evidence sufficiency becomes true below the configured threshold.


## Optional local semantic retrieval

The retrieval engine now supports an optional embedding provider and a hybrid lexical/cosine score. `embedding_provider.py` implements Ollama's local `POST /api/embed` endpoint; install and pull a compatible embedding model locally, then pass `OllamaEmbeddingProvider(model=...)` to `SecureDocRAG`. The default path remains lexical-only and has no model dependency. Embedding dimensions and vector values are validated, and a dimension change fails closed. The hybrid score is a ranking heuristic, not a calibrated relevance probability. No semantic retrieval quality result is claimed until Recall@k, MRR/nDCG, citation support and access-control leakage are measured on a frozen labelled query set. Sending sensitive PDFs to a remote embedding endpoint is not permitted without an explicit privacy and data-processing review; local Ollama is the intended private mode.
