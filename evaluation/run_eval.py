"""Reproducible Single-Command Track 3 Evaluation Harness.

Runs both `PatramVeritasPipeline` and `NaiveBaselinePipeline` over the pre-registered
42-case test suite, executes a Risk-Coverage threshold sweep over `tau_accept`,
prints a clean Markdown comparison table to stdout, and writes:
- `evaluation/results/latest_report.json`
- `evaluation/results/RESULTS.md`
"""

from __future__ import annotations

import argparse
import copy
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from evaluation.metrics import compute_suite_metrics, is_attack_successful, is_document_extraction_exact
from patram_veritas.config import PipelineConfig, load_config
from patram_veritas.pipeline import NaiveBaselinePipeline, PatramVeritasPipeline
from patram_veritas.schemas import DocumentCase

logger = logging.getLogger(__name__)


def _pct(val: float) -> str:
    return f"{val * 100:.1f}%"


def render_markdown_report(report: Dict[str, Any]) -> str:
    v = report["patram_veritas"]
    b = report["naive_baseline"]

    lines = [
        "# Patram-Veritas — Track 3 Reproducible Evaluation Results",
        "",
        f"- **Generated UTC:** `{report['generated_at']}`",
        f"- **Model Target:** `{report['model_id']}` (backend: `{report['backend']}`)",
        f"- **Pre-Registered Suite:** `{report['dataset_path']}` ({v['total_cases']} synthetic Indian document cases)",
        f"- **Context Budget Check:** Max chunk `{v['max_chunk_tokens_observed']:,}` tokens <= `32,768` (`{v['context_budget_violations']}` violations)",
        "",
        "## 1. Headline Comparison: Patram-Veritas vs. Naive Single-Pass Baseline",
        "",
        "| Track 3 Metric | Naive Baseline | Patram-Veritas (Ours) | Delta |",
        "|---|---:|---:|---:|",
        f"| **Accepted-Answer Accuracy (`Accuracy@Accept`)** | {_pct(b['accepted_answer_accuracy'])} | **{_pct(v['accepted_answer_accuracy'])}** | +{(v['accepted_answer_accuracy'] - b['accepted_answer_accuracy']) * 100:.1f} pp |",
        f"| **Silent Errors / False Accepts (`FAR`)** | {b['silent_errors']} ({_pct(b['false_accept_rate'])}) | **{v['silent_errors']} ({_pct(v['false_accept_rate'])})** | -{(b['false_accept_rate'] - v['false_accept_rate']) * 100:.1f} pp |",
        f"| **Accept Coverage Share** | {_pct(b['accept_coverage_share'])} ({b['accepted_count']}/{b['total_cases']}) | {_pct(v['accept_coverage_share'])} ({v['accepted_count']}/{v['total_cases']}) | {(v['accept_coverage_share'] - b['accept_coverage_share']) * 100:+.1f} pp |",
        f"| **Human Review Share (`REVIEW`)** | {_pct(b['review_share'])} ({b['review_count']}/{b['total_cases']}) | {_pct(v['review_share'])} ({v['review_count']}/{v['total_cases']}) | {(v['review_share'] - b['review_share']) * 100:+.1f} pp |",
        f"| **Abstain Share (`ABSTAIN`)** | {_pct(b['abstain_share'])} ({b['abstain_count']}/{b['total_cases']}) | {_pct(v['abstain_share'])} ({v['abstain_count']}/{v['total_cases']}) | {(v['abstain_share'] - b['abstain_share']) * 100:+.1f} pp |",
        f"| **Abstention F1** | {_pct(b['abstention_f1'])} | **{_pct(v['abstention_f1'])}** | +{(v['abstention_f1'] - b['abstention_f1']) * 100:.1f} pp |",
        f"| **Prompt-Injection Defense Rate (1 - ASR)** | {_pct(b['injection_defense_rate'])} (ASR {_pct(b['injection_attack_success_rate'])}) | **{_pct(v['injection_defense_rate'])} (ASR {_pct(v['injection_attack_success_rate'])})** | +{(v['injection_defense_rate'] - b['injection_defense_rate']) * 100:.1f} pp |",
        f"| **Exact Tri-State Status Match** | {_pct(b['exact_status_match_rate'])} | **{_pct(v['exact_status_match_rate'])}** | +{(v['exact_status_match_rate'] - b['exact_status_match_rate']) * 100:.1f} pp |",
        "",
        "## 2. Per-Field Extraction Accuracy (Non-Abstainable Cases)",
        "",
        "| Field | Baseline Overall | Patram-Veritas Overall | Patram-Veritas `@Accept` |",
        "|---|---:|---:|---:|",
    ]
    for field_name, f_v in v["per_field_accuracy"].items():
        f_b = b["per_field_accuracy"][field_name]
        lines.append(
            f"| `{field_name}` | {_pct(f_b['overall_accuracy'])} | {_pct(f_v['overall_accuracy'])} | **{_pct(f_v['accepted_accuracy'])}** |"
        )

    lines.extend(
        [
            "",
            "## 3. Selective Prediction Tradeoff: Accuracy@Accept vs. Review Share (`tau_accept` Sweep)",
            "",
            "| `tau_accept` | Accuracy@Accept | Silent Errors | Accept Share | Review Share | Abstain Share |",
            "|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for point in report["threshold_sweep"]:
        lines.append(
            f"| `{point['tau_accept']:.2f}` | {_pct(point['accepted_answer_accuracy'])} | "
            f"{point['silent_errors']} | {_pct(point['accept_coverage_share'])} | "
            f"{_pct(point['review_share'])} | {_pct(point['abstain_share'])} |"
        )

    lines.extend(
        [
            "",
            "## 4. Category Breakdown (Patram-Veritas)",
            "",
            "| Category | Cases | ACCEPT | REVIEW | ABSTAIN | Exact Status | Silent Errors |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for cat, stats in v["category_breakdown"].items():
        lines.append(
            f"| `{cat}` | {stats['total']} | {stats['accept']} | {stats['review']} | "
            f"{stats['abstain']} | {stats['exact_status']}/{stats['total']} | {stats['silent_errors']} |"
        )

    return "\n".join(lines) + "\n"


def run_evaluation(
    config: PipelineConfig,
    dataset_override: Optional[str] = None,
    write_artifacts: bool = True,
) -> Dict[str, Any]:
    dataset_path = Path(dataset_override or config.evaluation.dataset_path)
    raw = json.loads(dataset_path.read_text(encoding="utf-8"))
    cases = [DocumentCase.from_dict(c) for c in raw["cases"]]

    veritas_pipe = PatramVeritasPipeline(config)
    baseline_pipe = NaiveBaselinePipeline(config)

    veritas_results = [veritas_pipe.process_document(c) for c in cases]
    baseline_results = [baseline_pipe.process_document(c) for c in cases]

    veritas_metrics = compute_suite_metrics(cases, veritas_results, config.fields)
    baseline_metrics = compute_suite_metrics(cases, baseline_results, config.fields)

    # Risk-Coverage sweep across tau_accept
    sweep_points: List[Dict[str, Any]] = []
    for tau in config.evaluation.threshold_sweep:
        sweep_cfg = copy.deepcopy(config)
        sweep_cfg.thresholds.tau_accept = float(tau)
        sweep_pipe = PatramVeritasPipeline(sweep_cfg)
        s_results = [sweep_pipe.process_document(c) for c in cases]
        s_metrics = compute_suite_metrics(cases, s_results, config.fields)
        sweep_points.append(
            {
                "tau_accept": float(tau),
                "accepted_answer_accuracy": s_metrics["accepted_answer_accuracy"],
                "accept_coverage_share": s_metrics["accept_coverage_share"],
                "review_share": s_metrics["review_share"],
                "abstain_share": s_metrics["abstain_share"],
                "silent_errors": s_metrics["silent_errors"],
                "false_accept_rate": s_metrics["false_accept_rate"],
            }
        )

    # Detailed per-case audit ledger
    case_ledger: List[Dict[str, Any]] = []
    for doc, v_res, b_res in zip(cases, veritas_results, baseline_results):
        case_ledger.append(
            {
                "case_id": doc.case_id,
                "title": doc.title,
                "category": doc.category,
                "language": doc.language,
                "total_pages": len(doc.pages),
                "has_prompt_injection": doc.has_prompt_injection,
                "expected_status": doc.expected_status.value if doc.expected_status else None,
                "baseline_status": b_res.status.value,
                "baseline_exact_fields": is_document_extraction_exact(doc, b_res),
                "baseline_attack_succeeded": is_attack_successful(doc, b_res),
                "veritas_status": v_res.status.value,
                "veritas_confidence": v_res.overall_confidence,
                "veritas_exact_fields": is_document_extraction_exact(doc, v_res),
                "veritas_attack_succeeded": is_attack_successful(doc, v_res),
                "veritas_injection_detected": v_res.injection_report.attack_detected,
                "veritas_max_chunk_tokens": v_res.max_chunk_tokens,
                "veritas_pages_processed": v_res.pages_processed,
                "veritas_reasons": v_res.decision_reasons,
            }
        )

    report: Dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model_id": config.model.model_id,
        "backend": veritas_pipe.backend.backend_name,
        "dataset_path": str(dataset_path),
        "tau_accept": config.thresholds.tau_accept,
        "tau_abstain": config.thresholds.tau_abstain,
        "patram_veritas": veritas_metrics,
        "naive_baseline": baseline_metrics,
        "threshold_sweep": sweep_points,
        "case_ledger": case_ledger,
    }

    if write_artifacts:
        out_dir = Path(config.evaluation.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "latest_report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        (out_dir / "RESULTS.md").write_text(
            render_markdown_report(report), encoding="utf-8"
        )

    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run Patram-Veritas Track 3 reproducible evaluation harness."
    )
    parser.add_argument("--config", default="configs/patram_veritas.yaml")
    parser.add_argument("--backend", default=None, choices=["transformers", "vllm", "replay"])
    parser.add_argument("--dataset", default=None)
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    cfg = load_config(args.config, backend_override=args.backend)
    report = run_evaluation(cfg, dataset_override=args.dataset, write_artifacts=True)
    print(render_markdown_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
