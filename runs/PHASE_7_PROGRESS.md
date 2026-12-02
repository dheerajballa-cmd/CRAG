# Phase 7: CRAG Implementation Progress

**Date**: 2024-11-27  
**Status**: 🔄 Partially Complete (3/7 tasks done)  
**Next**: Complete threshold tuning, E4/E5 scripts, and Phase 7b verification

---

## Summary

Phase 7 implements CRAG (Corrective RAG) with a retrieval evaluator that grades rules and builds adaptive context. Core grader logic is complete and tested, but execution scripts and threshold tuning remain.

---

## Tasks Completed ✅

### Task 7.1: Grader Implementation ✅
**File**: `src/grader.py` (450+ lines)

**Functions Implemented**:
1. ✅ `sat(rule, flow)` - Computes satisfaction score (share of conditions met)
2. ✅ `grade(rules, flow, rule_ids, rule_stats, hi, lo)` - Returns verdict and filtered rules
3. ✅ `compute_neighbour_agreement()` - K-NN agreement from exemplar pool
4. ✅ `build_context_for_verdict()` - Adaptive context per verdict type
5. ✅ `check_condition()` - Helper for condition evaluation

**Verdict Types**:
- **Correct**: All kept rules agree, sat ≥ lo, prec ≥ hi
- **Ambiguous**: Kept rules disagree on prediction
- **Incorrect**: No rules pass both thresholds

**Grading Logic**:
```python
if sat(rule, flow) >= lo and precision >= hi:
    keep rule
if all_kept_rules_agree:
    verdict = "Correct"
elif kept_rules_disagree:
    verdict = "Ambiguous"
else:
    verdict = "Incorrect"
```

###Task 7.2: Neighbour Agreement ✅
**Status**: Implemented in `src/grader.py`

- K-NN search in exemplar pool (default k=10)
- Returns majority label and agreement percentage
- Used for Ambiguous and Incorrect verdicts

### Task 7.3: Unit Tests ✅
**File**: `tests/test_grader.py` (500+ lines)

**Test Coverage**:
- ✅ 6 satisfaction tests (all operators, edge cases)
- ✅ 7 grading tests (all verdict types)
- ✅ 2 context builder tests
- ✅ **15/15 tests passing**

**Tests Verify**:
- Satisfaction computation for all operators (<, <=, >, >=, ==, !=)
- Verdict logic (Correct, Ambiguous, Incorrect)
- Precision and satisfaction thresholds
- Support threshold (< 5 → prec = 0.5)
- Empty rules handling

---

## Tasks Remaining 📋

### Task 7.4: Threshold Tuning (Grid Search) ⏸️
**Status**: Not Started

**What's Needed**:
- Script: `scripts/tune_grader_thresholds.py`
- Grid search hi ∈ {0.6, 0.7, 0.8, 0.9} × lo ∈ {0.3, 0.5, 0.7}
- Metric: Verdict accuracy on validation (without LLM)
- Output: `runs/grader_tuning_{dataset}.json`
- Freeze best pair in config

**Verdict Accuracy Definition**:
- Correct: Kept rules predict true label, all agree
- Incorrect: No kept rule predicts true label
- Ambiguous: Otherwise

**Implementation Steps**:
1. Load E1s library and validation split
2. For each flow, retrieve hybrid top-k
3. For each (hi, lo) pair:
   - Grade rules
   - Check if verdict matches ground truth
4. Report accuracy per pair
5. Select best (hi, lo)

### Task 7.5: LLM Confirmation ⏸️
**Status**: Not Started

**What's Needed**:
- Script: `scripts/confirm_grader_thresholds.py`
- Take best 2 (hi, lo) pairs from Task 7.4
- Run with LLM on 300 validation flows
- Freeze winner in `configs/e5_{dataset}.yaml`

**Why This Step**:
- Grid search uses verdict accuracy (no LLM)
- LLM confirmation ensures classification accuracy
- May reveal that high verdict accuracy ≠ high classification accuracy

