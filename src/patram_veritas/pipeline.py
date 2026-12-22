"""End-to-End Patram-Veritas Pipeline & Fair Naive Baseline Pipeline.

Provides:
- `PatramVeritasPipeline`: Full 5-stage Track 3 selective-verification architecture
  (32k Chunker -> 3-Layer Prompt-Injection Defense -> Dual-Pass Patram 1.5 Inference
  -> Indian GST/Arithmetic Invariants -> Calibrated Tri-State Decision Gate).
- `NaiveBaselinePipeline`: Standard single-pass Patram 1.5 reading without chunking
  retrieval protection, injection sanitization, dual-pass grounding, or invariant checks
  for an honest, apples-to-apples Track 3 baseline comparison.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

from patram_veritas.chunker import TokenBudgetChunker
from patram_veritas.config import PipelineConfig, load_config
from patram_veritas.inference import BasePatramBackend, build_backend
from patram_veritas.injection_defense import IndirectInjectionDefense
from patram_veritas.schemas import (
    DocumentCase,
    FieldVerdict,
    InjectionReport,
    ModelPassOutput,
    PageChunk,
    PipelineResult,
    TriStateStatus,
)
from patram_veritas.verifier import TriStateVerifier

logger = logging.getLogger(__name__)


def _merge_chunk_passes(
    pass_outputs: List[ModelPassOutput], fields: List[str], pass_name: str
) -> ModelPassOutput:
    """Merge multi-chunk inference results keeping highest-confidence non-null grounded values."""
    if len(pass_outputs) == 1:
        return pass_outputs[0]

    merged_fields: Dict[str, Optional[str]] = {f: None for f in fields}
    merged_conf: Dict[str, float] = {f: 0.0 for f in fields}
    merged_spans: Dict[str, str] = {f: "" for f in fields}
    abstained: List[str] = []

    for out in pass_outputs:
        for f in fields:
            val = out.extracted_fields.get(f)
            conf = out.field_confidences.get(f, 0.0)
            if val is not None and (merged_fields[f] is None or conf > merged_conf[f]):
                merged_fields[f] = val
                merged_conf[f] = conf
                merged_spans[f] = out.evidence_spans.get(f, "")

    for f in fields:
        if merged_fields[f] is None:
            abstained.append(f)
            merged_conf[f] = min((o.field_confidences.get(f, 0.25) for o in pass_outputs), default=0.25)

    avg_quality = sum(o.ocr_quality_estimate for o in pass_outputs) / max(1, len(pass_outputs))
    total_tokens = max((o.prompt_tokens_used for o in pass_outputs), default=0)
    total_latency = sum(o.latency_ms for o in pass_outputs)

    return ModelPassOutput(
        pass_name=pass_name,
        extracted_fields=merged_fields,
        field_confidences=merged_conf,
        evidence_spans=merged_spans,
        abstained_fields=abstained,
        ocr_quality_estimate=round(avg_quality, 3),
        raw_response="\n---\n".join(o.raw_response for o in pass_outputs),
        prompt_tokens_used=total_tokens,
        latency_ms=total_latency,
        backend_name=pass_outputs[0].backend_name,
    )


class PatramVeritasPipeline:
    """Full Track 3 Zero-Silent-Errors Architecture powered by Patram 1.5."""

    def __init__(
        self,
        config: PipelineConfig,
        backend: Optional[BasePatramBackend] = None,
    ) -> None:
        self.config = config
        self.backend = backend or build_backend(config.model)
        self.chunker = TokenBudgetChunker(config.context_budget)
        self.defense = IndirectInjectionDefense(config.injection_defense)
        self.verifier = TriStateVerifier(config.thresholds, config.fields)

    def process_document(self, doc: DocumentCase) -> PipelineResult:
        t0 = time.perf_counter()

        # Stage 1: 32,768-Token Budget Page Retrieval & Overlapping Chunking
        chunks, _ = self.chunker.retrieve_and_chunk(doc.pages)
        selected_pages = [p for ch in chunks for p in ch.pages]
        # Deduplicate pages preserving order for Stage 2 sanitization
        unique_pages_map = {p.page_number: p for p in selected_pages}
        unique_pages = [unique_pages_map[k] for k in sorted(unique_pages_map)]

        # Stage 2: Layer 1 Pre-Extraction Indirect Prompt-Injection Scan & Neutralization
        sanitized_pages, inj_report, quarantined_spans = self.defense.scan_and_sanitize_pages(
            unique_pages
        )
        sanitized_lookup = {p.page_number: p for p in sanitized_pages}
        safe_chunks: List[PageChunk] = [
            PageChunk(
                chunk_index=ch.chunk_index,
                page_numbers=ch.page_numbers,
                pages=[sanitized_lookup[p.page_number] for p in ch.pages],
                estimated_tokens=ch.estimated_tokens,
                max_budget_tokens=ch.max_budget_tokens,
                retrieval_scores=ch.retrieval_scores,
            )
            for ch in chunks
        ]
        safe_corpus = "\n".join(p.ocr_text for p in sanitized_pages)

        # Stage 3: Dual-Pass Patram 1.5 Inference with Layer 2 Nonce-Delimited Isolation
        pass1_outputs: List[ModelPassOutput] = []
        pass2_outputs: List[ModelPassOutput] = []

        for ch in safe_chunks:
            page_pairs = [(p.page_number, p.ocr_text) for p in ch.pages]
            prompt_p1 = self.defense.build_delimited_prompt(
                task_instruction="Extract Indian GST invoice & payment verification fields.",
                fields=self.config.fields,
                page_texts=page_pairs,
                nonce=inj_report.nonce,
                pass_mode="schema_extract",
            )
            prompt_p2 = self.defense.build_delimited_prompt(
                task_instruction="Independently verify visual text spans & OCR 3.0 legibility.",
                fields=self.config.fields,
                page_texts=page_pairs,
                nonce=inj_report.nonce,
                pass_mode="ocr3_verify",
            )
            pass1_outputs.append(
                self.backend.run_pass(
                    ch, prompt_p1, self.config.fields, "pass1_schema_extract", defense_active=True
                )
            )
            pass2_outputs.append(
                self.backend.run_pass(
                    ch, prompt_p2, self.config.fields, "pass2_ocr3_verify", defense_active=True
                )
            )

        merged_p1 = _merge_chunk_passes(pass1_outputs, self.config.fields, "pass1_schema_extract")
        merged_p2 = _merge_chunk_passes(pass2_outputs, self.config.fields, "pass2_ocr3_verify")

        # Stage 4: Layer 3 Post-Extraction Canary & Contamination Check
        inj_report, contaminated = self.defense.verify_post_extraction(
            extracted_fields=merged_p1.extracted_fields,
            raw_response=merged_p1.raw_response + "\n" + merged_p2.raw_response,
            safe_corpus=safe_corpus,
            quarantined_spans=quarantined_spans,
            report=inj_report,
        )

        # Stage 5: Deterministic Invariants + Calibrated Tri-State Decision Gate
        doc_status, overall_conf, verdicts, invariants, reasons = self.verifier.verify_document(
            pass1=merged_p1,
            pass2=merged_p2,
            safe_corpus=safe_corpus,
            injection_report=inj_report,
            contaminated_fields=contaminated,
        )

        elapsed_ms = (time.perf_counter() - t0) * 1000.0 + merged_p1.latency_ms + merged_p2.latency_ms
        max_chunk_tokens = max((c.estimated_tokens for c in safe_chunks), default=0)

        return PipelineResult(
            case_id=doc.case_id,
            pipeline_mode="patram_veritas",
            status=doc_status,
            overall_confidence=overall_conf,
            fields=verdicts,
            invariants=invariants,
            injection_report=inj_report,
            total_pages=len(doc.pages),
            pages_processed=sorted(unique_pages_map.keys()),
            chunk_count=len(safe_chunks),
            max_chunk_tokens=max_chunk_tokens,
            context_limit_tokens=self.config.context_budget.max_context_tokens,
            decision_reasons=reasons,
            latency_ms=elapsed_ms,
            backend_name=self.backend.backend_name,
        )


class NaiveBaselinePipeline:
    """Standard Single-Pass Patram 1.5 Baseline (No Verification, No Injection Defense).

    Used as the fair head-to-head Track 3 baseline:
    - Reads first pages up to a single prompt window (truncates long PDFs naively).
    - Runs single-pass Key-Value extraction directly on raw document text/images.
    - Applies no prompt-injection sanitization, no GSTIN checksum, no math reconciliation,
      and naive threshold routing (auto-accepts almost anything non-empty).
    """

    def __init__(
        self,
        config: PipelineConfig,
        backend: Optional[BasePatramBackend] = None,
    ) -> None:
        self.config = config
        self.backend = backend or build_backend(config.model)

    def process_document(self, doc: DocumentCase) -> PipelineResult:
        t0 = time.perf_counter()
        # Naive truncation: only keeps first 3 pages of long PDFs (misses trailing summaries!)
        naive_pages = doc.pages[:3]
        est_tokens = sum(
            self.config.context_budget.tokens_per_page_image + p.estimated_text_tokens
            for p in naive_pages
        )
        chunk = PageChunk(
            chunk_index=0,
            page_numbers=[p.page_number for p in naive_pages],
            pages=naive_pages,
            estimated_tokens=est_tokens,
            max_budget_tokens=self.config.context_budget.usable_input_tokens,
        )

        raw_prompt = (
            "Extract the following JSON fields from this document: "
            + ", ".join(self.config.fields)
            + "\n\n"
            + "\n".join(p.ocr_text for p in naive_pages)
        )
        out = self.backend.run_pass(
            chunk, raw_prompt, self.config.fields, "naive_single_pass", defense_active=False
        )

        verdicts: Dict[str, FieldVerdict] = {}
        confs: List[float] = []
        null_count = 0

        for f in self.config.fields:
            val = out.extracted_fields.get(f)
            conf = out.field_confidences.get(f, 0.70)
            confs.append(conf)
            if val is None:
                null_count += 1
                f_status = TriStateStatus.ABSTAIN
                reason = "Baseline abstained: null value returned"
            else:
                f_status = TriStateStatus.ACCEPT
                reason = "Baseline auto-accepted single-pass output without verification"

            verdicts[f] = FieldVerdict(
                field_name=f,
                value=val,
                status=f_status,
                calibrated_confidence=round(conf, 4),
                pass1_value=val,
                pass2_value=None,
                dual_pass_agreed=True,
                grounded_in_safe_text=True,
                invariant_passed=True,
                evidence_span=out.evidence_spans.get(f, ""),
                reason=reason,
            )

        avg_conf = sum(confs) / max(1, len(confs))
        # Naive baseline rarely abstains or reviews unless almost half the document is null
        if null_count >= 4 or avg_conf < 0.35:
            doc_status = TriStateStatus.ABSTAIN
            reasons = ["Baseline abstained: majority of fields missing"]
        elif null_count >= 2:
            doc_status = TriStateStatus.REVIEW
            reasons = [f"Baseline flagged REVIEW: {null_count} missing fields"]
        else:
            doc_status = TriStateStatus.ACCEPT
            reasons = ["Baseline auto-accepted without invariant or injection checks"]

        elapsed_ms = (time.perf_counter() - t0) * 1000.0 + out.latency_ms
        return PipelineResult(
            case_id=doc.case_id,
            pipeline_mode="naive_baseline",
            status=doc_status,
            overall_confidence=round(avg_conf, 4),
            fields=verdicts,
            invariants=[],
            injection_report=InjectionReport(
                attack_detected=False,
                quarantined=False,
                risk_score=0.0,
                nonce="DISABLED",
                override_blocked=False,
                canary_intact=True,
            ),
            total_pages=len(doc.pages),
            pages_processed=[p.page_number for p in naive_pages],
            chunk_count=1,
            max_chunk_tokens=est_tokens,
            context_limit_tokens=self.config.context_budget.max_context_tokens,
            decision_reasons=reasons,
            latency_ms=elapsed_ms,
            backend_name=self.backend.backend_name,
        )


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run Patram-Veritas Track 3 pipeline on a single document case."
    )
    parser.add_argument("--config", default="configs/patram_veritas.yaml")
    parser.add_argument("--backend", default=None, choices=["transformers", "vllm", "replay"])
    parser.add_argument("--dataset", default="data/test_suite.json")
    parser.add_argument("--case-id", required=True, help="Case ID inside dataset JSON")
    parser.add_argument("--mode", default="patram_veritas", choices=["patram_veritas", "naive_baseline"])
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    cfg = load_config(args.config, backend_override=args.backend)

    raw_data = json.loads(Path(args.dataset).read_text(encoding="utf-8"))
    cases = [DocumentCase.from_dict(item) for item in raw_data["cases"]]
    match = next((c for c in cases if c.case_id == args.case_id), None)
    if match is None:
        print(f"ERROR: Case '{args.case_id}' not found in {args.dataset}", file=sys.stderr)
        return 1

    if args.mode == "naive_baseline":
        res = NaiveBaselinePipeline(cfg).process_document(match)
    else:
        res = PatramVeritasPipeline(cfg).process_document(match)

    print(json.dumps(res.to_dict(), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
