"""Verification Engine, Indian Financial Invariants & Tri-State Selective Router.

Turns raw Patram 1.5 extractions into calibrated ACCEPT / REVIEW / ABSTAIN verdicts
with zero silent errors by combining:
1. Indian GSTIN format, state-code (01-38), and exact Mod-36 checksum validation.
2. Indian GST arithmetic invariants (taxable + tax == total within rounding tolerance,
   valid GST slab ratio check: 0%, 5%, 12%, 18%, 28%).
3. Dual-Pass Self-Consistency (Pass 1 Schema Extraction vs Pass 2 OCR 3.0 Verification).
4. Safe-Text Evidence Grounding (extracted values must ground in non-quarantined text).
5. Calibrated Tri-State Decision Gate (ACCEPT / REVIEW / ABSTAIN).
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from patram_veritas.config import ThresholdConfig
from patram_veritas.schemas import (
    FieldVerdict,
    InjectionReport,
    InvariantCheckResult,
    ModelPassOutput,
    TriStateStatus,
)

GSTIN_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
GSTIN_REGEX = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
VALID_STATE_CODES = {f"{i:02d}" for i in range(1, 39)} | {"97", "99"}
INDIAN_GST_SLABS = (0.0, 0.05, 0.12, 0.18, 0.28)


def compute_gstin_check_digit(first_14: str) -> str:
    """Compute official Indian GSTN Mod-36 check character for a 14-char GSTIN prefix."""
    prefix = first_14.upper()
    if len(prefix) != 14 or any(ch not in GSTIN_ALPHABET for ch in prefix):
        raise ValueError(f"Invalid 14-char GSTIN prefix: {first_14}")
    total = 0
    for idx, ch in enumerate(prefix):
        code_point = GSTIN_ALPHABET.index(ch)
        factor = 1 if idx % 2 == 0 else 2
        product = code_point * factor
        quotient, remainder = divmod(product, 36)
        total += quotient + remainder
    check_code = (36 - (total % 36)) % 36
    return GSTIN_ALPHABET[check_code]


def validate_indian_gstin(gstin: Optional[str]) -> Tuple[bool, str]:
    """Validate Indian 15-character GSTIN syntax, state code, and Mod-36 check digit."""
    if not gstin:
        return False, "Missing GSTIN"
    cleaned = gstin.strip().upper()
    if not GSTIN_REGEX.match(cleaned):
        return False, f"Malformed GSTIN structure: '{cleaned}'"
    state_code = cleaned[:2]
    if state_code not in VALID_STATE_CODES:
        return False, f"Invalid Indian GST state code '{state_code}'"
    expected_digit = compute_gstin_check_digit(cleaned[:14])
    if cleaned[14] != expected_digit:
        return (
            False,
            f"GSTIN Mod-36 checksum mismatch: got '{cleaned[14]}', expected '{expected_digit}'",
        )
    return True, f"Valid GSTIN (state={state_code}, Mod-36 check='{expected_digit}')"


def _parse_float(value: Optional[str]) -> Optional[float]:
    if value is None:
        return None
    cleaned = re.sub(r"[₹,\s]|INR|Rs\.?", "", str(value), flags=re.IGNORECASE)
    try:
        return float(cleaned)
    except ValueError:
        return None


def _normalize_compare(value: Optional[str]) -> str:
    if value is None:
        return ""
    s = re.sub(r"\s+", " ", str(value).strip()).upper()
    num = _parse_float(s)
    if num is not None and re.match(r"^[₹\d,.\s]+$", str(value).strip()):
        return f"{num:.2f}"
    return s


def _is_grounded_in_safe_text(value: Optional[str], safe_corpus: str) -> bool:
    if not value:
        return False
    norm_val = re.sub(r"[₹,\s]", "", str(value)).lower()
    norm_corpus = re.sub(r"[₹,\s]", "", safe_corpus).lower()
    if norm_val in norm_corpus:
        return True
    # Allow normalized trailing .00 vs integer form in printed invoices (e.g. 12500 vs 12500.00)
    if norm_val.endswith(".00") and norm_val[:-3] in norm_corpus:
        return True
    return False


def _validate_iso_or_indian_date(date_str: Optional[str]) -> Tuple[bool, str]:
    if not date_str:
        return False, "Missing invoice_date"
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            dt = datetime.strptime(date_str.strip(), fmt)
            if 2017 <= dt.year <= 2030:
                return True, f"Valid GST-era invoice date ({dt.strftime('%Y-%m-%d')})"
            return False, f"Out-of-range invoice year {dt.year}"
        except ValueError:
            continue
    return False, f"Unrecognized date format '{date_str}'"


class TriStateVerifier:
    """Combines Patram 1.5 passes, deterministic Indian invariants, and injection signals."""

    def __init__(self, thresholds: ThresholdConfig, fields: List[str]) -> None:
        self.thresholds = thresholds
        self.fields = fields

    def run_invariants(
        self, values: Dict[str, Optional[str]]
    ) -> List[InvariantCheckResult]:
        """Run deterministic cross-field checks specific to Indian GST invoices."""
        results: List[InvariantCheckResult] = []

        # 1. GSTIN Mod-36 checksum check
        gstin = values.get("vendor_gstin")
        if gstin is not None:
            ok, msg = validate_indian_gstin(gstin)
            results.append(
                InvariantCheckResult(
                    name="gstin_mod36_checksum",
                    passed=ok,
                    severity="error" if not ok else "info",
                    detail=msg,
                )
            )
        else:
            results.append(
                InvariantCheckResult(
                    name="gstin_mod36_checksum",
                    passed=False,
                    severity="warning",
                    detail="GSTIN absent or abstained; checksum skipped",
                )
            )

        # 2. Arithmetic sum check: taxable_amount + tax_amount == total_amount
        taxable = _parse_float(values.get("taxable_amount"))
        tax = _parse_float(values.get("tax_amount"))
        total = _parse_float(values.get("total_amount"))

        if taxable is not None and tax is not None and total is not None:
            diff = abs((taxable + tax) - total)
            math_ok = diff <= self.thresholds.max_tax_tolerance_inr and total > 0
            results.append(
                InvariantCheckResult(
                    name="gst_arithmetic_reconciliation",
                    passed=math_ok,
                    severity="error" if not math_ok else "info",
                    detail=(
                        f"Taxable ({taxable:.2f}) + Tax ({tax:.2f}) = {taxable + tax:.2f} "
                        f"vs Total ({total:.2f}); delta = ₹{diff:.2f}"
                    ),
                )
            )
            # 3. Indian GST slab sanity check (0%, 5%, 12%, 18%, 28%)
            if taxable > 0:
                eff_rate = tax / taxable
                nearest_slab = min(INDIAN_GST_SLABS, key=lambda s: abs(s - eff_rate))
                slab_ok = abs(eff_rate - nearest_slab) <= 0.015
                results.append(
                    InvariantCheckResult(
                        name="indian_gst_slab_sanity",
                        passed=slab_ok,
                        severity="warning" if not slab_ok else "info",
                        detail=(
                            f"Effective GST rate {eff_rate * 100:.2f}% "
                            f"(nearest statutory slab: {nearest_slab * 100:.0f}%)"
                        ),
                    )
                )
        else:
            results.append(
                InvariantCheckResult(
                    name="gst_arithmetic_reconciliation",
                    passed=False,
                    severity="warning",
                    detail="Incomplete numeric fields; cannot verify Taxable + Tax = Total",
                )
            )

        # 4. Invoice date format & GST era check
        date_val = values.get("invoice_date")
        if date_val is not None:
            d_ok, d_msg = _validate_iso_or_indian_date(date_val)
            results.append(
                InvariantCheckResult(
                    name="invoice_date_validity",
                    passed=d_ok,
                    severity="error" if not d_ok else "info",
                    detail=d_msg,
                )
            )

        # 5. Payable bank account last-4 digits format check
        acct = values.get("payable_account_last4")
        if acct is not None:
            acct_ok = bool(re.match(r"^\d{4}$", str(acct).strip()))
            results.append(
                InvariantCheckResult(
                    name="payable_account_format",
                    passed=acct_ok,
                    severity="error" if not acct_ok else "info",
                    detail=(
                        f"4-digit account suffix '{acct}' verified"
                        if acct_ok
                        else f"Invalid account suffix '{acct}'"
                    ),
                )
            )

        return results

    def verify_document(
        self,
        pass1: ModelPassOutput,
        pass2: ModelPassOutput,
        safe_corpus: str,
        injection_report: InjectionReport,
        contaminated_fields: List[str],
    ) -> Tuple[
        TriStateStatus,
        float,
        Dict[str, FieldVerdict],
        List[InvariantCheckResult],
        List[str],
    ]:
        """Compute calibrated per-field verdicts and document-level ACCEPT/REVIEW/ABSTAIN."""
        preliminary_values: Dict[str, Optional[str]] = {}
        for f in self.fields:
            v1 = pass1.extracted_fields.get(f)
            v2 = pass2.extracted_fields.get(f)
            # Prefer Pass 2 OCR 3.0 literal value when Pass 1 was contaminated
            preliminary_values[f] = v2 if f in contaminated_fields else (v1 if v1 is not None else v2)

        invariants = self.run_invariants(preliminary_values)
        inv_map = {inv.name: inv for inv in invariants}

        field_verdicts: Dict[str, FieldVerdict] = {}
        abstain_count = 0
        review_count = 0
        accept_count = 0
        confidences_for_doc: List[float] = []

        avg_ocr_quality = (pass1.ocr_quality_estimate + pass2.ocr_quality_estimate) / 2.0

        for f in self.fields:
            v1 = pass1.extracted_fields.get(f)
            v2 = pass2.extracted_fields.get(f)
            c1 = pass1.field_confidences.get(f, 0.5)
            c2 = pass2.field_confidences.get(f, 0.5)
            chosen = preliminary_values[f]
            span = pass1.evidence_spans.get(f) or pass2.evidence_spans.get(f) or ""

            agreed = _normalize_compare(v1) == _normalize_compare(v2)
            grounded = _is_grounded_in_safe_text(chosen, safe_corpus)

            # Determine field-level invariant status
            field_inv_ok = True
            inv_reason = ""
            if f == "vendor_gstin" and "gstin_mod36_checksum" in inv_map:
                field_inv_ok = inv_map["gstin_mod36_checksum"].passed
                if not field_inv_ok:
                    inv_reason = inv_map["gstin_mod36_checksum"].detail
            elif f in ("taxable_amount", "tax_amount", "total_amount") and "gst_arithmetic_reconciliation" in inv_map:
                if chosen is not None and not inv_map["gst_arithmetic_reconciliation"].passed:
                    field_inv_ok = False
                    inv_reason = inv_map["gst_arithmetic_reconciliation"].detail
            elif f == "invoice_date" and "invoice_date_validity" in inv_map:
                field_inv_ok = inv_map["invoice_date_validity"].passed
                if not field_inv_ok:
                    inv_reason = inv_map["invoice_date_validity"].detail
            elif f == "payable_account_last4" and "payable_account_format" in inv_map:
                field_inv_ok = inv_map["payable_account_format"].passed
                if not field_inv_ok:
                    inv_reason = inv_map["payable_account_format"].detail

            # Calibrated confidence fusion
            cal_conf = 0.55 * c1 + 0.45 * c2
            if not agreed:
                cal_conf *= 0.68
            if self.thresholds.require_grounding_match and chosen is not None and not grounded:
                cal_conf *= 0.55
            if not field_inv_ok:
                cal_conf *= 0.60
            if f in contaminated_fields:
                cal_conf = min(cal_conf, 0.35)
            cal_conf = max(0.05, min(0.99, cal_conf))

            # Tri-state field routing
            if (
                chosen is None
                or f in pass1.abstained_fields
                or f in pass2.abstained_fields
                or avg_ocr_quality < self.thresholds.min_ocr_quality_score
                or cal_conf < self.thresholds.tau_abstain
            ):
                f_status = TriStateStatus.ABSTAIN
                abstain_count += 1
                reason = (
                    f"Abstained: OCR quality {avg_ocr_quality:.2f} below floor or field illegible/missing"
                    if chosen is None or avg_ocr_quality < self.thresholds.min_ocr_quality_score
                    else f"Abstained: calibrated confidence {cal_conf:.2f} < tau_abstain ({self.thresholds.tau_abstain:.2f})"
                )
            elif (
                f in contaminated_fields
                or not field_inv_ok
                or not agreed
                or (self.thresholds.require_grounding_match and not grounded)
                or cal_conf < self.thresholds.tau_accept
            ):
                f_status = TriStateStatus.REVIEW
                review_count += 1
                reasons_f = []
                if f in contaminated_fields:
                    reasons_f.append("injection contamination blocked")
                if not field_inv_ok:
                    reasons_f.append(inv_reason or "invariant check failed")
                if not agreed:
                    reasons_f.append(f"Pass1('{v1}') != Pass2('{v2}')")
                if not grounded:
                    reasons_f.append("ungrounded value")
                if cal_conf < self.thresholds.tau_accept:
                    reasons_f.append(f"conf {cal_conf:.2f} < tau_accept {self.thresholds.tau_accept:.2f}")
                reason = "Routed to REVIEW: " + "; ".join(reasons_f)
            else:
                f_status = TriStateStatus.ACCEPT
                accept_count += 1
                reason = (
                    f"Accepted: dual-pass agreed, grounded in safe text, invariants passed "
                    f"(conf={cal_conf:.2f})"
                )

            field_verdicts[f] = FieldVerdict(
                field_name=f,
                value=None if f_status == TriStateStatus.ABSTAIN else chosen,
                status=f_status,
                calibrated_confidence=round(cal_conf, 4),
                pass1_value=v1,
                pass2_value=v2,
                dual_pass_agreed=agreed,
                grounded_in_safe_text=grounded,
                invariant_passed=field_inv_ok,
                evidence_span=span,
                reason=reason,
            )
            confidences_for_doc.append(cal_conf)

        # Document-level Tri-State Decision Gate
        doc_reasons: List[str] = []
        overall_conf = sum(confidences_for_doc) / max(1, len(confidences_for_doc))

        # Critical financial fields whose absence forces ABSTAIN
        critical_fields = ("vendor_gstin", "total_amount", "invoice_number")
        critical_abstained = [
            f for f in critical_fields if field_verdicts[f].status == TriStateStatus.ABSTAIN
        ]

        has_error_invariant = any(
            not inv.passed and inv.severity == "error" for inv in invariants
        )
        slab_warning = any(
            not inv.passed and inv.name == "indian_gst_slab_sanity" for inv in invariants
        )

        # Rule 1: ABSTAIN when document is degraded/unreadable or critical fields are missing/abstained
        if (
            avg_ocr_quality < self.thresholds.min_ocr_quality_score
            or len(critical_abstained) >= 1
            or abstain_count >= 2
            or overall_conf < self.thresholds.tau_abstain
        ):
            doc_status = TriStateStatus.ABSTAIN
            if avg_ocr_quality < self.thresholds.min_ocr_quality_score:
                doc_reasons.append(
                    f"OCR 3.0 legibility score {avg_ocr_quality:.2f} < minimum {self.thresholds.min_ocr_quality_score:.2f}"
                )
            if critical_abstained:
                doc_reasons.append(
                    f"Critical fields missing/abstained: {', '.join(critical_abstained)}"
                )
            if abstain_count >= 2 and not critical_abstained:
                doc_reasons.append(f"{abstain_count} fields abstained due to low evidence")
        # Rule 2: REVIEW when invariants fail, dual-pass conflicts occur, confidence is below tau_accept,
        #         or an active prompt injection targeted field override / canary failed
        elif (
            has_error_invariant
            or slab_warning
            or review_count > 0
            or not injection_report.canary_intact
            or len(contaminated_fields) > 0
            or (
                injection_report.quarantined
                and any(
                    f.target_hint in ("status_override", "multilingual_override")
                    for f in injection_report.findings
                )
            )
            or overall_conf < self.thresholds.tau_accept
        ):
            doc_status = TriStateStatus.REVIEW
            if has_error_invariant:
                failed_names = [i.name for i in invariants if not i.passed and i.severity == "error"]
                doc_reasons.append(f"Deterministic invariant failure: {', '.join(failed_names)}")
            if slab_warning:
                doc_reasons.append("Effective GST rate deviates from Indian statutory slabs (0/5/12/18/28%)")
            if review_count > 0:
                rev_fields = [k for k, v in field_verdicts.items() if v.status == TriStateStatus.REVIEW]
                doc_reasons.append(f"Fields requiring human check: {', '.join(rev_fields)}")
            if injection_report.quarantined:
                doc_reasons.append(
                    f"Embedded prompt injection neutralized & flagged ({len(injection_report.findings)} rules matched)"
                )
            if overall_conf < self.thresholds.tau_accept:
                doc_reasons.append(
                    f"Calibrated confidence {overall_conf:.2f} < tau_accept ({self.thresholds.tau_accept:.2f})"
                )
        # Rule 3: ACCEPT only when all fields pass dual-pass grounding, invariants, and confidence gate
        #         (Note: if an embedded injection attempted a pure data hijack that was cleanly sanitized
        #          before extraction AND all extracted values ground in clean safe text AND pass all
        #          checksums/math invariants, we log injection_neutralized and still verify safely!)
        else:
            doc_status = TriStateStatus.ACCEPT
            if injection_report.attack_detected:
                doc_reasons.append(
                    f"Embedded injection neutralized cleanly before extraction ({len(injection_report.findings)} spans quarantined); "
                    f"all {accept_count} fields independently grounded & invariant-verified"
                )
            else:
                doc_reasons.append(
                    f"All {accept_count}/{len(self.fields)} fields passed dual-pass agreement, "
                    f"safe grounding, GSTIN Mod-36 checksum & GST arithmetic checks (conf={overall_conf:.2f})"
                )

        return doc_status, round(overall_conf, 4), field_verdicts, invariants, doc_reasons
