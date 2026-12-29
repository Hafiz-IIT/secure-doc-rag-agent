import json
import unittest
from pathlib import Path

from grounded_response import extractive_draft
from secure_doc_rag_agent import Chunk, SecureDocRAG


FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "real_world_redacted_chunks.json"


class Rwd026RetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        cls.rag = SecureDocRAG()
        for item in data["chunks"]:
            cls.rag.add(Chunk(**item))

    def test_invoice_reissue_versions_and_one_cent_correction(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-026 INV-BETA-027 fresh invoice freight 37.462 37.463", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("two versions", draft.answer)
        self.assertIn("revised displayed arithmetic reconciles", draft.answer)
        self.assertIn("do not assume which version was submitted", draft.answer)


    def test_invoice_027_authorization_increment_reconciles_to_shipment(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-026 authorization invoice 026 027 cumulative used increment 7.4925", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("7.4925 transformed MT", draft.answer)
        self.assertIn("exactly matches", draft.answer)
        self.assertIn("remain open", draft.answer)

    def test_non_negotiable_receipt_copy_does_not_establish_original(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-026 truck receipt NON-NEGOTIABLE COPY original plus three copies", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("does not establish the original", draft.answer)


if __name__ == "__main__":
    unittest.main()
