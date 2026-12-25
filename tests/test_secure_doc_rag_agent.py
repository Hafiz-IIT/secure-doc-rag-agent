import unittest

from secure_doc_rag_agent import Chunk, RetrievalAuthority, RetrievalAuthorization, SecureDocRAG


class SecureDocRAGTests(unittest.TestCase):
    def test_hybrid_retrieval_finds_semantic_match_without_token_overlap(self):
        class FakeEmbeddings:
            def embed(self, text):
                lowered = text.casefold()
                if "weight of shipment" in lowered or "cargo mass" in lowered:
                    return (1.0, 0.0)
                return (0.0, 1.0)

        rag = SecureDocRAG(embedding_provider=FakeEmbeddings())
        rag.add(Chunk("semantic", "packing-list", "cargo mass is 1200 kilograms"))
        rag.add(Chunk("other", "weather-note", "forecast is sunny"))
        hits = rag.retrieve("weight of shipment")
        self.assertEqual(hits[0].chunk.chunk_id, "semantic")
        self.assertGreater(hits[0].score, hits[1].score)

    def test_embedding_dimension_mismatch_is_rejected(self):
        class ChangingDimensions:
            def embed(self, text):
                return (1.0, 0.0) if text == "first" else (1.0, 0.0, 0.0)

        rag = SecureDocRAG(embedding_provider=ChangingDimensions())
        rag.add(Chunk("first", "one", "first"))
        with self.assertRaisesRegex(ValueError, "dimension changed"):
            rag.add(Chunk("second", "two", "second"))

    def test_embedding_provider_and_lexical_weight_are_validated(self):
        with self.assertRaisesRegex(ValueError, "embedding_provider"):
            SecureDocRAG(embedding_provider=object())
        for weight in (-0.1, 1.1, float("nan"), True):
            with self.subTest(weight=weight), self.assertRaisesRegex(ValueError, "lexical_weight"):
                SecureDocRAG(lexical_weight=weight)

    def test_retrieval_preserves_source(self):
        rag = SecureDocRAG()
        rag.add(Chunk("a", "invoice", "gross weight 1200 kg"))
        packet = rag.evidence_packet("gross weight")
        self.assertTrue(packet["sufficient_evidence"])
        self.assertEqual(packet["sources"][0]["source"], "invoice")

    def test_sensitive_chunk_filtered_by_default_and_authorized_explicitly(self):
        key = b"test-only-signing-key-with-32-bytes!!"
        rag = SecureDocRAG(authorization_verification_key=key)
        rag.add(Chunk("a", "private-note", "customer passport number", sensitivity="private", owner_id="reviewer-1"))
        self.assertEqual(rag.retrieve("passport number", now=100), [])
        auth = RetrievalAuthority(key).issue(
            "reviewer-1", "default",
            allowed_sensitivities=("normal", "private"),
            expires_at=200,
        )
        self.assertEqual(len(rag.retrieve("passport number", authorization=auth, now=100)), 1)

    def test_tenant_isolation(self):
        rag = SecureDocRAG()
        rag.add(Chunk("a", "tenant-a-doc", "shipment delayed", tenant_id="tenant-a", owner_id="user-a"))
        rag.add(Chunk("a", "tenant-b-doc", "shipment delayed", tenant_id="tenant-b"))
        key = b"test-only-signing-key-with-32-bytes!!"
        rag = SecureDocRAG(authorization_verification_key=key)
        rag.add(Chunk("a", "tenant-a-doc", "shipment delayed", tenant_id="tenant-a"))
        rag.add(Chunk("a", "tenant-b-doc", "shipment delayed", tenant_id="tenant-b"))
        auth_a = RetrievalAuthority(key).issue("principal-a", "tenant-a", expires_at=200)
        hits = rag.retrieve("shipment delayed", authorization=auth_a, now=100)
        self.assertEqual([hit.chunk.source for hit in hits], ["tenant-a-doc"])

    def test_duplicate_chunk_ids_within_tenant_are_rejected(self):
        rag = SecureDocRAG()
        rag.add(Chunk("same", "one", "shipment delayed"))
        with self.assertRaisesRegex(ValueError, "duplicate chunk_id"):
            rag.add(Chunk("same", "two", "shipment delayed"))

    def test_same_chunk_id_in_different_tenants_is_allowed(self):
        key = b"test-only-signing-key-with-32-bytes!!"
        rag = SecureDocRAG(authorization_verification_key=key)
        rag.add(Chunk("same", "tenant-a", "shipment delayed", tenant_id="tenant-a", owner_id="a"))
        rag.add(Chunk("same", "tenant-b", "shipment delayed", tenant_id="tenant-b"))
        self.assertEqual(len(rag.retrieve("shipment delayed")), 0)
        auth = RetrievalAuthority(key).issue("a", "tenant-a", expires_at=200)
        self.assertEqual(len(rag.retrieve("shipment delayed", authorization=auth, now=100)), 1)

    def test_minimum_evidence_gate(self):
        rag = SecureDocRAG()
        rag.add(Chunk("a", "one", "shipment delayed"))
        packet = rag.evidence_packet("shipment delayed", min_hits=2)
        self.assertFalse(packet["sufficient_evidence"])

    def test_unsigned_or_tampered_authorization_is_rejected(self):
        key = b"test-only-signing-key-with-32-bytes!!"
        rag = SecureDocRAG(authorization_verification_key=key)
        rag.add(Chunk("a", "private", "passport number", sensitivity="private"))
        forged = RetrievalAuthorization("attacker", "default", ("private",), 200, "not-a-signature")
        with self.assertRaises(PermissionError):
            rag.retrieve("passport number", authorization=forged, now=100)
        issued = RetrievalAuthority(key).issue("reviewer", "default", allowed_sensitivities=("private",), expires_at=200)
        tampered = RetrievalAuthorization("attacker", "default", ("private",), 200, issued.signature)
        with self.assertRaises(PermissionError):
            rag.retrieve("passport number", authorization=tampered, now=100)

    def test_expired_authorization_is_rejected(self):
        key = b"test-only-signing-key-with-32-bytes!!"
        rag = SecureDocRAG(authorization_verification_key=key)
        rag.add(Chunk("a", "private", "passport number", sensitivity="private"))
        auth = RetrievalAuthority(key).issue("reviewer", "default", allowed_sensitivities=("private",), expires_at=100)
        with self.assertRaises(PermissionError):
            rag.retrieve("passport number", authorization=auth, now=100)

    def test_authorization_requires_a_trusted_verification_key(self):
        auth = RetrievalAuthority(b"test-only-signing-key-with-32-bytes!!").issue(
            "reviewer", "default", allowed_sensitivities=("private",), expires_at=200
        )
        rag = SecureDocRAG()
        with self.assertRaises(PermissionError):
            rag.retrieve("passport number", authorization=auth, now=100)

    def test_invalid_query_and_numeric_limits_are_rejected(self):
        rag = SecureDocRAG()
        for query in ("", "   "):
            with self.assertRaisesRegex(ValueError, "query"):
                rag.retrieve(query)
        for top_k in (0, -1, True, 1.5):
            with self.subTest(top_k=top_k), self.assertRaisesRegex(ValueError, "top_k"):
                rag.retrieve("shipment", top_k=top_k)
        for min_hits in (0, -1, True):
            with self.subTest(min_hits=min_hits), self.assertRaisesRegex(ValueError, "min_hits"):
                rag.evidence_packet("shipment", min_hits=min_hits)

    def test_invalid_chunk_metadata_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "chunk_id"):
            Chunk("", "invoice", "gross weight")
        with self.assertRaisesRegex(ValueError, "tenant_id"):
            Chunk("a", "invoice", "gross weight", tenant_id=" ")

    def test_unicode_tokenization_supports_non_latin_scripts(self):
        self.assertIn("বাংলা", __import__("secure_doc_rag_agent").tokens("বাংলা নথি"))
        self.assertIn("हिंदी", __import__("secure_doc_rag_agent").tokens("हिंदी दस्तावेज़"))

    def test_empty_authorized_sensitivity_set_returns_no_hits(self):
        rag = SecureDocRAG()
        rag.add(Chunk("a", "invoice", "gross weight"))
        key = b"test-only-signing-key-with-32-bytes!!"
        rag = SecureDocRAG(authorization_verification_key=key)
        rag.add(Chunk("a", "invoice", "gross weight"))
        auth = RetrievalAuthority(key).issue("principal", "default", allowed_sensitivities=(), expires_at=200)
        self.assertEqual(rag.retrieve("gross weight", authorization=auth, now=100), [])


    def test_owner_isolation_and_explicit_sharing(self):
        key = b"test-only-signing-key-with-32-bytes!!"
        rag = SecureDocRAG(authorization_verification_key=key)
        rag.add(Chunk("owner", "owner-doc", "shipment weight 1200", tenant_id="tenant-a", owner_id="user-a"))
        rag.add(Chunk("private", "private-doc", "shipment weight 1300", tenant_id="tenant-a", owner_id="user-b"))
        rag.add(Chunk("shared", "shared-doc", "shipment weight 1400", tenant_id="tenant-a", owner_id="user-b", allowed_readers=("user-a",)))
        auth = RetrievalAuthority(key).issue("user-a", "tenant-a", expires_at=200)
        hits = rag.retrieve("shipment weight", authorization=auth, now=100)
        self.assertEqual({hit.chunk.chunk_id for hit in hits}, {"owner", "shared"})

    def test_allowed_readers_must_be_unique_non_empty_identities(self):
        with self.assertRaisesRegex(ValueError, "allowed_readers"):
            Chunk("x", "doc", "text", allowed_readers=("user-a", " "))
        with self.assertRaisesRegex(ValueError, "unique"):
            Chunk("x", "doc", "text", allowed_readers=("user-a", "user-a"))

    def test_boolean_or_non_numeric_retrieval_time_is_rejected(self):
        rag = SecureDocRAG()
        for invalid in (True, "100", float("nan"), float("inf")):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "now"):
                rag.retrieve("shipment", now=invalid)


if __name__ == "__main__":
    unittest.main()
