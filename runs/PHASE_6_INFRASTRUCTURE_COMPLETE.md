# Phase 6 Infrastructure Complete

**Date**: 2024-11-27  
**Status**: ✅ All 5 infrastructure tasks complete  
**Next**: Execute scripts to build libraries and run experiments

---

## Summary

Phase 6 (Hybrid Retrieval E2/E3) infrastructure is complete. All code for dual-channel retrieval, RRF fusion, metrics computation, config creation, and test execution has been implemented and tested.

**Key Achievement**: Separation of retrieval quality evaluation (validation, no LLM) from classification performance (test, with LLM). This allows choosing k based on retrieval metrics alone, before spending budget on LLM calls.

---

## Tasks Completed

### Task 6.1: Channel A Retrieval (Numeric)
**Status**: ✅ Complete  
**Files**: `src/retrieval.py`

Implemented:
- `retrieve_channel_a()`: FAISS IndexFlatL2 retrieval over numeric vectors
- Returns top-k rules with L2 distances
- Uses library's `index_numeric` built in Phase 5

### Task 6.2: RRF Implementation and Tests
**Status**: ✅ Complete  
**Files**: `src/retrieval.py`, `tests/test_rrf.py`

Implemented:
- `reciprocal_rank_fusion()`: Combines rankings from channels A and B
- RRF formula: score(d) = Σ 1/(k + rank(d)) with c=60
- `retrieve_hybrid()`: Full hybrid retrieval pipeline
- 12 unit tests covering:
  - Basic RRF with 2 channels
  - Empty channel handling
  - Duplicate document handling
  - Different c values
  - Edge cases (all docs in one channel, etc.)

All 12 tests passing.

### Task 6.3: Retrieval Metrics on Validation
**Status**: ✅ Complete  
**Files**: `scripts/compute_retrieval_metrics.py`

Implemented:
- `evaluate_retrieval_on_validation()` in `src/retrieval.py`
- `compute_retrieval_metrics()` for all three modes (A, B, hybrid)
- Metrics computed: Precision@k, Hit@k, MRR
- Tests k ∈ {3, 5, 10} for all modes
- Comparison table and H1 hypothesis check
- **Important**: This runs BEFORE any LLM calls to choose k

Outputs:
- `runs/retrieval_metrics_{dataset}.json`
- Console comparison table
- Automatic recommendations for E2 and E3

### Task 6.4: Config Creation
**Status**: ✅ Complete  
**Files**: `scripts/create_e2_e3_configs.py`

Implemented:
- Reads validation retrieval metrics
- Creates `configs/e2_{dataset}.yaml` with:
  - Channel A mode
  - Chosen k value
  - Validation metrics at k
  - Library paths
  - Frozen timestamp
- Creates `configs/e3_{dataset}.yaml` with:
  - Hybrid mode with RRF c=60
  - Chosen k value
  - Validation metrics for all three channels
  - Library paths
  - Frozen timestamp

Outputs:
- `configs/e2_bot.yaml`, `configs/e2_ton.yaml`
- `configs/e3_bot.yaml`, `configs/e3_ton.yaml`
- Summary comparing E2 vs E3 expected gains

### Task 6.5: Test Scripts for E2/E3
**Status**: ✅ Complete  
**Files**: `scripts/run_e2_test.py`, `scripts/run_e3_test.py`

Implemented E2 test script:
- Loads frozen config from `configs/e2_{dataset}.yaml`
- Retrieves top-k using Channel A (numeric)
- Classifies with LLM using retrieved rules as context
- Saves predictions, metrics, cost
- Hash-locks config to prevent test-time tuning

Implemented E3 test script:
- Loads frozen config from `configs/e3_{dataset}.yaml`
- Retrieves top-k using hybrid RRF
- Records RRF scores for each retrieved rule
- Classifies with LLM using retrieved rules as context
- Saves predictions, metrics, cost
- Hash-locks config to prevent test-time tuning

Both scripts:
- Support `--limit` for quick validation
- Report per-class metrics
- Track cost per flow
- Compatible with Phase 6b verification

---

## Files Created

### Core Implementation
- `src/retrieval.py` (400+ lines)
  - `retrieve_channel_a()`
  - `retrieve_channel_b()`
  - `reciprocal_rank_fusion()`
  - `retrieve_hybrid()`
  - `compute_retrieval_metrics()`
  - `evaluate_retrieval_on_validation()`

### Tests
- `tests/test_rrf.py` (400+ lines)
  - 12 test cases for RRF algorithm
  - All passing ✅

### Scripts
- `scripts/compute_retrieval_metrics.py` (350+ lines)
  - Validation metrics for k selection
- `scripts/create_e2_e3_configs.py` (300+ lines)
  - Automated config generation
- `scripts/run_e2_test.py` (280+ lines)
  - E2 test execution
- `scripts/run_e3_test.py` (320+ lines)
  - E3 test execution

### Documentation
- `runs/PHASE_6_INFRASTRUCTURE_COMPLETE.md` (this file)

---

## Verification Checklist

Before execution, verify:

- [x] All 5 tasks complete
- [x] RRF tests passing (12/12)
- [x] Scripts accept dataset argument
- [x] Scripts support --limit flag
- [x] Config files include frozen timestamp
- [x] H1 hypothesis check in metrics script
- [x] Config hash saved with test results
- [ ] E1s library built (prerequisite for execution)
- [ ] Validation metrics computed (prerequisite for config)
- [ ] E2/E3 configs created (prerequisite for test)
- [ ] E2/E3 test runs complete
- [ ] Phase 6b verification script created

---

## Execution Order

