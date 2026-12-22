PYTHON ?= python3
PYTHONPATH_ENV = PYTHONPATH=src:.
CONFIG ?= configs/patram_veritas.yaml
BACKEND ?= replay

.PHONY: help install install-gpu generate-data eval test run-sample docker-build docker-run clean

help:
	@echo "Patram-Veritas (BharatGen Hackathon 2026 — Track 3: Zero Silent Errors)"
	@echo "  make install        Install lightweight Python dependencies (CPU / vLLM client)"
	@echo "  make install-gpu    Install full Patram 1.5 BF16 GPU dependencies (torch==2.10.0, transformers==4.57.6)"
	@echo "  make generate-data  Regenerate the 42-case pre-registered synthetic benchmark in data/test_suite.json"
	@echo "  make eval           Run reproducible evaluation harness (Patram-Veritas vs Naive Baseline)"
	@echo "  make test           Run unit & integration test suite"
	@echo "  make run-sample     Run single-document extraction pipeline on an adversarial invoice case"
	@echo "  make docker-build   Build Patram-Veritas Docker image"
	@echo "  make docker-run     Run full Track 3 evaluation inside Docker container"

install:
	pip install -e .

install-gpu:
	pip install torch==2.10.0 torchvision transformers==4.57.6 accelerate einops pillow huggingface_hub
	pip install -e ".[dev]"

generate-data:
	$(PYTHONPATH_ENV) $(PYTHON) data/generate_dataset.py --out data/test_suite.json

eval:
	$(PYTHONPATH_ENV) $(PYTHON) -m evaluation.run_eval --config $(CONFIG) --backend $(BACKEND)

test:
	$(PYTHONPATH_ENV) $(PYTHON) -m unittest discover -s tests -v

run-sample:
	$(PYTHONPATH_ENV) $(PYTHON) -m patram_veritas.pipeline --config $(CONFIG) --backend $(BACKEND) --dataset data/test_suite.json --case-id INV-INJ-001

docker-build:
	docker build -t patram-veritas:track3 .

docker-run:
	docker run --rm patram-veritas:track3

clean:
	rm -rf evaluation/results/*.json evaluation/results/*.md __pycache__ .pytest_cache
