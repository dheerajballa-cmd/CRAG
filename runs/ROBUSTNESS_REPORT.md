# Robustness Report (Phase 8)

**Dataset**: [bot/ton]  
**Date**: [YYYY-MM-DD]  
**Experiments**: E6 (Merged Library), E7 (Time-Ordered Split)

---

## 1. Executive Summary

**Rule Merging (E6)**:
- Original library: [X,XXX] rules
- Merged library: [X,XXX] rules
- Reduction: [XX.X%]
- F1 change: [+/-X.X%] vs E5

**Time-Ordered Split (E7)**:
- Random split F1: [XX.X%] (E5)
- Time split F1: [XX.X%] (E7)
- Temporal robustness gap: [+/-X.X percentage points]

**Key Finding**: [1-2 sentence summary of robustness results]

---

## 2. Rule Merging Analysis

### 2.1 Merge Strategy

**Near-Duplicate Criteria**:
Two rules are merged when they have:
1. Same `predicts` class
2. Same features and operators
3. Thresholds within 10% of feature's build-split std

**Merge Decision**: Keep the higher-precision rule

---

### 2.2 Merge Statistics

| Metric | Value |
|--------|-------|
| Original rules | X,XXX |
| Kept rules | X,XXX |
| Removed rules | XXX |
| Merge groups | XXX |
| Reduction | XX.X% |

**Interpretation**: [Is this reduction rate expected? Does it suggest over-fitting to specific flows?]

---

### 2.3 Examples of Merged Rules

#### Example 1: Near-Duplicate Merge

**Kept Rule** (ID: [flow_id], Precision: 0.XX):
```
IF IN_BYTES > 1500 AND OUT_PKTS < 10 THEN DDoS
```

**Removed Rule** (ID: [flow_id], Precision: 0.XX):
```
IF IN_BYTES > 1520 AND OUT_PKTS < 11 THEN DDoS
```

**Analysis**: Thresholds differ by [X]% of feature std. Lower-precision rule removed.

---

## 3. E6 Results: CRAG on Merged Library

### 3.1 Performance Comparison

| Metric | E5 (Original) | E6 (Merged) | Δ |
|--------|---------------|-------------|---|
| Library size | X,XXX | X,XXX | -XX% |
| Test accuracy | XX.X% | XX.X% | +/-X.X% |
| Macro F1 | XX.X% | XX.X% | +/-X.X% |
| Precision | XX.X% | XX.X% | +/-X.X% |
| Recall | XX.X% | XX.X% | +/-X.X% |

