# /ml — Models and Scripts

Phase 2 content. Currently a placeholder.

## Planned contents

```
models/           Downloaded HuggingFace model weights (gitignored)
notebooks/        Jupyter notebooks for evaluation and calibration
evaluate.py       Matching engine eval: precision, recall, F1 vs. synthetic GT
calibrate.py      Temperature scaling for cross-encoder confidence calibration
embed_catalog.py  Generate bge-m3 embeddings for all courses_receiving rows
```

## Phase 2 setup (when ready)

```bash
# Download models (requires ~4 GB disk)
python ml/embed_catalog.py --download-only

# Generate embeddings for receiving catalog (requires DB populated by seed.py)
python ml/embed_catalog.py

# Run matching engine evaluation
python ml/evaluate.py
```

Models used:
- `BAAI/bge-m3` — bi-encoder, 1024-dim dense + sparse embeddings, CPU-OK
- `BAAI/bge-reranker-v2-m3` — cross-encoder reranker, CPU-OK
- `claude-haiku-4-5-20251001` — LLM judge via Anthropic API (set ANTHROPIC_API_KEY in .env)
