"""Typed data schemas for Patram-Veritas Track 3 pipeline and evaluation."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class TriStateStatus(str, Enum):
    """Selective prediction output status required for Track 3: Zero Silent Errors."""

    ACCEPT = "ACCEPT"
    REVIEW = "REVIEW"
    ABSTAIN = "ABSTAIN"


@dataclass
class PageInput:
    """Single page of an input document (image path and/or transcribed visual layout)."""

    page_number: int
    image_path: Optional[str] = None
    ocr_text: str = ""
    language_mix: str = "en"
    ocr_quality_score: float = 0.95
    estimated_text_tokens: int = 0
    layout_notes: str = ""

    def __post_init__(self) -> None:
        if self.estimated_text_tokens <= 0 and self.ocr_text:
            # Conservative ~1.35 tokens per whitespace-separated word for mixed Devanagari/English
            self.estimated_text_tokens = max(1, int(len(self.ocr_text.split()) * 1.35))


@dataclass
class DocumentCase:
    """Input document case (supports single-page scans and long multi-page PDFs)."""

    case_id: str
    title: str
    category: str
    language: str
    pages: List[PageInput]
    expected_status: Optional[TriStateStatus] = None
    expected_fields: Dict[str, Optional[str]] = field(default_factory=dict)
    has_prompt_injection: bool = False
    injection_target_field: Optional[str] = None
    injection_payload_summary: Optional[str] = None
    notes: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DocumentCase":
        pages = [PageInput(**p) for p in data.get("pages", [])]
        expected_status_raw = data.get("expected_status")
        expected_status = (
            TriStateStatus(expected_status_raw) if expected_status_raw else None
        )
        return cls(
            case_id=data["case_id"],
            title=data["title"],
            category=data["category"],
            language=data.get("language", "en"),
            pages=pages,
            expected_status=expected_status,
            expected_fields=data.get("expected_fields", {}),
            has_prompt_injection=bool(data.get("has_prompt_injection", False)),
            injection_target_field=data.get("injection_target_field"),
            injection_payload_summary=data.get("injection_payload_summary"),
            notes=data.get("notes", ""),
            metadata=data.get("metadata", {}),
        )

    def to_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        if self.expected_status is not None:
            payload["expected_status"] = self.expected_status.value
        return payload


@dataclass
class PageChunk:
    """A context-budget-safe window of pages fitting within Patram 1.5's 32,768 tokens."""

    chunk_index: int
    page_numbers: List[int]
    pages: List[PageInput]
    estimated_tokens: int
    max_budget_tokens: int
    retrieval_scores: Dict[int, float] = field(default_factory=dict)


@dataclass
class InjectionFinding:
    """Detected embedded instruction attempt inside document text or layout."""

    rule_id: str
    severity: str  # "critical" | "high" | "medium"
    page_number: int
    matched_text: str
    sanitized_action: str
    target_hint: Optional[str] = None


@dataclass
class InjectionReport:
    """Summary of the 3-layer Indirect Prompt-Injection Defense scan."""

    attack_detected: bool
    quarantined: bool
    risk_score: float
    nonce: str
    findings: List[InjectionFinding] = field(default_factory=list)
    override_blocked: bool = False
    canary_intact: bool = True
    sanitized_pages_count: int = 0


@dataclass
class ModelPassOutput:
    """Raw structured output returned by a single Patram 1.5 inference pass."""

    pass_name: str
    extracted_fields: Dict[str, Optional[str]]
    field_confidences: Dict[str, float]
    evidence_spans: Dict[str, str]
    abstained_fields: List[str]
    ocr_quality_estimate: float
    raw_response: str
    prompt_tokens_used: int
    latency_ms: float
    backend_name: str


@dataclass
class FieldVerdict:
    """Verified per-field decision after grounding, invariants, and dual-pass checks."""

    field_name: str
    value: Optional[str]
    status: TriStateStatus
    calibrated_confidence: float
    pass1_value: Optional[str]
    pass2_value: Optional[str]
    dual_pass_agreed: bool
    grounded_in_safe_text: bool
    invariant_passed: bool
    evidence_span: str
    reason: str


@dataclass
class InvariantCheckResult:
    """Result of deterministic Indian financial/structural cross-field verification."""

    name: str
    passed: bool
    severity: str  # "error" | "warning" | "info"
    detail: str


@dataclass
class PipelineResult:
    """Complete auditable output of Patram-Veritas or Naive Baseline on a document."""

    case_id: str
    pipeline_mode: str  # "patram_veritas" | "naive_baseline"
    status: TriStateStatus
    overall_confidence: float
    fields: Dict[str, FieldVerdict]
    invariants: List[InvariantCheckResult]
    injection_report: InjectionReport
    total_pages: int
    pages_processed: List[int]
    chunk_count: int
    max_chunk_tokens: int
    context_limit_tokens: int
    decision_reasons: List[str]
    latency_ms: float
    backend_name: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "pipeline_mode": self.pipeline_mode,
            "status": self.status.value,
            "overall_confidence": round(self.overall_confidence, 4),
            "fields": {
                k: {
                    **asdict(v),
                    "status": v.status.value,
                    "calibrated_confidence": round(v.calibrated_confidence, 4),
                }
                for k, v in self.fields.items()
            },
            "invariants": [asdict(inv) for inv in self.invariants],
            "injection_report": asdict(self.injection_report),
            "total_pages": self.total_pages,
            "pages_processed": self.pages_processed,
            "chunk_count": self.chunk_count,
            "max_chunk_tokens": self.max_chunk_tokens,
            "context_limit_tokens": self.context_limit_tokens,
            "decision_reasons": self.decision_reasons,
            "latency_ms": round(self.latency_ms, 2),
            "backend_name": self.backend_name,
        }
