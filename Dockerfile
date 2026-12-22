# Patram-Veritas — BharatGen Hackathon 2026 Track 3 Container
# Supports both GPU local Transformers inference (20GB+ VRAM) and vLLM client / reproducible evaluation.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src:/app \
    PATRAM_CONFIG=/app/configs/patram_veritas.yaml \
    PATRAM_BACKEND=replay

WORKDIR /app

# Install lightweight system dependencies for PDF rendering & image processing
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Install CPU / vLLM client dependencies first for fast layer caching
COPY pyproject.toml requirements.txt ./
RUN pip install --no-cache-dir pyyaml pillow requests pymupdf pytest

# Copy repository source, configs, pre-registered test suite, evaluation & tests
COPY configs/ ./configs/
COPY src/patram_veritas/ ./src/patram_veritas/
COPY data/ ./data/
COPY evaluation/ ./evaluation/
COPY tests/ ./tests/
COPY docs/ ./docs/
COPY README.md LICENSE Makefile ./

# Default command reproduces the full Track 3 evaluation harness and prints the results table
CMD ["python3", "-m", "evaluation.run_eval", "--config", "configs/patram_veritas.yaml"]
