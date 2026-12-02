# Experiment Runs Directory

This directory contains all experiment outputs, logs, and artifacts.

## Structure

```
runs/
├── llm_cache.db              # SQLite cache for LLM responses
├── cost_log.csv              # Token usage and cost tracking
├── e0a_bot/                  # Classical baselines (BoT-IoT)
├── e0a_ton/                  # Classical baselines (ToN-IoT)
├── e0a_zeroshot_bot/         # Zero-shot LLM baseline
├── e0a_zeroshot_ton/
├── e1_bot/                   # MA-IDS reimplementation
├── e1_ton/
├── e1s_bot/                  # Structured library
├── e1s_ton/
├── e2_bot/                   # Numeric retrieval
├── e2_ton/
├── e3_bot/                   # Hybrid retrieval
├── e3_ton/
├── e4_bot/                   # CRAG with filter
├── e4_ton/
├── e5_bot/                   # Full CRAG
├── e5_ton/
├── e6_bot/                   # Compacted library
├── e6_ton/
├── e7_bot/                   # Time-ordered split
├── e7_ton/
├── library_e1_bot/           # Experience libraries
├── library_e1_ton/
├── library_struct_bot/
├── library_struct_ton/
├── library_struct_merged_bot/
├── library_struct_merged_ton/
├── retrieval_metrics_bot.json
├── retrieval_metrics_ton.json
└── final/                    # Aggregated results
    ├── results_table.csv
    ├── mcnemar_bot.csv
    ├── mcnemar_ton.csv
    ├── ladder_macro_f1.png
    ├── confusion_e1_vs_e5_bot.png
    ├── confusion_e1_vs_e5_ton.png
    ├── cost_table.csv
    ├── variance_check.json
    └── error_analysis_{bot,ton}.csv
```

## Per-Run Artifacts

Each experiment directory (e.g., `e5_bot/`) contains:

- `predictions.csv` - Per-flow predictions with true labels, predicted labels, and reasoning
- `metrics.json` - Accuracy, precision, recall, F1 (overall and per-class), confusion matrix
- `cost.json` - LLM calls, tokens, USD spent, latency statistics
- `config.yaml` - Frozen configuration used for this run
- `build_log.csv` - (Phase 1 only) Per-flow build process log
- `learning_curve.png` - (Phase 1 only) Rolling F1 during library construction

## Library Artifacts

Library directories contain:

- `entries.jsonl` - All library entries (one JSON object per line)
- `index_text.faiss` - FAISS index for text embeddings (channel B)
- `index_numeric.faiss` - FAISS index for numeric vectors (channel A)
- `rule_stats.parquet` - Rule support and precision statistics
- `exemplar_pool.faiss` - Labelled build-split flows for correction
- `exemplar_labels.npy` - Labels for exemplar pool entries
- `rejected_rules.jsonl` - Rules that failed validation

## Tracking Philosophy

**Source of Truth**: Individual run directories with their `predictions.csv` and `metrics.json`.

**Optional Integration**: Results can be mirrored to W&B or MLflow for visualization, but the files in `runs/` are canonical. Any conflict is resolved in favor of the filesystem.

## Cost Tracking

`cost_log.csv` logs every LLM call:

```csv
timestamp,model,cache_hit,input_tokens,output_tokens,input_cost_usd,output_cost_usd,total_cost_usd
2026-11-30 10:23:45,gpt-6-luna,False,1234,567,0.000123,0.000284,0.000407
2026-11-30 10:23:50,gpt-6-luna,True,0,0,0.000000,0.000000,0.000000
```

Cache hits have zero cost. Run `scripts/analyze_costs.py` to aggregate by experiment or date.

## Reproducibility

Every run directory includes:

1. **Config hash**: SHA256 of the configuration file used
2. **Model name**: Exact model identifier (e.g., `gpt-6-luna`)
3. **Run timestamp**: ISO 8601 format
4. **Random seed**: For any stochastic components
5. **Data split hashes**: To verify which exact splits were used

This ensures every result can be reproduced or audited.
