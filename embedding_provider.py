"""Optional local Ollama embedding provider; no hosted API key is required."""
from __future__ import annotations

import json
import math
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


class OllamaEmbeddingProvider:
    """Generate embeddings through Ollama's local POST /api/embed endpoint."""

    def __init__(
        self,
        model: str = "embeddinggemma",
        *,
        base_url: str = "http://localhost:11434",
        timeout: float = 30.0,
    ):
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
            raise ValueError("base_url must be an http(s) URL without embedded credentials")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must be a non-empty string")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be a finite positive number")
        self.endpoint = base_url.rstrip("/") + "/api/embed"
        self.model = model.strip()
        self.timeout = float(timeout)

    def embed(self, text: str) -> tuple[float, ...]:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("text must be non-empty")
        body = json.dumps({"model": self.model, "input": text}).encode("utf-8")
        request = Request(
            self.endpoint,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError) as exc:
            raise RuntimeError(f"Ollama embedding request failed: {type(exc).__name__}") from exc
        embeddings = payload.get("embeddings") if isinstance(payload, dict) else None
        if not isinstance(embeddings, list) or len(embeddings) != 1 or not isinstance(embeddings[0], list):
            raise ValueError("Ollama response must contain exactly one embedding vector")
        vector = embeddings[0]
        if not vector:
            raise ValueError("embedding vector must not be empty")
        clean = []
        for value in vector:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("embedding vector must contain finite numeric values")
            clean.append(float(value))
        if sum(value * value for value in clean) <= 0:
            raise ValueError("embedding vector must have non-zero norm")
        return tuple(clean)