### Task 7.6: Context Builder ✅
**Status**: Implemented in `src/grader.py`

**Per-Verdict Context**:
- **Correct**: Up to 3 rules, conditions marked as met
- **Ambiguous**: Rules with sat ≥ 0.5 + 5 exemplars + neighbour agreement
- **Incorrect**: 5 exemplars + neighbour agreement only

### Task 7.7: E4 and E5 Test Scripts ⏸️
**Status**: Not Started

**What's Needed**:
- `scripts/run_e4_test.py` - Filter only (drop Incorrect rules, no exemplars)
- `scripts/run_e5_test.py` - Full CRAG (filter + correct with exemplars)

**E4 Logic**:
1. Retrieve hybrid top-k
2. Grade rules
3. If verdict = "Incorrect", drop all rules
4. If verdict = "Correct" or "Ambiguous", keep filtered rules
5. Classify with kept rules only (no exemplars)

**E5 Logic**:
1. Retrieve hybrid top-k
2. Grade rules
3. Build context per verdict (uses exemplars for Ambiguous/Incorrect)
4. Classify with adaptive context

**Output Per Run**:
- `predictions.csv` (verdict, kept_rule_ids, sat/prec per rule, neighbour_agreement)
- `metrics.json` (accuracy, macro F1, per-class P/R/F1)
- `cost.json` (calls, tokens, USD)
- `verdict_breakdown.csv` (% flows per verdict, accuracy per verdict)

---

## Files Created

### Core Implementation
- ✅ `src/grader.py` (450+ lines)

### Tests
- ✅ `tests/test_grader.py` (500+ lines, 15/15 passing)

### Documentation
- ✅ `runs/PHASE_7_PROGRESS.md` (this file)

### Scripts (To Be Created)
- ⏸️ `scripts/tune_grader_thresholds.py`
- ⏸️ `scripts/confirm_grader_thresholds.py`
- ⏸️ `scripts/run_e4_test.py`
- ⏸️ `scripts/run_e5_test.py`

### Configs (To Be Created)
- ⏸️ `configs/e5_bot.yaml`
- ⏸️ `configs/e5_ton.yaml`

---

## Phase 7b: Verification (Not Started)

### Task 7b.1: Output Files ⏸️
Specify all output files for E4 and E5.

### Task 7b.2: Verification Script ⏸️
**File**: `scripts/verify_stage_7.py`

**Checks** (5 total):
1. Thresholds match best validation grid entry
2. Config hash matches test run
3. No single verdict > 90% (non-degenerate grader)
4. Every prediction logs verdict and kept rules
5. FLAG: LLM accuracy highest in Correct group

### Task 7b.3: Run Verification ⏸️
Execute `python scripts/verify_stage_7.py`

### Task 7b.4: CRAG Report ⏸️
**File**: `runs/CRAG_REPORT.md`

Document:
- Frozen thresholds and rationale
- Verdict mix (% per type)
- Accuracy per verdict
- E4 vs E3 (value of filtering)
- E5 vs E4 (value of correction)
- 3 worked examples per dataset

### Task 7b.5: Checkpoint ⏸️
CRAG results recorded and explained.

---

## Design Decisions

### Why Two-Stage Threshold Tuning?

**Stage 1** (Grid Search without LLM):
- Fast: No LLM calls
- Cheap: Verdict accuracy computable from rule matching alone
- Narrows search space to best 2-3 candidates

**Stage 2** (LLM Confirmation):
- Validates that verdict accuracy → classification accuracy
- Accounts for LLM behavior (may ignore context, misread rules)
- Final checkpoint before freezing

### Why Support Threshold = 5?

Rules with support < 5 are unreliable:
- Too few examples to estimate precision accurately
- May be overfitting to specific flow patterns
- Setting prec = 0.5 (random guess) prevents over-reliance

### Why Hi/Lo Thresholds?

**Hi (precision threshold)**:
- Controls trust in rules
- Hi too low → keep unreliable rules
- Hi too high → drop useful rules

