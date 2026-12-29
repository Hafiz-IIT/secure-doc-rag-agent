import json
import unittest
from pathlib import Path

from grounded_response import extractive_draft
from secure_doc_rag_agent import Chunk, SecureDocRAG

FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "examples"
    / "real_world_redacted_chunks.json"
)


class RealWorldEvidenceRetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        cls.rag = SecureDocRAG()
        for item in cls.data["chunks"]:
            cls.rag.add(Chunk(**item))

    def test_radiation_threshold_retrieves_both_conflicting_sources(self):
        draft = extractive_draft(
            self.rag,
            "radiation certificate threshold less than 50 Bq/kg",
            min_hits=2,
            max_snippets=4,
        )
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("strictly less than 50 Bq/kg", draft.answer)
        self.assertIn("not above 50 Bq/kg", draft.answer)
        self.assertIn("rwd-exim-003/documentary-credit#rwd003-lc-radiation", draft.citations)
        self.assertIn("rwd-exim-003/radiation-certificate#rwd003-radiation", draft.citations)

    def test_conflicting_workbook_lc_references_are_both_cited(self):
        draft = extractive_draft(
            self.rag,
            "workbook LC reference for invoice 120",
            min_hits=2,
            max_snippets=4,
        )
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("LC-B", draft.answer)
        self.assertIn("LC-A", draft.answer)
        self.assertGreaterEqual(len(draft.citations), 2)

    def test_missing_measured_value_is_reported_as_missing(self):
        draft = extractive_draft(
            self.rag,
            "actual measured radiation value",
            min_hits=1,
        )
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("does not disclose the actual measured value", draft.answer)

    def test_no_physical_scan_is_not_inferred_from_documents(self):
        draft = extractive_draft(
            self.rag,
            "physical cargo scanner capture",
            min_hits=1,
        )
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("No physical cargo scanner capture", draft.answer)
        self.assertIn("not physical cargo verification", draft.answer)

    def test_unrepresented_fact_returns_no_answer(self):
        draft = extractive_draft(
            self.rag,
            "truck registration number and driver passport",
            min_hits=1,
        )
        self.assertFalse(draft.sufficient_evidence)
        self.assertIsNone(draft.answer)
        self.assertEqual(draft.citations, ())


if __name__ == "__main__":
    unittest.main()
