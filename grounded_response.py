from __future__ import annotations

from dataclasses import dataclass

from secure_doc_rag_agent import RetrievalAuthorization, SecureDocRAG


@dataclass(frozen=True)
class GroundedDraft:
    answer: str | None
    citations: tuple[str, ...]
    sufficient_evidence: bool


def extractive_draft(
    rag: SecureDocRAG,
    query: str,
    *,
    min_hits: int = 1,
    authorization: RetrievalAuthorization | None = None,
    max_snippets: int = 3,
) -> GroundedDraft:
    if isinstance(min_hits, bool) or not isinstance(min_hits, int) or min_hits < 1:
        raise ValueError("min_hits must be a positive integer")
    if isinstance(max_snippets, bool) or not isinstance(max_snippets, int) or max_snippets <= 0:
        raise ValueError("max_snippets must be a positive integer")
    if max_snippets < min_hits:
        raise ValueError("max_snippets must be at least min_hits")
    packet = rag.evidence_packet(
        query,
        min_hits=min_hits,
        authorization=authorization,
        top_k=max_snippets,
    )
    if not packet["sufficient_evidence"]:
        return GroundedDraft(None, (), False)

    sources = packet["sources"]
    if not isinstance(sources, list):
        raise ValueError("evidence packet sources must be a list")
    # Keep the first occurrence of each source/chunk pair. Duplicate retrieval
    # hits must not inflate citation counts or repeat the same passage.
    seen: set[str] = set()
    citations: list[str] = []
    passages: list[str] = []
    for source in sources:
        if not isinstance(source, dict):
            raise ValueError("each evidence source must be a mapping")
        source_name = source.get("source")
        chunk_id = source.get("chunk_id")
        text = source.get("text")
        if not all(isinstance(value, str) and value.strip() for value in (source_name, chunk_id, text)):
            continue
        citation = f"{source_name.strip()}#{chunk_id.strip()}"
        if citation in seen:
            continue
        seen.add(citation)
        citations.append(citation)
        passages.append(text.strip())
    if len(passages) < min_hits:
        return GroundedDraft(None, (), False)
    answer = " ".join(passages)
    return GroundedDraft(answer, tuple(citations), True)
