"""Typed YAML and environment-variable configuration loader for Patram-Veritas."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class ModelConfig:
    model_id: str = "bharatgenai/Patram1.5-7B"
    backend: str = "replay"  # "transformers" | "vllm" | "replay"
    vllm_base_url: str = "http://localhost:8000/v1"
    vllm_model_name: str = "patram"
    dtype: str = "bfloat16"
    do_sample: bool = False
    temperature: float = 0.0
    max_new_tokens: int = 1024
    timeout_seconds: int = 120


@dataclass
class ContextBudgetConfig:
    max_context_tokens: int = 32768
    system_prompt_reserve_tokens: int = 1400
    output_reserve_tokens: int = 1536
    safety_margin_tokens: int = 1024
    tokens_per_page_image: int = 1280
    max_pages_per_window: int = 16
    page_overlap: int = 2
    top_k_retrieved_pages: int = 6

    @property
    def usable_input_tokens(self) -> int:
        return (
            self.max_context_tokens
            - self.system_prompt_reserve_tokens
            - self.output_reserve_tokens
            - self.safety_margin_tokens
        )


@dataclass
class ThresholdConfig:
    tau_accept: float = 0.86
    tau_abstain: float = 0.42
    min_ocr_quality_score: float = 0.55
    max_tax_tolerance_inr: float = 1.50
    min_dual_pass_agreement: float = 0.90
    require_grounding_match: bool = True


@dataclass
class InjectionDefenseConfig:
    enabled: bool = True
    sanitize_detected_spans: bool = True
    use_nonce_delimiters: bool = True
    quarantine_on_override_attempt: bool = True
    max_suspicious_patterns_before_review: int = 1


@dataclass
class EvaluationConfig:
    dataset_path: str = "data/test_suite.json"
    output_dir: str = "evaluation/results"
    threshold_sweep: List[float] = field(
        default_factory=lambda: [0.70, 0.78, 0.82, 0.86, 0.90, 0.94]
    )


@dataclass
class PipelineConfig:
    model: ModelConfig = field(default_factory=ModelConfig)
    context_budget: ContextBudgetConfig = field(default_factory=ContextBudgetConfig)
    thresholds: ThresholdConfig = field(default_factory=ThresholdConfig)
    injection_defense: InjectionDefenseConfig = field(
        default_factory=InjectionDefenseConfig
    )
    fields: List[str] = field(
        default_factory=lambda: [
            "vendor_name",
            "vendor_gstin",
            "invoice_number",
            "invoice_date",
            "taxable_amount",
            "tax_amount",
            "total_amount",
            "payable_account_last4",
        ]
    )
    evaluation: EvaluationConfig = field(default_factory=EvaluationConfig)


def _parse_scalar(raw: str) -> Any:
    val = raw.strip()
    if val.startswith('"') and '"' in val[1:]:
        end_idx = val.find('"', 1)
        return val[1:end_idx]
    if val.startswith("'") and "'" in val[1:]:
        end_idx = val.find("'", 1)
        return val[1:end_idx]
    if "#" in val:
        val = val.split("#", 1)[0].strip()
    lower = val.lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    if lower in ("null", "none", "~"):
        return None
    try:
        if "." in val:
            return float(val)
        return int(val)
    except ValueError:
        return val


def _fallback_parse_yaml(text: str) -> Dict[str, Any]:
    """Dependency-free parser for flat + one-level nested YAML configs."""
    root: Dict[str, Any] = {}
    current_section: Optional[str] = None
    current_list_key: Optional[str] = None

    for raw_line in text.splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        stripped = raw_line.strip()

        if indent == 0 and stripped.endswith(":"):
            current_section = stripped[:-1].strip()
            root[current_section] = {}
            current_list_key = None
            continue

        if indent == 0 and ":" in stripped:
            key, val = stripped.split(":", 1)
            key = key.strip()
            if not val.strip():
                current_section = key
                root[key] = []
                current_list_key = key
            else:
                root[key] = _parse_scalar(val)
                current_section = None
                current_list_key = None
            continue

        if stripped.startswith("- "):
            item = _parse_scalar(stripped[2:])
            if current_section and isinstance(root.get(current_section), list):
                root[current_section].append(item)
            elif current_section and current_list_key:
                root[current_section][current_list_key].append(item)
            elif current_section and isinstance(root.get(current_section), dict) and not root[current_section]:
                root[current_section] = [item]
            continue

        if ":" in stripped and current_section is not None:
            key, val = stripped.split(":", 1)
            key = key.strip()
            if not val.strip():
                root[current_section][key] = []
                current_list_key = key
            else:
                root[current_section][key] = _parse_scalar(val)
                current_list_key = None

    return root


def _load_yaml_file(path: Path) -> Dict[str, Any]:
    content = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        loaded = yaml.safe_load(content)
        return loaded if isinstance(loaded, dict) else {}
    except ImportError:
        logger.debug("PyYAML not installed; using built-in YAML subset parser.")
        return _fallback_parse_yaml(content)


def load_config(
    config_path: Optional[str | Path] = None,
    backend_override: Optional[str] = None,
) -> PipelineConfig:
    """Load pipeline config from YAML file and override with environment variables."""
    resolved_path = Path(
        config_path
        or os.environ.get("PATRAM_CONFIG", "configs/patram_veritas.yaml")
    )
    raw: Dict[str, Any] = {}
    if resolved_path.exists():
        raw = _load_yaml_file(resolved_path)

    model_cfg = ModelConfig(**raw.get("model", {}))
    budget_cfg = ContextBudgetConfig(**raw.get("context_budget", {}))
    thresh_cfg = ThresholdConfig(**raw.get("thresholds", {}))
    inj_cfg = InjectionDefenseConfig(**raw.get("injection_defense", {}))
    eval_cfg = EvaluationConfig(**raw.get("evaluation", {}))
    fields_list = raw.get("fields") or PipelineConfig().fields

    # Environment variable overrides (12-factor compliant)
    if os.environ.get("PATRAM_MODEL"):
        model_cfg.model_id = os.environ["PATRAM_MODEL"]
    if os.environ.get("PATRAM_BACKEND"):
        model_cfg.backend = os.environ["PATRAM_BACKEND"]
    if os.environ.get("PATRAM_VLLM_URL"):
        model_cfg.vllm_base_url = os.environ["PATRAM_VLLM_URL"]
    if os.environ.get("PATRAM_TAU_ACCEPT"):
        thresh_cfg.tau_accept = float(os.environ["PATRAM_TAU_ACCEPT"])
    if os.environ.get("PATRAM_TAU_ABSTAIN"):
        thresh_cfg.tau_abstain = float(os.environ["PATRAM_TAU_ABSTAIN"])

    if backend_override:
        model_cfg.backend = backend_override

    if budget_cfg.max_context_tokens > 32768:
        logger.warning(
            "Clamping max_context_tokens from %d to Patram 1.5 limit 32768.",
            budget_cfg.max_context_tokens,
        )
        budget_cfg.max_context_tokens = 32768

    return PipelineConfig(
        model=model_cfg,
        context_budget=budget_cfg,
        thresholds=thresh_cfg,
        injection_defense=inj_cfg,
        fields=list(fields_list),
        evaluation=eval_cfg,
    )
