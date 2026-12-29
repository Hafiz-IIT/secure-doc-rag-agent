import json
import unittest
from pathlib import Path

from grounded_response import extractive_draft
from secure_doc_rag_agent import Chunk, SecureDocRAG


FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "real_world_redacted_chunks.json"


class Rwd025RetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        cls.rag = SecureDocRAG()
        for item in data["chunks"]:
            cls.rag.add(Chunk(**item))

    def test_duplicate_invoice_identifier_collision(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-025 invoice INV-ALPHA-021 two different shipments", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("invoice-identifier collision", draft.answer)
        self.assertIn("does not establish", draft.answer)

    def test_duplicate_truck_receipt_and_non_negotiable_copies(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-025 truck receipt TR-ALPHA-115 NON-NEGOTIABLE COPY full clean receipt set", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("Both are visibly marked NON-NEGOTIABLE COPY", draft.answer)
        self.assertIn("do not establish compliant full presentation", draft.answer)


    def test_extended_authorization_sequence_retrieves_regression_and_gap(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-025 authorization AUTH-A invoice 024 025 026 027 cumulative usage", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("regresses", draft.answer)
        self.assertIn("0.4551", draft.answer)
        self.assertIn("remain unresolved", draft.answer)

    def test_authorization_usage_conflict(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-025 authorization AUTH-A cumulative usage issue date conflict", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("regresses from 64.0700 to 55.7627", draft.answer)
        self.assertIn("remain unresolved", draft.answer)


if __name__ == "__main__":
    unittest.main()
