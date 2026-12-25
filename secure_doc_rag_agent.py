from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
import json
import math
import time
import unicodedata


def _require_text(value: str, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")


def tokens(text: str) -> set[str]:
    _require_text(text, "text")
    normalized = unicodedata.normalize("NFC", text).casefold()
    found = []
    current = []
    for character in normalized:
        category = unicodedata.category(character)
        if category[0] in {"L", "M", "N"} or category == "Pc":
            current.append(character)
        elif current:
            found.append("".join(current))
            current = []
    if current:
        found.append("".join(current))
    return set(found)


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    source: str
    text: str
    sensitivity: str = "normal"
    provenance: str = "uploaded-document"
    tenant_id: str = "default"
    owner_id: str | None = None
    allowed_readers: tuple[str, ...] = ()

    def __post_init__(self):
        for field in ("chunk_id", "source", "text", "sensitivity", "provenance", "tenant_id"):
            _require_text(getattr(self, field), field)
        if self.owner_id is not None:
            _require_text(self.owner_id, "owner_id")
        if not isinstance(self.allowed_readers, tuple) or any(not isinstance(reader, str) or not reader.strip() for reader in self.allowed_readers):
            raise ValueError("allowed_readers must be a tuple of non-empty identities")
        if len(set(self.allowed_readers)) != len(self.allowed_readers):
            raise ValueError("allowed_readers must be unique")


@dataclass(frozen=True)
class RetrievalAuthorization:
    """Authorization context that must be created by a trusted application layer.

    This prototype validates the shape of the context but does not authenticate
    the principal or issue signed capabilities.
    """
    principal_id: str
    tenant_id: str
    allowed_sensitivities: tuple[str, ...] = ("normal",)
    expires_at: float = 0.0
    signature: str = ""

    def __post_init__(self):
        _require_text(self.principal_id, "principal_id")
        _require_text(self.tenant_id, "tenant_id")
        if not isinstance(self.allowed_sensitivities, tuple):
            raise ValueError("allowed_sensitivities must be a tuple")
        if any(not isinstance(value, str) or not value.strip() for value in self.allowed_sensitivities):
            raise ValueError("allowed_sensitivities must contain non-empty strings")
        if isinstance(self.expires_at, bool) or not isinstance(self.expires_at, (int, float)) or not math.isfinite(self.expires_at):
            raise ValueError("expires_at must be a finite timestamp")
        if not isinstance(self.signature, str):
            raise ValueError("signature must be a string")


def _capability_payload(principal_id: str, tenant_id: str, allowed_sensitivities: tuple[str, ...], expires_at: float) -> bytes:
    return json.dumps({
        "principal_id": principal_id,
        "tenant_id": tenant_id,
        "allowed_sensitivities": sorted(allowed_sensitivities),
        "expires_at": expires_at,
    }, sort_keys=True, separators=(",", ":")).encode("utf-8")


class RetrievalAuthority:
    """Issues integrity-protected scope capabilities for a trusted app boundary.

    The issuer must authenticate the principal before calling issue(). The
    signing key must remain outside untrusted request handlers and be shared
    with the retrieval service through a secret-management boundary.
    """
    def __init__(self, signing_key: bytes):
        if not isinstance(signing_key, bytes) or len(signing_key) < 32:
            raise ValueError("signing_key must contain at least 32 bytes")
        self._key = signing_key

    def issue(self, principal_id: str, tenant_id: str, *, allowed_sensitivities: tuple[str, ...] = ("normal",), expires_at: float) -> RetrievalAuthorization:
        _require_text(principal_id, "principal_id")
        _require_text(tenant_id, "tenant_id")
        if not isinstance(allowed_sensitivities, tuple) or any(not isinstance(v, str) or not v.strip() for v in allowed_sensitivities):
            raise ValueError("allowed_sensitivities must be a tuple of non-empty strings")
        if isinstance(expires_at, bool) or not isinstance(expires_at, (int, float)) or not math.isfinite(expires_at):
            raise ValueError("expires_at must be a finite timestamp")
        payload = _capability_payload(principal_id, tenant_id, allowed_sensitivities, float(expires_at))
        signature = hmac.new(self._key, payload, hashlib.sha256).hexdigest()
        return RetrievalAuthorization(principal_id, tenant_id, allowed_sensitivities, float(expires_at), signature)


@dataclass(frozen=True)
class RetrievalHit:
    chunk: Chunk
    score: float


class SecureDocRAG:
    def __init__(
        self,
        *,
        authorization_verification_key: bytes | None = None,
        embedding_provider=None,
        lexical_weight: float = 0.35,
    ):
        if authorization_verification_key is not None and (
            not isinstance(authorization_verification_key, bytes) or len(authorization_verification_key) < 32
        ):
            raise ValueError("authorization_verification_key must contain at least 32 bytes")
        if embedding_provider is not None and not callable(getattr(embedding_provider, "embed", None)):
            raise ValueError("embedding_provider must expose embed(text)")
        if isinstance(lexical_weight, bool) or not isinstance(lexical_weight, (int, float)) or not math.isfinite(lexical_weight) or not 0.0 <= lexical_weight <= 1.0:
            raise ValueError("lexical_weight must be finite and between 0 and 1")
        self._authorization_key = authorization_verification_key
        self._embedding_provider = embedding_provider
        self._lexical_weight = float(lexical_weight)
        self._embedding_dimension: int | None = None
        self._embeddings: dict[tuple[str, str], tuple[float, ...]] = {}
        self._chunks: list[Chunk] = []

    def _embed(self, text: str) -> tuple[float, ...]:
        vector = self._embedding_provider.embed(text)
        if not isinstance(vector, (list, tuple)) or not vector:
            raise ValueError("embedding provider must return a non-empty vector")
        clean = []
        for value in vector:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("embedding vector must contain finite numeric values")
            clean.append(float(value))
        if sum(value * value for value in clean) <= 0:
            raise ValueError("embedding vector must have non-zero norm")
        if self._embedding_dimension is not None and len(clean) != self._embedding_dimension:
            raise ValueError("embedding dimension changed within one retrieval index")
        self._embedding_dimension = len(clean)
        return tuple(clean)

    @staticmethod
    def _cosine_similarity(left: tuple[float, ...], right: tuple[float, ...]) -> float:
        if len(left) != len(right):
            raise ValueError("embedding dimensions do not match")
        left_norm = math.sqrt(sum(value * value for value in left))
        right_norm = math.sqrt(sum(value * value for value in right))
        if left_norm <= 0 or right_norm <= 0:
            raise ValueError("embedding vectors must have non-zero norm")
        return max(-1.0, min(1.0, sum(a * b for a, b in zip(left, right)) / (left_norm * right_norm)))

    def _verify_authorization(self, authorization: RetrievalAuthorization, now: float) -> bool:
        if self._authorization_key is None or authorization.expires_at <= now:
            return False
        payload = _capability_payload(
            authorization.principal_id,
            authorization.tenant_id,
            authorization.allowed_sensitivities,
            authorization.expires_at,
        )
        expected = hmac.new(self._authorization_key, payload, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, authorization.signature)

    def add(self, chunk: Chunk) -> None:
        if not isinstance(chunk, Chunk):
            raise TypeError("chunk must be a Chunk instance")
        if any(existing.chunk_id == chunk.chunk_id and existing.tenant_id == chunk.tenant_id for existing in self._chunks):
            raise ValueError(f"duplicate chunk_id within tenant: {chunk.chunk_id}")
        vector = self._embed(chunk.text) if self._embedding_provider is not None else None
        self._chunks.append(chunk)
        if vector is not None:
            self._embeddings[(chunk.tenant_id, chunk.chunk_id)] = vector

    @staticmethod
    def _validate_positive_int(value: int, field: str) -> None:
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{field} must be a positive integer")

    def retrieve(
        self,
        query: str,
        *,
        authorization: RetrievalAuthorization | None = None,
        top_k: int = 3,
        now: float | None = None,
    ) -> list[RetrievalHit]:
        _require_text(query, "query")
        self._validate_positive_int(top_k, "top_k")
        if now is not None and (isinstance(now, bool) or not isinstance(now, (int, float))):
            raise ValueError("now must be a finite numeric timestamp")
        current_time = time.time() if now is None else float(now)
        if not math.isfinite(current_time):
            raise ValueError("now must be finite")
        if authorization is None:
            tenant_id = "default"
            principal_id = "default"
            allowed_sensitivities = ("normal",)
        else:
            if not isinstance(authorization, RetrievalAuthorization):
                raise TypeError("authorization must be a RetrievalAuthorization")
            if not self._verify_authorization(authorization, current_time):
                raise PermissionError("retrieval authorization is invalid, expired, or not trusted")
            tenant_id = authorization.tenant_id
            principal_id = authorization.principal_id
            allowed_sensitivities = authorization.allowed_sensitivities
        if not allowed_sensitivities:
            return []

        q = tokens(query)
        query_vector = self._embed(query) if self._embedding_provider is not None else None
        hits: list[RetrievalHit] = []
        for chunk in self._chunks:
            if chunk.tenant_id != tenant_id or chunk.sensitivity not in allowed_sensitivities:
                continue
            # Unowned chunks are tenant-shared legacy records; explicit owner IDs enforce principal isolation.
            if chunk.owner_id is not None and chunk.owner_id != principal_id and principal_id not in chunk.allowed_readers:
                continue
            c = tokens(chunk.text)
            overlap = len(q & c)
            lexical_score = overlap / max(1, len(q))
            if query_vector is None:
                if overlap == 0:
                    continue
                score = lexical_score
            else:
                chunk_vector = self._embeddings[(chunk.tenant_id, chunk.chunk_id)]
                semantic_score = (self._cosine_similarity(query_vector, chunk_vector) + 1.0) / 2.0
                score = self._lexical_weight * lexical_score + (1.0 - self._lexical_weight) * semantic_score
            hits.append(RetrievalHit(chunk, score))
        return sorted(hits, key=lambda hit: (-hit.score, hit.chunk.chunk_id))[:top_k]

    def evidence_packet(
        self,
        query: str,
        *,
        min_hits: int = 1,
        authorization: RetrievalAuthorization | None = None,
        top_k: int = 3,
        now: float | None = None,
    ) -> dict:
        self._validate_positive_int(min_hits, "min_hits")
        hits = self.retrieve(query, authorization=authorization, top_k=top_k, now=now)
        return {
            "query": query,
            "sufficient_evidence": len(hits) >= min_hits,
            "sources": [
                {
                    "chunk_id": hit.chunk.chunk_id,
                    "source": hit.chunk.source,
                    "provenance": hit.chunk.provenance,
                    "score": round(hit.score, 4),
                    "text": hit.chunk.text,
                }
                for hit in hits
            ],
        }


if __name__ == "__main__":
    rag = SecureDocRAG()
    rag.add(Chunk("1", "invoice-001", "Gross weight is 1200 kg and consignee is ACME."))
    print(rag.evidence_packet("What is the gross weight?"))
