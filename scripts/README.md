# Scripts Directory

Thin entry points that orchestrate CRAG-MAIDS experiments. Each script imports from `src/` and focuses on command-line interface and workflow coordination.

## Phase 0: Setup & Verification

- **`verify_phase_0.py`** - Checkpoint verification for Phase 0 completion

## Phase 1: Data Preparation (Coming Soon)

- **`download_data.py`** - Download NF-BoT-IoT-v3 and NF-ToN-IoT-v3 from Hugging Face or UQ RDM
- **`make_splits.py`** - Create class-balanced, disjoint build/val/test splits
- **`verify_stage_1.py`** - Verify data integrity, split disjointness, and feature extraction

## Phase 2-4: Baselines (Coming Soon)

- **`run_baselines.py`** - Train and evaluate classical ML baselines (SVM, RF, NB, AdaBoost)
- **`verify_stage_2.py`** - Verify baseline reproducibility
- **`run_zeroshot.py`** - Zero-shot LLM baseline via Batch API
- **`verify_stage_3.py`** - Verify zero-shot results
- **`build_library.py`** - Build Experience Library (Phase 1 loop)
- **`verify_stage_4.py`** - Verify MA-IDS reimplementation

## Phase 5-8: CRAG Pipeline (Coming Soon)

- **`verify_stage_5.py`** - Verify structured library
- **`run_experiment.py`** - Run any configuration (E2-E7) on test split
- **`verify_stage_6.py`** - Verify retrieval metrics
- **`verify_stage_7.py`** - Verify CRAG grader
- **`verify_stage_8.py`** - Verify compaction and robustness

## Phase 9: Evaluation (Coming Soon)

- **`evaluate.py`** - Aggregate results, compute CIs, McNemar tests
- **`verify_stage_9.py`** - Verify evaluation completeness
- **`analyze_costs.py`** - Cost analysis and projection

## Usage Pattern

All scripts follow this pattern:

```bash
# Verification scripts (no arguments)
python scripts/verify_phase_0.py

# Data processing scripts
python scripts/download_data.py --dataset bot
python scripts/make_splits.py --dataset ton --seed 42

# Experiment scripts
python scripts/build_library.py --config configs/e1.yaml
python scripts/run_experiment.py --config configs/e5.yaml --dataset bot

# Evaluation scripts
python scripts/evaluate.py --runs runs/
```

## Design Principles

1. **Thin wrappers**: Scripts orchestrate, `src/` implements
2. **Config-driven**: Experiments read from `configs/*.yaml`
3. **Idempotent**: Re-running a script with same inputs produces same outputs
4. **Fail-fast**: Input validation before expensive operations
5. **Logged**: Every run writes to `runs/<run_id>/`
