import json
import unittest
from unittest.mock import patch

from embedding_provider import OllamaEmbeddingProvider


class OllamaEmbeddingProviderTests(unittest.TestCase):
    def test_provider_parses_single_vector(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self): return json.dumps({"embeddings": [[0.5, -0.5]]}).encode()

        provider = OllamaEmbeddingProvider("embeddinggemma")
        with patch("embedding_provider.urlopen", return_value=Response()):
            self.assertEqual(provider.embed("shipment weight"), (0.5, -0.5))

    def test_invalid_vectors_are_rejected(self):
        class Response:
            def __init__(self, payload): self.payload = payload
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self): return json.dumps(self.payload).encode()

        provider = OllamaEmbeddingProvider()
        for payload in ({"embeddings": []}, {"embeddings": [[0.0, 0.0]]},
                        {"embeddings": [[float("nan")]]}):
            with self.subTest(payload=payload), patch("embedding_provider.urlopen", return_value=Response(payload)):
                with self.assertRaises(ValueError):
                    provider.embed("test")

    def test_endpoint_and_timeout_validation(self):
        with self.assertRaises(ValueError):
            OllamaEmbeddingProvider(base_url="file:///tmp")
        with self.assertRaises(ValueError):
            OllamaEmbeddingProvider(timeout=0)


if __name__ == "__main__":
    unittest.main()
