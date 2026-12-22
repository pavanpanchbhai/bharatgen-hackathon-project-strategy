"""32,768-Token Context Budget Planner, Page Retriever & Sliding-Window Chunker.

Patram 1.5 (bharatgenai/Patram1.5-7B) has a hard 32,768-token context window.
Each high-resolution page image processed by SigLIP2-SO400M + text layout tokens
consumes ~1,280–1,800 tokens. Long Indian compliance packs, GST invoice bundles,
and government tender PDFs (30–80+ pages) overflow 32,768 tokens if passed naively.

This module implements:
1. Per-page visual + text token estimation.
2. Salience-scored selective page retrieval for multi-page documents exceeding budget.
3. Overlapping sliding-window page chunking that guarantees every model call stays
   strictly within `context_budget.usable_input_tokens <= 32,768`.
"""

from __future__ import annotations

import logging
import re
from typing import Dict, List, Tuple

from patram_veritas.config import ContextBudgetConfig
from patram_veritas.schemas import PageChunk, PageInput

logger = logging.getLogger(__name__)

# High-value Indian billing, tax, and compliance anchors for selective page retrieval
SALIENT_KEYWORDS: Dict[str, float] = {
    "tax invoice": 4.0,
    "gstin": 4.0,
    "grand total": 3.5,
    "total payable": 3.5,
    "total amount": 3.0,
    "cgst": 3.0,
    "sgst": 3.0,
    "igst": 3.0,
    "taxable value": 3.0,
    "invoice no": 3.0,
    "invoice number": 3.0,
    "invoice date": 2.5,
    "account no": 2.5,
    "ifsc": 2.5,
    "bank details": 2.5,
    "hsn": 2.0,
    "sac": 2.0,
    "udyam": 2.0,
    "चालान": 3.0,
    "कुल राशि": 3.5,
    "कर योग्य": 3.0,
    "खाता": 2.5,
}

GSTIN_HINT_RE = re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b")
AMOUNT_HINT_RE = re.compile(r"(?:₹|INR|Rs\.?)\s*[\d,]+(?:\.\d{1,2})?", re.IGNORECASE)


class TokenBudgetChunker:
    """Enforces Patram 1.5's 32,768-token context ceiling via retrieval + chunking."""

    def __init__(self, config: ContextBudgetConfig) -> None:
        self.config = config

    def estimate_page_tokens(self, page: PageInput) -> int:
        """Estimate visual patch tokens + text layout tokens for one page."""
        image_tokens = self.config.tokens_per_page_image
        text_tokens = page.estimated_text_tokens
        if text_tokens <= 0 and page.ocr_text:
            text_tokens = int(len(page.ocr_text.split()) * 1.35)
        return image_tokens + text_tokens

    def score_page_salience(self, page: PageInput, total_pages: int) -> float:
        """Rank pages likely to hold invoice header, tax table, totals, or bank details."""
        lower = page.ocr_text.lower()
        score = 0.0
        for keyword, weight in SALIENT_KEYWORDS.items():
            if keyword in lower:
                score += weight
        if GSTIN_HINT_RE.search(page.ocr_text):
            score += 4.5
        if AMOUNT_HINT_RE.search(page.ocr_text):
            score += 2.0
        # First and last pages of Indian invoice packs frequently contain headers & summaries
        if page.page_number == 1:
            score += 2.5
        elif page.page_number == total_pages:
            score += 1.5
        return round(score, 3)

    def retrieve_and_chunk(
        self, pages: List[PageInput]
    ) -> Tuple[List[PageChunk], Dict[int, float]]:
        """Select salient pages when long PDFs exceed single-window budget, then chunk safely."""
        if not pages:
            return [], {}

        usable_budget = self.config.usable_input_tokens
        total_pages = len(pages)
        total_estimated = sum(self.estimate_page_tokens(p) for p in pages)
        scores = {
            p.page_number: self.score_page_salience(p, total_pages) for p in pages
        }

        # Step 1: If total pages exceed single window, retrieve top-K salient pages
        if total_estimated > usable_budget or total_pages > self.config.max_pages_per_window:
            ranked = sorted(
                pages,
                key=lambda p: (scores[p.page_number], -p.page_number),
                reverse=True,
            )
            k = max(2, min(self.config.top_k_retrieved_pages, total_pages))
            selected = sorted(ranked[:k], key=lambda p: p.page_number)
            logger.info(
                "Long document (%d pages, ~%d tokens > %d budget): retrieved top-%d salient pages %s.",
                total_pages,
                total_estimated,
                usable_budget,
                len(selected),
                [p.page_number for p in selected],
            )
        else:
            selected = list(pages)

        # Step 2: Pack selected pages into strictly budget-bounded overlapping chunks
        chunks: List[PageChunk] = []
        idx = 0
        chunk_idx = 0
        overlap = max(0, min(self.config.page_overlap, self.config.max_pages_per_window - 1))

        while idx < len(selected):
            window: List[PageInput] = []
            window_tokens = 0
            cursor = idx

            while cursor < len(selected) and len(window) < self.config.max_pages_per_window:
                page = selected[cursor]
                p_tokens = self.estimate_page_tokens(page)
                if window and (window_tokens + p_tokens) > usable_budget:
                    break
                if not window and p_tokens > usable_budget:
                    # Single ultra-dense page: truncate text payload safely within budget
                    max_words = max(120, int((usable_budget - self.config.tokens_per_page_image) / 1.4))
                    truncated_text = " ".join(page.ocr_text.split()[:max_words])
                    page = PageInput(
                        page_number=page.page_number,
                        image_path=page.image_path,
                        ocr_text=truncated_text,
                        language_mix=page.language_mix,
                        ocr_quality_score=page.ocr_quality_score,
                        layout_notes=f"{page.layout_notes} [truncated_to_32k_budget]".strip(),
                    )
                    p_tokens = self.estimate_page_tokens(page)
                window.append(page)
                window_tokens += p_tokens
                cursor += 1

            assert window_tokens <= usable_budget, (
                f"Chunk token budget violation: {window_tokens} > {usable_budget}"
            )
            chunks.append(
                PageChunk(
                    chunk_index=chunk_idx,
                    page_numbers=[p.page_number for p in window],
                    pages=window,
                    estimated_tokens=window_tokens,
                    max_budget_tokens=usable_budget,
                    retrieval_scores={p.page_number: scores[p.page_number] for p in window},
                )
            )
            chunk_idx += 1
            if cursor >= len(selected):
                break
            step = max(1, len(window) - overlap)
            idx += step

        return chunks, scores
