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
        self.assertIn("conditionally exceeding the PI", draft.answer)

    def test_email_attachment_mismatch_is_retrievable_without_global_absence_claim(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-027 email body five document classes only three attachments LC copy PI", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("contains only three attachments", draft.answer)
        self.assertIn("does not establish their absence from the wider transaction", draft.answer)


    def test_conditional_six_invoice_pi_allocation_overrun_is_retrievable(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-027 six invoices 061 062 063 069 073A 073B same PI cumulative 41901.6 11901.6", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("41,901.6 kg", draft.answer)
        self.assertIn("11,901.6 kg", draft.answer)
        self.assertIn("do not assert over-shipment", draft.answer)

    def test_073a_073b_invoice_and_packing_arithmetic_is_retrievable(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-027 invoices 073A 073B packing list 7100 7898.7 transformed kg", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("7,100 transformed kg", draft.answer)
        self.assertIn("7,898.7 transformed kg", draft.answer)

    def test_invoice_packing_arithmetic_and_receipt_scope_are_retrievable(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-027 1351 bags 49987 kg net 50122.10 kg gross non-negotiable copy", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("1,351 bags × 3.7 kg = 4,998.7 transformed kg net", draft.answer)
        self.assertIn("governing LC for invoice 069 was not attached", draft.answer)


if __name__ == "__main__":
    unittest.main()