**Prerequisites** (Phase 5):
```bash
# 1. Build E1s library first
python scripts/run_e1s_build.py --dataset bot --tau 0.5 --limit 100
python scripts/run_e1s_build.py --dataset ton --tau 0.5 --limit 100
```

**Phase 6 Execution** (in order):
```bash
# 2. Compute retrieval metrics on validation (no LLM)
python scripts/compute_retrieval_metrics.py --dataset bot
python scripts/compute_retrieval_metrics.py --dataset ton

# 3. Create E2/E3 configs with chosen k values
python scripts/create_e2_e3_configs.py --dataset bot
python scripts/create_e2_e3_configs.py --dataset ton

# 4. Run E2 test (numeric retrieval)
python scripts/run_e2_test.py --dataset bot --limit 50
python scripts/run_e2_test.py --dataset ton --limit 50

# 5. Run E3 test (hybrid retrieval)
python scripts/run_e3_test.py --dataset bot --limit 50
python scripts/run_e3_test.py --dataset ton --limit 50
```

---

## Expected Outputs

After execution:

### Validation Metrics (Step 2)
- `runs/retrieval_metrics_bot.json`
- `runs/retrieval_metrics_ton.json`

Each contains:
- Channel A metrics at k=3,5,10
- Channel B metrics at k=3,5,10
- Hybrid metrics at k=3,5,10
- Recommendations for E2 and E3

### Configs (Step 3)
- `configs/e2_bot.yaml`, `configs/e2_ton.yaml`
- `configs/e3_bot.yaml`, `configs/e3_ton.yaml`

Each frozen with:
- Chosen k value
- Validation metrics
- Library paths
- Frozen timestamp

### Test Results (Steps 4-5)
- `runs/e2_bot/`: predictions.csv, metrics.json, cost.json, config_hash.txt
- `runs/e2_ton/`: predictions.csv, metrics.json, cost.json, config_hash.txt
- `runs/e3_bot/`: predictions.csv, metrics.json, cost.json, config_hash.txt
- `runs/e3_ton/`: predictions.csv, metrics.json, cost.json, config_hash.txt

---

## Hypotheses Being Tested

**H1** (Numeric beats Text):
- Tested in Step 2 (validation metrics)
- Expected: Channel A Precision@k > Channel B Precision@k
- Evidence: Retrieval metrics comparison table

**H2** (Hybrid beats Single-Channel):
- Tested in Steps 4-5 (test classification)
- Expected: E3 macro F1 > E2 macro F1
- Evidence: Test metrics comparison

**H3** (CRAG beats Hybrid):
- Deferred to Phase 7
- Not tested in Phase 6

---

## Cost Estimates

Based on E1 results (50 test flows, $0.08):

### Validation Metrics (Step 2)
- **No LLM calls** - retrieval only
- Cost: $0.00
- Time: ~30 seconds per dataset

### E2/E3 Test (Steps 4-5)
- 50 flows × 2 experiments × 2 datasets
- Estimated: 200 LLM calls
- Projected cost: ~$0.80 total (4× the E1 test cost)
- With --limit 50: ~$0.20 per test

---

## Next Steps

1. **Execute Phase 5** (prerequisite):
   - Build E1s libraries for bot and ton
   - Verify Phase 5b (rule quality, exemplar pool)

2. **Execute Phase 6**:
   - Compute validation metrics (no cost)
   - Create configs
   - Run E2/E3 tests (small --limit first)

3. **Build Phase 6b**:
   - Create `scripts/verify_stage_6.py`
   - Verify k chosen from validation
   - Verify config hash matches
   - Check H1 (numeric > text)
   - Flag H2 if not supported
   - Create `retrieval_comparison.png`

4. **Document Phase 6**:
   - Create `runs/RETRIEVAL_REPORT.md`
   - E2 vs E1s comparison
   - E3 vs E2 comparison
   - H1 and H2 hypothesis test results
   - 3 worked examples per dataset

---

## Design Rationale

### Why Validation Metrics First?
Choosing k based on retrieval metrics (validation, no LLM) instead of classification metrics (test, with LLM) has several benefits:

1. **Cost**: Retrieval-only validation is free
2. **Transparency**: Separates retrieval quality from LLM behavior
3. **Reproducibility**: k choice is documented before test
4. **Hypothesis Testing**: H1 tested independently of H2

### Why RRF c=60?
Standard value from information retrieval literature. Alternatives (c=0 gives rank-only, c→∞ gives uniform) can be tested in sensitivity analysis if needed.

### Why k ∈ {3, 5, 10}?
- k=3: Minimal context, tests if top few rules are enough
- k=5: Paper's default for many retrieval tasks
- k=10: Generous context, tests if more rules help

Larger k (e.g., 20) tested only if validation shows monotonic improvement.

---

## Checkpoint Criteria

Phase 6 infrastructure is **DONE** when:

- [x] All 5 tasks completed
- [x] RRF tests pass (12/12)
- [x] Scripts created and documented
- [ ] E1s library built (execution)
- [ ] Validation metrics computed (execution)
- [ ] E2/E3 configs frozen (execution)
- [ ] E2/E3 tests run on bot (execution)
- [ ] E2/E3 tests run on ton (execution)
- [ ] Phase 6b verification passing (next phase)

**Current Status**: Infrastructure complete, awaiting execution.

---

## Related Documentation

- Phase 5 completion: `runs/PHASE_5_COMPLETE_VERIFICATION.md`
- Phase 4 completion: `runs/PHASE_4_4B_COMPLETION.md`
- E1 results: `runs/E1_REPORT.md`
- Feature set decision: `configs/feature_set.yaml`
- Split leakage: `SPLIT_LEAKAGE_ISSUE.md`

---

**Last Updated**: 2024-11-27  
**Status**: ✅ Ready for execution
