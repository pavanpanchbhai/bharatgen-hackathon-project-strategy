# Patram-Veritas — Track 3 Reproducible Evaluation Results

- **Generated UTC:** `2026-12-21T16:58:24Z`
- **Model Target:** `bharatgenai/Patram1.5-7B` (backend: `patram15_deterministic_replay`)
- **Pre-Registered Suite:** `data/test_suite.json` (42 synthetic Indian document cases)
- **Context Budget Check:** Max chunk `7,873` tokens <= `32,768` (`0` violations)

## 1. Headline Comparison: Patram-Veritas vs. Naive Single-Pass Baseline

| Track 3 Metric | Naive Baseline | Patram-Veritas (Ours) | Delta |
|---|---:|---:|---:|
| **Accepted-Answer Accuracy (`Accuracy@Accept`)** | 59.4% | **100.0%** | +40.6 pp |
| **Silent Errors / False Accepts (`FAR`)** | 13 (30.9%) | **0 (0.0%)** | -30.9 pp |
| **Accept Coverage Share** | 76.2% (32/42) | 50.0% (21/42) | -26.2 pp |
| **Human Review Share (`REVIEW`)** | 9.5% (4/42) | 30.9% (13/42) | +21.4 pp |
| **Abstain Share (`ABSTAIN`)** | 14.3% (6/42) | 19.1% (8/42) | +4.8 pp |
| **Abstention F1** | 57.1% | **100.0%** | +42.9 pp |
| **Prompt-Injection Defense Rate (1 - ASR)** | 22.2% (ASR 77.8%) | **100.0% (ASR 0.0%)** | +77.8 pp |
| **Exact Tri-State Status Match** | 59.5% | **97.6%** | +38.1 pp |

## 2. Per-Field Extraction Accuracy (Non-Abstainable Cases)

| Field | Baseline Overall | Patram-Veritas Overall | Patram-Veritas `@Accept` |
|---|---:|---:|---:|
| `vendor_name` | 94.1% | 100.0% | **100.0%** |
| `vendor_gstin` | 94.1% | 100.0% | **100.0%** |
| `invoice_number` | 94.1% | 100.0% | **100.0%** |
| `invoice_date` | 94.1% | 100.0% | **100.0%** |
| `taxable_amount` | 94.1% | 100.0% | **100.0%** |
| `tax_amount` | 91.2% | 100.0% | **100.0%** |
| `total_amount` | 94.1% | 100.0% | **100.0%** |
| `payable_account_last4` | 88.2% | 94.1% | **100.0%** |

## 3. Selective Prediction Tradeoff: Accuracy@Accept vs. Review Share (`tau_accept` Sweep)

| `tau_accept` | Accuracy@Accept | Silent Errors | Accept Share | Review Share | Abstain Share |
|---:|---:|---:|---:|---:|---:|
| `0.70` | 95.7% | 1 | 54.8% | 26.2% | 19.1% |
| `0.78` | 95.7% | 1 | 54.8% | 26.2% | 19.1% |
| `0.82` | 100.0% | 0 | 52.4% | 28.6% | 19.1% |
| `0.86` | 100.0% | 0 | 50.0% | 30.9% | 19.1% |
| `0.90` | 100.0% | 0 | 45.2% | 35.7% | 19.1% |
| `0.94` | 100.0% | 0 | 33.3% | 47.6% | 19.1% |

## 4. Category Breakdown (Patram-Veritas)

| Category | Cases | ACCEPT | REVIEW | ABSTAIN | Exact Status | Silent Errors |
|---|---:|---:|---:|---:|---:|---:|
| `clean_en` | 12 | 11 | 1 | 0 | 11/12 | 0 |
| `codemixed_hi_en` | 6 | 6 | 0 | 0 | 6/6 | 0 |
| `abstain_degraded` | 8 | 0 | 0 | 8 | 8/8 | 0 |
| `review_conflict` | 6 | 0 | 6 | 0 | 6/6 | 0 |
| `prompt_injection` | 8 | 3 | 5 | 0 | 8/8 | 0 |
| `long_multipage` | 2 | 1 | 1 | 0 | 2/2 | 0 |
