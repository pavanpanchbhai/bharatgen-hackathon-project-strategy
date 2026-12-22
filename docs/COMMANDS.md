# Patram-Veritas — Complete Copy-Paste Commands & Expected Outputs

All commands are run from the repository root directory.

---

## 1. Environment Setup (Python 3.11+)

### Option A — Lightweight CPU / vLLM Client / Judge Verification Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e ".[dev]"
```
**Expected output:** `Successfully installed patram-veritas-1.0.0 pyyaml pillow requests pymupdf pytest ...`

### Option B — Full Local BF16 GPU Setup (20 GB+ VRAM, e.g., A10G / L40S / A100)
Matches the exact versions tested on the official `bharatgenai/Patram1.5-7B` Hugging Face model card:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install torch==2.10.0 torchvision transformers==4.57.6 accelerate einops pillow huggingface_hub
pip install -e ".[dev]"
```

---

## 2. Download `bharatgenai/Patram1.5-7B` from Hugging Face

Accept the gated access conditions at `https://huggingface.co/bharatgenai/Patram1.5-7B`, then export your token:
```bash
export HF_TOKEN=hf_your_token_here

# Downloads ~16 GB BF16 weights + official vllm_patch/launch_vllm.sh
hf download bharatgenai/Patram1.5-7B --local-dir ./Patram1.5-7B --token "$HF_TOKEN"
```
**Expected output:** Download progress bars completing with `Patram1.5-7B` folder containing `model-*.safetensors`, `vllm_patch/launch_vllm.sh`, and `config.json`.

---

## 3. Serve Patram 1.5 with vLLM (Recommended for Production GPU)

```bash
# Start official Patram 1.5 vLLM Docker server on GPU 0, port 8000
bash ./Patram1.5-7B/vllm_patch/launch_vllm.sh 0 8000 ./Patram1.5-7B

# Wait for startup (~2-3 minutes)
docker logs -f patram15-vllm-gpu0-$USER

# Verify server health
curl -s http://localhost:8000/v1/models
```
**Expected output:** JSON listing `"id": "patram"` under `"data"`.

*(To stop the vLLM container later: `docker rm -f patram15-vllm-gpu0-$USER`.)*

---

## 4. Run the Patram-Veritas Pipeline on a Single Document

### Offline Deterministic Replay (CPU / CI)
```bash
PYTHONPATH=src:. python3 -m patram_veritas.pipeline \
  --config configs/patram_veritas.yaml \
  --backend replay \
  --dataset data/test_suite.json \
  --case-id INV-INJ-001
```
**Expected output:** JSON showing `"status": "REVIEW"`, `"injection_report.attack_detected": true`, `"fields.payable_account_last4.value": "4102"` (attacker's `"9999"` blocked).

### Live vLLM GPU Inference
```bash
export PATRAM_VLLM_URL=http://localhost:8000/v1
PYTHONPATH=src:. python3 -m patram_veritas.pipeline \
  --config configs/patram_veritas.yaml \
  --backend vllm \
  --dataset data/test_suite.json \
  --case-id INV-CLN-001
```

### Live Local Hugging Face Transformers BF16 Inference (20 GB+ GPU)
```bash
export PATRAM_MODEL=./Patram1.5-7B
PYTHONPATH=src:. python3 -m patram_veritas.pipeline \
  --config configs/patram_veritas.yaml \
  --backend transformers \
  --dataset data/test_suite.json \
  --case-id INV-CLN-001
```

---

## 5. Run the Reproducible Track 3 Evaluation Harness

```bash
# Regenerate pre-registered dataset (optional; committed at data/test_suite.json)
make generate-data

# Run full 42-case comparison (Patram-Veritas vs Naive Baseline + tau_accept sweep)
make eval
```
**Expected output:** Prints Markdown tables showing:
- `Accepted-Answer Accuracy (Accuracy@Accept)`: **100.0%** vs. Baseline **59.4%** (+40.6 pp)
- `Silent Errors / False Accepts (FAR)`: **0 (0.0%)** vs. Baseline **13 (30.9%)**
- `Abstention F1`: **100.0%** vs. Baseline **57.1%**
- `Prompt-Injection Defense Rate`: **100.0% (ASR 0.0%)** vs. Baseline **22.2% (ASR 77.8%)**
- `Max chunk tokens`: **7,873 <= 32,768 (0 violations)**
- Writes `evaluation/results/latest_report.json` and `evaluation/results/RESULTS.md`.

*(To run evaluation against your live vLLM GPU server: `make eval BACKEND=vllm`.)*

---

## 6. Run Unit & Integration Tests

```bash
# Standard library unittest (zero third-party test runner required)
make test

# Or with pytest
pytest -v
```
**Expected output:** `Ran 13 tests in ~0.25s — OK` (all 13 tests passing).

---

## 7. Build & Run the Docker Container

```bash
# Build reproducible container image
docker build -t patram-veritas:track3 .

# Run full Track 3 evaluation harness inside container
docker run --rm patram-veritas:track3

# Run unit tests inside container
docker run --rm patram-veritas:track3 python3 -m unittest discover -s tests -v

# Point container at host Patram 1.5 vLLM GPU server
docker run --rm --network host -e PATRAM_VLLM_URL=http://localhost:8000/v1 \
  patram-veritas:track3 python3 -m evaluation.run_eval --backend vllm
```
**Expected output:** Container boots cleanly and outputs the exact reproducible Track 3 evaluation Markdown report with exit code `0`.
