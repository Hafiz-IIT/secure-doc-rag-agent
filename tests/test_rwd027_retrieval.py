import json
import unittest
from pathlib import Path

from grounded_response import extractive_draft
from secure_doc_rag_agent import Chunk, SecureDocRAG


FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "real_world_redacted_chunks.json"


class Rwd027RetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        cls.rag = SecureDocRAG()
        for item in data["chunks"]:
            cls.rag.add(Chunk(**item))

    def test_same_pi_reference_rate_conflict_is_retrievable(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-027 invoice 069 PI-GAMMA-009-3 goods rate 0.275 0.295", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("0.275/kg", draft.answer)
        self.assertIn("0.295/kg", draft.answer)
        self.assertIn("remains unresolved", draft.answer)

    def test_email_attachment_mismatch_is_retrievable_without_global_absence_claim(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-027 email body five document classes only three attachments LC copy PI", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("contains only three attachments", draft.answer)
        self.assertIn("does not establish their absence from the wider transaction", draft.answer)

    def test_invoice_packing_arithmetic_and_receipt_scope_are_retrievable(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-027 1351 bags 49987 kg net 50122.10 kg gross non-negotiable copy", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("1,351 bags × 37 kg = 49,987 kg net", draft.answer)
        self.assertIn("governing LC for invoice 069 was not attached", draft.answer)


if __name__ == "__main__":
    unittest.main()
