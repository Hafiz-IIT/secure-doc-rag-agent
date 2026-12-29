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
            max_snippets=8,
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
            "vessel imo registration",
            min_hits=1,
        )
        self.assertFalse(draft.sufficient_evidence)
        self.assertIsNone(draft.answer)
        self.assertEqual(draft.citations, ())

    def test_2022_radiation_threshold_retrieves_both_sides(self):
        draft = extractive_draft(
            self.rag,
            "2022 radiation certificate strict less than 50 Bq/kg",
            min_hits=2,
            max_snippets=4,
        )
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("strictly less than 50 Bq/kg", draft.answer)
        self.assertIn("not above 50 Bq/kg", draft.answer)

    def test_2022_shared_issuer_and_missing_original_are_explicit(self):
        issuer = extractive_draft(self.rag, "health phytosanitary radiation same issuer", min_hits=1)
        self.assertTrue(issuer.sufficient_evidence)
        self.assertIn("one correlated issuer cluster", issuer.answer)
        receipt = extractive_draft(self.rag, "original truck receipt plus three non-negotiable copies", min_hits=1)
        self.assertTrue(receipt.sufficient_evidence)
        self.assertIn("original is not present", receipt.answer)

    def test_2022_invoice_067_and_ledger_outlier_are_retrievable(self):
        later = extractive_draft(self.rag, "invoice 067 authorization cumulative usage", min_hits=1)
        self.assertTrue(later.sufficient_evidence)
        self.assertIn("2,588.310", later.answer)
        self.assertIn("26.381", later.answer)
        outlier = extractive_draft(self.rag, "invoice 065 0.29 authorization usage discrepancy", min_hits=1)
        self.assertTrue(outlier.sufficient_evidence)
        self.assertIn("0.29", outlier.answer)
        self.assertIn("must not be silently corrected", outlier.answer)

    def test_2021_three_shipments_reconcile_to_one_lc(self):
        draft = extractive_draft(self.rag, "three partial shipments aggregate quantity and invoice value LC", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("99.6625 metric tonnes", draft.answer)
        self.assertIn("6,179.075 USD", draft.answer)
        self.assertIn("within the credit limits", draft.answer)

    def test_2021_original_receipts_and_final_origin_are_not_assumed(self):
        receipt = extractive_draft(self.rag, "original clean truck receipts non-negotiable copy", min_hits=1)
        self.assertTrue(receipt.sufficient_evidence)
        self.assertIn("NON-NEGOTIABLE COPY", receipt.answer)
        origin = extractive_draft(self.rag, "final issued certificate of origin draft", min_hits=1)
        self.assertTrue(origin.sufficient_evidence)
        self.assertIn("DRAFT", origin.answer)
        self.assertIn("final issued certificate was not observed", origin.answer)

    def test_2023_december_invoice_and_LEO_reconcile(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-023 invoice EXP/23/16 LEO 5779538 4050 bags 150053 kg gross", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("agree on 4,050 bags", draft.answer)
        self.assertIn("150,053 kg gross", draft.answer)

    def test_2023_december_six_truck_allocations_sum(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-023 six vehicles 675 bags each gross weights 25008 25013 150053", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("total 4,050 bags", draft.answer)
        self.assertIn("summing to 150,053 kg", draft.answer)

    def test_2023_ayaz_invoice_and_authenticated_LC_reconcile(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-022 invoice EXP/22/80 LC 086323010489 33966 34000 partial shipments", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("USD 33,966", draft.answer)
        self.assertIn("allows partial shipments", draft.answer)

    def test_2023_ayaz_bilty_copy_matches_but_final_presentation_open(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-022 transport receipt 7561 consignee copy freight prepaid 99900 100035", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("consignee copy", draft.answer)
        self.assertIn("final bank presentation set has not been reviewed", draft.answer)

    def test_2022_ayaz_invoice_and_LEO_gross_weight_match(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-020 invoice LEO 6478820 1918 packages 71349.6 kg gross", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("agree on 1,918 packages", draft.answer)
        self.assertIn("71,349.6 kg", draft.answer)

    def test_2022_ayaz_five_truck_allocations_sum_to_LEO(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-021 five truck checklist 3081 packages 114613.2 kg", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("allocations sum exactly", draft.answer)
        self.assertIn("Individual vehicle receipts are not included", draft.answer)

    def test_2021_ayaz_draft_coo_wrong_invoice_and_quantity(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-019 draft certificate of origin GTE/005 GTE/007 59.385 59.940 1605 1620", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("marked DRAFT", draft.answer)
        self.assertIn("not consistent with the shipment documents", draft.answer)

    def test_2021_ayaz_supporting_certificates_match_but_do_not_cure_coo(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-019 phytosanitary radiation fumigation certificates Cs-134 Cs-137", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("below 10 Bq/kg", draft.answer)
        self.assertIn("do not cure the mismatching draft certificate", draft.answer)

    def test_2024_ayaz_invoice_and_LC_tab_reference_conflict(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-017 invoice LC 086324012204 worksheet 086324012162 mismatch", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("different credit references", draft.answer)
        self.assertIn("bank-issued MT700", draft.answer)

    def test_2024_ayaz_stale_transport_template_references(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-017 truck receipt prior PI 12-Oct-2023 LC 31-Mar-2024 97500", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("inconsistent with the current", draft.answer)

    def test_2024_ayaz_invoice120_workbook_lc_reference_conflict(self):
        draft = extractive_draft(self.rag, "invoice 120 LC 012204 LC worksheet 012162", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("012204", draft.answer)
        self.assertIn("012162", draft.answer)
        self.assertIn("No bank-issued MT700", draft.answer)

    def test_2024_ayaz_invoice120_truck_receipt_tab_is_stale(self):
        draft = extractive_draft(self.rag, "invoice 120 truck receipt tab old PI 2023 LC 010632", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("010632", draft.answer)
        self.assertIn("blank non-negotiable receipt form", draft.answer)

    def test_2024_ayaz_invoice120_certificate_tabs_are_unsigned(self):
        draft = extractive_draft(self.rag, "invoice 120 PHYTO HEALTH RADIATION FUMIGATION unsigned tabs LC 012162", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("no visible issuer identity", draft.answer)
        self.assertIn("no measured result", draft.answer)

    def test_2024_ayaz_invoice115_authorization_progression_exactly_matches(self):
        draft = extractive_draft(self.rag, "invoice 115 used 2872.602 invoice 120 used 2955.445 82.843 MT", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("exactly 82.843 MT", draft.answer)
        self.assertIn("equal to invoice 115 shipment quantity", draft.answer)

    def test_2025_ayaz_fin799_correction_deletes_erroneous_field45a_date(self):
        draft = extractive_draft(self.rag, "LC 086325012036 FIN799 correction delete DATE 22/11/2025 field 45A", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("explicitly instructs deletion", draft.answer)
        self.assertIn("network ACK", draft.answer)
        self.assertIn("not treat the deleted date as an active term", draft.answer)

    def test_2025_ayaz_license_valid_on_invoice_date(self):
        draft = extractive_draft(self.rag, "DGFT authorization 0151027798 valid through 07 March 2026 invoice 09 December 2025", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("within the stated validity", draft.answer)

    def test_2026_muddassir_truck_receipt_pi_reference_is_not_invoice_conflict(self):
        draft = extractive_draft(self.rag, "truck receipt 212714 proforma invoice TOGE/P/013/26-27 commercial invoice TOGE/003/2026-27", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("references the proforma invoice", draft.answer)
        self.assertIn("not the commercial invoice", draft.answer)
        self.assertIn("not an invoice-number conflict", draft.answer)

    def test_2026_muddassir_original_truck_receipt_required(self):
        draft = extractive_draft(self.rag, "LC original truck receipt 212714 non-negotiable copy freight prepaid", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("requires the original truck receipt", draft.answer)
        self.assertIn("NON-NEGOTIABLE COPY", draft.answer)

    def test_2026_vama_mixed_package_sizes_reconcile(self):
        draft = extractive_draft(self.rag, "Vama invoice 004 1000 bags 50 kg 2700 bags 37 kg 149900 kg", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("1,000 bags × 50 kg", draft.answer)
        self.assertIn("2,700 bags × 37 kg", draft.answer)
        self.assertIn("150,270 kg gross", draft.answer)

    def test_2026_vama_MT707_amendment_missing(self):
        draft = extractive_draft(self.rag, "original LC 152500 revised PI 160125 amendment 01 MT707 missing", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("152,500", draft.answer)
        self.assertIn("160,125", draft.answer)
        self.assertIn("MT707 amendment itself is not attached", draft.answer)

    def test_2026_vama_DGFT_authorization_expired_before_invoice(self):
        draft = extractive_draft(self.rag, "DGFT 0151031868 validity 25 September 2026 invoice 12 October 2026 claimed March 2027", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("25-Sep-2026", draft.answer)
        self.assertIn("12-Oct-2026", draft.answer)
        self.assertIn("No renewal/extension document", draft.answer)

    def test_2026_ayaz_invoice003_authorization_sequence_is_scoped(self):
        draft = extractive_draft(self.rag, "invoice 003 used quantity 416.050 previous invoice 002 334.150 shipment 82.000", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("81.900 MT", draft.answer)
        self.assertIn("82.000 MT", draft.answer)
        self.assertIn("obtain the full official DGFT ledger", draft.answer)

    def test_2026_ayaz_authorization_validity_conflicts_with_invoice(self):
        draft = extractive_draft(self.rag, "DGFT authorization 0151027798 validity 07 March 2026 invoice 18 May 2026 claims September 2026", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("07-Mar-2026", draft.answer)
        self.assertIn("18-May-2026", draft.answer)
        self.assertIn("does not extend validity", draft.answer)

    def test_2026_ayaz_authorization_balance_arithmetic_gap(self):
        draft = extractive_draft(self.rag, "authorization 1000 MT used 334.150 balance 565.990", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("665.850", draft.answer)
        self.assertIn("99.860", draft.answer)

    def test_2022_ayaz_radiation_certificate_does_not_prove_strict_lc_limit(self):
        draft = extractive_draft(self.rag, "LC less than 50 Bq radiation certificate not above 50 measured result", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("less than 50", draft.answer)
        self.assertIn("not above 50", draft.answer)
        self.assertIn("does not demonstrate", draft.answer)

    def test_2022_ayaz_three_certificates_share_same_issuer(self):
        draft = extractive_draft(self.rag, "phytosanitary radiation health certificates same engineer issuer SLA 48632", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("115826", draft.answer)
        self.assertIn("115827", draft.answer)
        self.assertIn("115828", draft.answer)

    def test_2023_janata_jute_safta_reference_mismatch_is_retrieved(self):
        draft = extractive_draft(self.rag, "SAFTA certificate reference 11731 BOE Info Type 11734", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("11731", draft.answer)
        self.assertIn("11734", draft.answer)
        self.assertIn("truncated", draft.answer)

    def test_2023_janata_jute_customs_prior_bill_not_out_of_charge(self):
        draft = extractive_draft(self.rag, "Bill of Entry Prior Bill payment out of charge", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("Prior Bill", draft.answer)
        self.assertIn("do not establish final payment", draft.answer)

    def test_2021_saraf_153c_attachment_mismatch_is_retrieved(self):
        draft = extractive_draft(self.rag, "email subject invoice 153C attachment invoice 153E separate SB-5993591", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("subject says invoice 153C", draft.answer)
        self.assertIn("attached four-page PDF is invoice 153E", draft.answer)
        self.assertIn("SB-5993591", draft.answer)

    def test_2021_saraf_153d_gross_difference_is_preserved(self):
        draft = extractive_draft(self.rag, "invoice 153D vehicle checklist gross weight difference", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("50.0175", draft.answer)
        self.assertIn("50.025", draft.answer)
        self.assertIn("7.5 kg", draft.answer)

    def test_2021_saraf_155_checklists_are_incomplete(self):
        draft = extractive_draft(self.rag, "invoice 155C and 155D export checklist page 1 of 2 missing page", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("page 1 of 2", draft.answer)
        self.assertIn("does not include the full vehicle/package total", draft.answer)

    def test_2021_jute_import_two_lots_reconcile_and_stay_separate(self):
        lot02 = extractive_draft(self.rag, "invoice lot 02 truck challan SAFTA Indian Bill of Entry", min_hits=1)
        lot03 = extractive_draft(self.rag, "invoice lot 03 truck challan SAFTA Indian Bill of Entry", min_hits=1)
        self.assertTrue(lot02.sufficient_evidence)
        self.assertTrue(lot03.sufficient_evidence)
        self.assertIn("6,972 kg", lot02.answer)
        self.assertIn("6,972 kg", lot03.answer)
        self.assertNotEqual(lot02.citations, lot03.citations)

    def test_2021_jute_oil_tests_are_reported_without_invented_threshold(self):
        draft = extractive_draft(self.rag, "government jute laboratory oil content dry weight 1.92 1.86", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("1.92 percent", draft.answer)
        self.assertIn("1.86 percent", draft.answer)
        self.assertIn("no acceptance threshold", draft.answer)

    def test_2021_jute_tariff_code_is_flagged_not_decided(self):
        draft = extractive_draft(self.rag, "HS 6305.10.00 SAFTA 63051000 Indian CTH 63051040", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("requires a customs tariff subheading review", draft.answer)
        self.assertIn("do not establish misclassification", draft.answer)

    def test_2021_customs_record_coverage_is_partial(self):
        draft = extractive_draft(self.rag, "customs LEO invoices 006 007 missing invoice 005", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("invoice 005 was not found", draft.answer)

    def test_2022_customs_leo_is_not_claimed_cryptographically_verified(self):
        draft = extractive_draft(self.rag, "customs LEO official digital signature", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("not independently verified", draft.answer)


    def test_2026_vama_invoice_and_MT700_agreement_is_retrievable(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-024 VAMA invoice MT700 wheat bran 22503.3 kg rates", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("agree on the LC identity", draft.answer)
        self.assertIn("Invoice arithmetic reconciles", draft.answer)

    def test_2026_vama_packing_list_OCR_candidates_remain_unconfirmed(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-024 packing list OCR LC reference buyer BIN candidate conflict", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("Visual review", draft.answer)
        self.assertIn("false candidate mismatches", draft.answer)


    def test_2026_vama_truck_receipt_copy_form_is_explicit(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-024 truck receipt 227409 non-negotiable copy full clean set", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("NON-NEGOTIABLE COPY", draft.answer)
        self.assertIn("does not establish", draft.answer)


    def test_2026_vama_authorization_progression_and_prior_gap_are_retrievable(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-024 authorization usage invoice 003 invoice 004 9.9999 MT", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("62.4968 MT", draft.answer)
        self.assertIn("9.9999 MT", draft.answer)
        self.assertIn("has not been located", draft.answer)

    def test_2026_vama_missing_packet_documents_are_not_global_absence(self):
        draft = extractive_draft(self.rag, "RWD-EXIM-024 MT700 certificate of origin insurance shipment advice phytosanitary radiation health fumigation", min_hits=1)
        self.assertTrue(draft.sufficient_evidence)
        self.assertIn("not observed in the retrieved customs-clearance packet", draft.answer)
        self.assertIn("does not prove they are absent elsewhere", draft.answer)


if __name__ == "__main__":
    unittest.main()
