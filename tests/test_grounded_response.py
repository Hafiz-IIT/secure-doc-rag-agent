import unittest

from grounded_response import extractive_draft
from secure_doc_rag_agent import Chunk, RetrievalAuthority, SecureDocRAG


class GroundedResponseTests(unittest.TestCase):
    def test_draft_preserves_citations(self):
        rag = SecureDocRAG()
        rag.add(Chunk("c1", "invoice-1", "Gross weight is 1200 kg."))
        draft = extractive_draft(rag, "gross weight")
        self.assertTrue(draft.sufficient_evidence)
        self.assertEqual(draft.citations, ("invoice-1#c1",))
        self.assertIn("1200", draft.answer)

    def test_insufficient_evidence_returns_no_answer(self):
        rag = SecureDocRAG()
        rag.add(Chunk("c1", "one", "shipment delayed"))
        draft = extractive_draft(rag, "shipment delayed", min_hits=2)
        self.assertFalse(draft.sufficient_evidence)
        self.assertIsNone(draft.answer)

    def test_sensitive_draft_requires_explicit_authorization(self):
        key = b"test-only-signing-key-with-32-bytes!!"
        rag = SecureDocRAG(authorization_verification_key=key)
        rag.add(Chunk("c1", "private", "passport number 12345", sensitivity="private"))
        denied = extractive_draft(rag, "passport number")
        self.assertFalse(denied.sufficient_evidence)
        allowed = extractive_draft(
            rag,
            "passport number",
            authorization=RetrievalAuthority(key).issue(
                "reviewer", "default", allowed_sensitivities=("private",), expires_at=4_102_444_800
            ),
        )
        self.assertTrue(allowed.sufficient_evidence)

    def test_max_snippets_must_be_positive(self):
        rag = SecureDocRAG()
        with self.assertRaisesRegex(ValueError, "max_snippets"):
            extractive_draft(rag, "query", max_snippets=0)


    def test_snippet_limit_cannot_understate_minimum_evidence(self):
        rag = SecureDocRAG()
        for i in range(4):
            rag.add(Chunk(str(i), f"source-{i}", "shared shipment evidence"))
        with self.assertRaisesRegex(ValueError, "at least min_hits"):
            extractive_draft(rag, "shared shipment", min_hits=4, max_snippets=3)

    def test_min_hits_must_be_positive_integer(self):
        for invalid in (0, -1, True, "2"):
            with self.subTest(min_hits=invalid), self.assertRaisesRegex(ValueError, "min_hits"):
                extractive_draft(SecureDocRAG(), "query", min_hits=invalid)

    def test_retrieval_does_not_repeat_duplicate_citations(self):
        rag = SecureDocRAG()
        rag.add(Chunk("same", "invoice", "Gross weight is 1200 kg."))
        draft = extractive_draft(rag, "gross weight", min_hits=1, max_snippets=3)
        self.assertEqual(draft.citations, ("invoice#same",))
        self.assertEqual(draft.answer.count("Gross weight"), 1)

    def test_blank_or_malformed_source_is_not_returned_as_answer(self):
        rag = SecureDocRAG()
        rag.add(Chunk("empty", "invoice", ""))
        draft = extractive_draft(rag, "invoice", min_hits=1)
        self.assertFalse(draft.sufficient_evidence)
        self.assertIsNone(draft.answer)


if __name__ == "__main__":
    unittest.main()