**Statistical Significance**: [McNemar's test p-value, if computed]

---

### 3.2 Interpretation

**Expected Outcome**: Library size reduces, F1 stays roughly the same or slightly improves (removed near-duplicates were overfitting).

**Actual Outcome**: [Describe what happened]

**Analysis**:
- If F1 improved: Merging removed overfitted rules → better generalization
- If F1 stayed same: Near-duplicates were truly redundant → no information loss
- If F1 dropped significantly: Merging was too aggressive → review threshold

---

## 4. Time-Ordered Split Analysis

### 4.1 Split Construction

**Random Split** (Phases 1-7):
- Stratified random sampling per class
- Build/Val/Test: earliest and latest flows mixed

**Time-Ordered Split** (Phase 8):
- Build/Val: Earliest 70% of each class
- Test: Latest 20% of each class
- Gap: [X] days / [X] hours median

**Purpose**: Test whether model generalizes to future flows (temporal robustness).

---

### 4.2 Temporal Gaps Per Class

| Class | Latest Build Time | Earliest Test Time | Gap |
|-------|-------------------|-------------------|-----|
| Benign | [timestamp] | [timestamp] | [X] days |
| DDoS | [timestamp] | [timestamp] | [X] days |
| DoS | [timestamp] | [timestamp] | [X] days |
| Reconnaissance | [timestamp] | [timestamp] | [X] days |
| ... | ... | ... | ... |

**Interpretation**: [Are gaps consistent across classes? Any anomalies?]

---

## 5. E7 Results: Best Config on Time-Ordered Split

### 5.1 Configuration Used

**Base config**: [E5 or E6]  
**Library built on**: Time-ordered build split (earliest 70%)  
**Test evaluated on**: Time-ordered test split (latest 20%)

---

### 5.2 Performance Comparison

| Metric | E5 (Random Split) | E7 (Time Split) | Temporal Gap |
|--------|-------------------|-----------------|--------------|
| Test accuracy | XX.X% | XX.X% | +/-X.X pp |
| Macro F1 | XX.X% | XX.X% | +/-X.X pp |
| Precision | XX.X% | XX.X% | +/-X.X pp |
| Recall | XX.X% | XX.X% | +/-X.X pp |
| Library size | X,XXX | X,XXX | - |

**Temporal gap** = E5 F1 - E7 F1 (positive = performance drop on future flows)

---

### 5.3 Interpretation

**Expected Outcome**: Small temporal gap (< 5pp) suggests good generalization. Large gap suggests rules overfit to training time period.

**Actual Outcome**: [Describe what happened]

**Analysis**:
- **Gap < 2pp**: Excellent temporal robustness, model generalizes well to future
- **Gap 2-5pp**: Acceptable, some temporal drift but model is still useful
- **Gap > 5pp**: Significant temporal drift, library may be overfitting to specific attack patterns from training period

**Hypothesis**: [Why did we see this gap? Dataset properties? Attack evolution?]

---

## 6. Per-Class Temporal Robustness

### 6.1 F1 by Class: Random vs Time Split

| Class | E5 F1 (Random) | E7 F1 (Time) | Δ |
|-------|----------------|--------------|---|
| Benign | XX.X% | XX.X% | +/-X.X% |
| DDoS | XX.X% | XX.X% | +/-X.X% |
| DoS | XX.X% | XX.X% | +/-X.X% |
| Reconnaissance | XX.X% | XX.X% | +/-X.X% |
| ... | ... | ... | ... |

**Analysis**: [Which classes showed biggest drop? Which were stable?]

---

### 6.2 Classes with Largest Temporal Drift

**[Class Name]**: F1 dropped [XX]pp  
**Hypothesis**: [Attack tactics evolved over time? Training rules too specific?]  
**Example**: [Show a rule that worked on early flows but failed on late flows]

---

## 7. Random vs Time Split: What Explains the Gap?

### 7.1 Hypothesis 1: Near-Duplicate Inflation

**Test**: Compare library built on random split vs time split.

**Evidence**:
- Random split library: [X,XXX] rules
- Time split library: [X,XXX] rules
- Difference: [XXX] rules ([XX%])

**Interpretation**:
- Large difference suggests random splits contained near-duplicates from same time period
- These inflated performance artificially (test flows similar to build flows)
- Time split removes this inflation by separating training and test temporally

---

### 7.2 Hypothesis 2: Concept Drift

**Test**: Check if attack patterns changed over time.

**Evidence**: [Examine feature distributions: early vs late flows]

**Interpretation**: [Did attack characteristics shift? New variants emerged?]

---

### 7.3 Hypothesis 3: Class Imbalance Over Time

**Test**: Check if class distributions changed over time.

| Class | Early Flows (%) | Late Flows (%) | Δ |
|-------|----------------|----------------|---|
| Benign | XX% | XX% | +/-X% |
| DDoS | XX% | XX% | +/-X% |
| ... | ... | ... | ... |

**Interpretation**: [Did test set have different class mix than build set?]

---

## 8. Merge × Time Interaction (Optional: E7 on Merged Library)

If you ran E7 with both E5 (original) and E6 (merged) base configs:

| Config | Random F1 | Time F1 | Temporal Gap |
|--------|-----------|---------|--------------|
| E5 (Original) | XX.X% | XX.X% | +/-X.X pp |
| E6 (Merged) | XX.X% | XX.X% | +/-X.X pp |

**Question**: Does merging reduce temporal gap?

**Hypothesis**: If merging removes overfitted near-duplicates, it may improve temporal robustness.

**Actual**: [Describe results]

---

## 9. Worked Example: Temporal Robustness Failure

**Flow ID**: [flow_id]  
**True Label**: [Attack]  
**E5 Prediction (Random Split)**: [Attack] ✓  
**E7 Prediction (Time Split)**: [Benign] ✗  

**Retrieved Rules (E5)**:
1. [Rule that matched early attack variant]
2. [Rule that matched early attack variant]

**Retrieved Rules (E7)**:
1. [No relevant rules, or rules don't match late attack variant]

**Analysis**: [Why did rules fail on this later flow? Feature values changed?]

---

## 10. Worked Example: Temporal Robustness Success

**Flow ID**: [flow_id]  
**True Label**: [Attack]  
**E5 Prediction (Random Split)**: [Attack] ✓  
**E7 Prediction (Time Split)**: [Attack] ✓  

**Retrieved Rules (E7)**:
1. [General rule that works across time periods]
2. [General rule that works across time periods]

**Analysis**: [Why did these rules generalize well? Abstract enough? Core features?]

---

## 11. Conclusions

### 11.1 Rule Merging (E6)

**Key Finding**: [Summarize merge impact on performance]

**Recommendation**: 
- If F1 stayed same or improved: Use merged library for deployment (smaller, same performance)
- If F1 dropped: Investigate threshold (10% may be too aggressive for this dataset)

---

### 11.2 Temporal Robustness (E7)

**Key Finding**: [Summarize temporal gap]

**Implications**:
- **For research**: Temporal gap quantifies generalization beyond random-split metrics
- **For deployment**: Large gap suggests model needs periodic retraining on recent data
- **For paper**: Random-split performance may overestimate real-world performance

**Recommendation**:
- Always report time-ordered split performance alongside random split
- If gap > 5pp, investigate concept drift and consider online learning

---

### 11.3 Comparison to Paper

**Paper's Results**: [If paper reported temporal robustness, compare here]

**Our Results**: [E7 F1 on bot/ton]

**Differences**: [Explain any discrepancies - different model, dataset, etc.]

---

## 12. Limitations and Future Work

**Limitations**:
1. Time split only tests one temporal gap (earliest 70% → latest 20%)
2. No concept drift quantification (feature distribution shift not measured)
3. Single library rebuild (no comparison of different stream orders)

**Future Work**:
1. Test multiple temporal gaps (e.g., 1 week, 1 month, 3 months)
2. Quantify concept drift using distribution shift metrics
3. Implement online learning: periodically add new rules as attacks evolve
4. Test cross-dataset generalization: train on bot, test on ton

---

## Appendix: Configuration

**Merged Library**:
- Path: `runs/library_struct_merged_[dataset]/`
- Merge threshold: 10% of feature std
- Merge log: `merge_log.jsonl`

**Time-Ordered Splits**:
- Build: `data/splits/[dataset]_time_build.parquet`
- Val: `data/splits/[dataset]_time_val.parquet`
- Test: `data/splits/[dataset]_time_test.parquet`

**E6 Results**: `runs/e6_[dataset]/`  
**E7 Results**: `runs/e7_[dataset]_[e5|e6]/`