**Lo (satisfaction threshold)**:
- Controls partial match tolerance
- Lo too low → allow rules with mostly failed conditions
- Lo too high → require perfect or near-perfect matches

**Interaction**:
- Both must pass: sat ≥ lo AND prec ≥ hi
- Independent filtering on two dimensions

---

## Hypotheses Being Tested

### H3: CRAG Beats Hybrid Retrieval

**Claim**: Filtering and correcting context (E5) beats raw hybrid retrieval (E3).

**Evidence**:
- E5 macro F1 vs E3 macro F1
- Verdict-specific accuracy (Correct should be highest)
- Error analysis (which verdict types fail)

**Failure Modes**:
- Grader too aggressive: Drops useful rules → Incorrect verdicts → exemplar-only context → lower F1
- Grader too permissive: Keeps bad rules → Correct verdicts with wrong rules → LLM misled
- Exemplars don't help: Ambiguous/Incorrect verdicts no better than dropping all context

---

## Execution Order (Once Complete)

### Prerequisites
```bash
# 1. E1s library must be built (Phase 5)
python scripts/run_e1s_build.py --dataset bot --tau 0.5 --limit 100

# 2. E3 must be run (Phase 6)
python scripts/run_e3_test.py --dataset bot --limit 50
```

### Phase 7 Execution
```bash
# 3. Tune grader thresholds (no LLM)
python scripts/tune_grader_thresholds.py --dataset bot

# 4. Confirm with LLM (300 flows)
python scripts/confirm_grader_thresholds.py --dataset bot

# 5. Run E4 (filter only)
python scripts/run_e4_test.py --dataset bot --limit 50

# 6. Run E5 (full CRAG)
python scripts/run_e5_test.py --dataset bot --limit 50

# 7. Verify Phase 7
python scripts/verify_stage_7.py --dataset both
```

---

## Cost Estimates

| Step | LLM Calls | Estimated Cost |
|------|-----------|----------------|
| Threshold tuning (Step 3) | 0 | $0.00 |
| LLM confirmation (Step 4) | ~600 | ~$1.50 |
| E4 test (Step 5, 50 flows) | ~50 | ~$0.10 |
| E5 test (Step 6, 50 flows) | ~50 | ~$0.10 |
| **Total Phase 7** | ~700 | ~$1.70 |

*Note: E5 may have higher tokens per call due to exemplars*

---

## Next Steps

### Immediate (Complete Phase 7)
1. Create `scripts/tune_grader_thresholds.py`
2. Create `scripts/confirm_grader_thresholds.py`
3. Create `scripts/run_e4_test.py`
4. Create `scripts/run_e5_test.py`

### Then (Phase 7b)
5. Create `scripts/verify_stage_7.py`
6. Create `runs/CRAG_REPORT.md` template
7. Document completion criteria

### Finally (Execute)
8. Run tuning and confirmation
9. Run E4 and E5 tests
10. Verify and document results

---

## Key Insights from Implementation

### Sat() Function
- Simple but powerful: share of conditions met
- Handles missing features gracefully (count as not met)
- All 6 operators supported
- Works with raw-unit values (no scaling needed)

### Grade() Function
- Two-stage filtering: sat first, then precision
- Support threshold prevents over-trust in rare rules
- Verdict logic is deterministic (no LLM needed)
- Returns detailed metadata for debugging

### Context Builder
- Adapts to verdict type
- Shows failed conditions for Ambiguous
- Uses exemplar pool for correction
- Neighbour agreement provides confidence signal

---

## Related Documentation

- Grader implementation: `src/grader.py`
- Grader tests: `tests/test_grader.py`
- Phase 6 completion: `runs/PHASE_6B_COMPLETION.md`
- Phase 5 completion: `runs/PHASE_5_COMPLETE_VERIFICATION.md`

---

**Last Updated**: 2024-11-27  
**Status**: Core grader complete and tested (15/15 tests passing)  
**Ready For**: Threshold tuning and E4/E5 implementation
