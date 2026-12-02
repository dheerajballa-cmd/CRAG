# CRAG Implementation Report (Phase 7)

**Dataset**: [bot/ton]  
**Date**: [YYYY-MM-DD]  
**Experiment**: E4 (Filter Only), E5 (Full CRAG)

---

## 1. Executive Summary

**Grader Performance**:
- Thresholds: hi = [X.X], lo = [X.X]
- Validation accuracy: [XX.X%]
- Verdict distribution: Correct=[XX%], Ambiguous=[XX%], Incorrect=[XX%]

**E4 Results (Filter Only)**:
- Test accuracy: [XX.X%]
- Improvement over E3 (Hybrid Retrieval): [+/-X.X%]
- Flows dropped: [XXX] ([XX%])

**E5 Results (Full CRAG)**:
- Test accuracy: [XX.X%]
- Improvement over E4: [+/-X.X%]
- Flows corrected: [XXX] ([XX%])

**Key Finding**: [1-2 sentence summary of main result]

---

## 2. Grader Threshold Selection

### Grid Search Results (Validation Set)

| hi  | lo  | Accuracy | Correct% | Ambiguous% | Incorrect% |
|-----|-----|----------|----------|------------|------------|
| 0.9 | 0.3 | XX.X%    | XX%      | XX%        | XX%        |
| 0.9 | 0.5 | XX.X%    | XX%      | XX%        | XX%        |
| ... | ... | ...      | ...      | ...        | ...        |
| **X.X** | **X.X** | **XX.X%** | **XX%** | **XX%** | **XX%** |

**Selected thresholds**: hi=[X.X], lo=[X.X]

**Rationale**: [Brief explanation of why these thresholds were selected]

### LLM Confirmation (300 Validation Flows)

- LLM agreement with grader: [XX.X%]
- Verdict changes after LLM review: [X] flows
- Final configuration: `configs/e5_[dataset].yaml`

---

## 3. Verdict Distribution

### Validation Set (N=[1000])

| Verdict    | Count | Percentage |
|------------|-------|------------|
| Correct    | XXX   | XX.X%      |
| Ambiguous  | XXX   | XX.X%      |
| Incorrect  | XXX   | XX.X%      |

### Test Set (N=[2000])

| Verdict    | Count | Percentage |
|------------|-------|------------|
| Correct    | XXX   | XX.X%      |
| Ambiguous  | XXX   | XX.X%      |
| Incorrect  | XXX   | XX.X%      |

**Analysis**: [Comment on distribution - is it reasonable? Any degenerate behavior?]

---

## 4. Accuracy by Verdict (Test Set)

| Verdict    | Count | Accuracy | Precision | Recall | F1    |
|------------|-------|----------|-----------|--------|-------|
| Correct    | XXX   | XX.X%    | XX.X%     | XX.X%  | XX.X% |
| Ambiguous  | XXX   | XX.X%    | XX.X%     | XX.X%  | XX.X% |
| Incorrect  | XXX   | XX.X%    | XX.X%     | XX.X%  | XX.X% |
| **Overall**| 2000  | **XX.X%**| **XX.X%** | **XX.X%**| **XX.X%** |

**Expected pattern**: Correct > Ambiguous > Incorrect

**Actual pattern**: [Describe what was observed]

