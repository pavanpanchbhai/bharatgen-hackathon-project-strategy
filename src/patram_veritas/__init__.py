"""Patram-Veritas: Trustworthy Document Extraction, Tri-State Selective Verification,
and Indirect Prompt-Injection Defense for BharatGen Patram 1.5 (Track 3).
"""

__version__ = "1.0.0"

from patram_veritas.config import PipelineConfig, load_config
from patram_veritas.schemas import (
    DocumentCase,
    FieldVerdict,
    InjectionFinding,
    InjectionReport,
    PageInput,
    PipelineResult,
    TriStateStatus,
)

__all__ = [
    "__version__",
    "PipelineConfig",
    "load_config",
    "DocumentCase",
    "FieldVerdict",
    "InjectionFinding",
    "InjectionReport",
    "PageInput",
    "PipelineResult",
    "TriStateStatus",
]