**Flag**: [Any warnings if Correct doesn't have highest accuracy]

---

## 5. E4 Results: Filter Only (Drop Incorrect)

### Strategy
- Keep: Correct + Ambiguous verdicts
- Drop: Incorrect verdicts
- No retrieval correction applied

### Results

| Metric     | E3 (Hybrid) | E4 (Filter) | Δ      |
|------------|-------------|-------------|--------|
| Accuracy   | XX.X%       | XX.X%       | +/-X.X%|
| Precision  | XX.X%       | XX.X%       | +/-X.X%|
| Recall     | XX.X%       | XX.X%       | +/-X.X%|
| F1         | XX.X%       | XX.X%       | +/-X.X%|
| Test size  | 2000        | XXXX        | -XXX   |

**Interpretation**: [Did filtering improve accuracy? At what cost?]

---

## 6. E5 Results: Full CRAG (Grader + Exemplar Correction)

### Strategy
- **Correct verdict**: Use retrieved rules as-is
- **Ambiguous verdict**: Add 3 exemplars + ambiguity context
- **Incorrect verdict**: Drop flow (same as E4)

### Results

| Metric     | E4 (Filter) | E5 (Full CRAG) | Δ      |
|------------|-------------|----------------|--------|
| Accuracy   | XX.X%       | XX.X%          | +/-X.X%|
| Precision  | XX.X%       | XX.X%          | +/-X.X%|
| Recall     | XX.X%       | XX.X%          | +/-X.X%|
| F1         | XX.X%       | XX.X%          | +/-X.X%|
| Test size  | XXXX        | XXXX           | 0      |

**Interpretation**: [Did exemplar correction help on Ambiguous cases?]

---

## 7. E3 → E4 → E5 Progression

| Experiment | Description              | Test Acc | Test Size | Δ Acc vs Prev |
|------------|--------------------------|----------|-----------|---------------|
| E3         | Hybrid retrieval (RRF)   | XX.X%    | 2000      | -             |
| E4         | Filter (drop Incorrect)  | XX.X%    | XXXX      | +/-X.X%       |
| E5         | Full CRAG                | XX.X%    | XXXX      | +/-X.X%       |

**Net improvement** (E5 vs E3): [+/-X.X%]

**Key insight**: [1-2 sentences on overall trajectory]

---

## 8. Worked Examples: Correct Verdicts

### Example 1: High-Confidence Correct

**Flow ID**: [flow_id]  
**Label**: [Attack/Benign]  
**Verdict**: Correct (agreement=0.XX, num_neighbours=X)

**Retrieved Rules**:
1. [Rule description]
2. [Rule description]

**LLM Prediction**: [Attack/Benign] ✓  
**Reasoning**: [Excerpt from LLM reasoning]

**Analysis**: [Why grader marked this Correct]

---

## 9. Worked Examples: Ambiguous Verdicts

### Example 2: Low-Confidence Ambiguous

**Flow ID**: [flow_id]  
**Label**: [Attack/Benign]  
**Verdict**: Ambiguous (agreement=0.XX, num_neighbours=X)

**Retrieved Rules**:
1. [Rule description] (contradictory)
2. [Rule description] (contradictory)

**Exemplars Added**: 3 nearest neighbors (2 Attack, 1 Benign)

**LLM Prediction (E5)**: [Attack/Benign]  
**Reasoning**: [Excerpt from LLM reasoning]

**Analysis**: [Why grader marked this Ambiguous, did exemplars help?]

---

## 10. Worked Examples: Incorrect Verdicts

### Example 3: Low-Support Incorrect

**Flow ID**: [flow_id]  
**Label**: [Attack/Benign]  
**Verdict**: Incorrect (agreement=0.XX, num_neighbours=X)

**Retrieved Rules**:
1. [Rule description] (low support)
2. [Rule description] (low support)

**Action**: Flow dropped in E4/E5

**Analysis**: [Why grader marked this Incorrect - low support? Contradictory? No matches?]

---

## 11. Error Analysis

### Common Error Patterns

**Pattern 1**: [Description]  
- Frequency: [X flows]  
- Example: [flow_id]  
- Suggested fix: [Idea]

**Pattern 2**: [Description]  
- Frequency: [X flows]  
- Example: [flow_id]  
- Suggested fix: [Idea]

---

## 12. Conclusions and Next Steps

### Key Findings
1. [Finding 1]
2. [Finding 2]
3. [Finding 3]

### Limitations
1. [Limitation 1 - e.g., drops X% of test set]
2. [Limitation 2 - e.g., grader accuracy only XX%]

### Recommended Actions
1. **Phase 8 (Rule Merging)**: [Brief rationale]
2. **Threshold Retuning**: [If needed based on results]
3. **Alternative Graders**: [If current approach showed issues]

---

## Appendix: Configuration

**Library**: `runs/library_e1s_[dataset]/`  
**Grader Thresholds**: hi=[X.X], lo=[X.X]  
**Config Hash**: [XXXXXXXX]  
**Validation Size**: 1000 flows  
**Test Size**: 2000 flows  

**Files Generated**:
- `configs/e5_[dataset].yaml`
- `runs/grader_tuning_[dataset]/threshold_grid_results.json`
- `runs/e4_[dataset]/predictions_[timestamp].parquet`
- `runs/e4_[dataset]/metrics_[timestamp].json`
- `runs/e5_[dataset]/predictions_[timestamp].parquet`
- `runs/e5_[dataset]/metrics_[timestamp].json`
