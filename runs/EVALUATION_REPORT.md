# Final Evaluation Report (Phase 9)

**Project**: CRAG-MAIDS  
**Date**: [YYYY-MM-DD]  
**Model**: gpt-6-luna  
**Datasets**: NF-BoT-IoT-v3, NF-ToN-IoT-v3

---

## Executive Summary

**Key Findings**:
- Best configuration: [EX] achieved [XX.X%] macro F1 on [dataset]
- Largest gain: [EX] → [EY] improved F1 by [X.X percentage points]
- Statistical significance: [X/Y] ladder steps showed significant improvement (McNemar's test, α=0.05)

**Hypotheses**:
- H1 (Numeric > Text retrieval): [SUPPORTED / NOT SUPPORTED]
- H2 (Hybrid > Single-channel): [SUPPORTED / NOT SUPPORTED]
- H3 (CRAG > Retrieval-only): [SUPPORTED / NOT SUPPORTED]

---

## 1. Ablation Ladder Results

### 1.1 Full Results Table

| Config | Dataset | Test Size | Accuracy | Precision | Recall | F1 | F1 95% CI | Benign FPR | Attack Miss |
|--------|---------|-----------|----------|-----------|--------|----|-----------|-----------| ------------|
| E0a | bot | 2000 | XX.X% | XX.X% | XX.X% | XX.X% | [XX.X, XX.X] | XX.X% | XX.X% |
| E0a | ton | 2000 | XX.X% | XX.X% | XX.X% | XX.X% | [XX.X, XX.X] | XX.X% | XX.X% |
| E1 | bot | 2000 | XX.X% | XX.X% | XX.X% | XX.X% | [XX.X, XX.X] | XX.X% | XX.X% |
| E1 | ton | 2000 | XX.X% | XX.X% | XX.X% | XX.X% | [XX.X, XX.X] | XX.X% | XX.X% |
| ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |

**Data**: `runs/final/results_table.csv`

---

### 1.2 Ladder Visualization

![Macro F1 with 95% Confidence Intervals](ladder_macro_f1.png)

**Observations**:
- [Describe visual trends - which steps show biggest jumps?]
- [Are confidence intervals overlapping between adjacent steps?]
- [Do both datasets show similar trends?]

---

## 2. Statistical Significance (McNemar's Tests)

### 2.1 BoT-IoT Dataset

| Comparison | n | n_01 | n_10 | Statistic | p-value | Significant? |
|------------|---|------|------|-----------|---------|--------------|
| E0a vs E1 | 2000 | XXX | XXX | XX.XX | 0.XXX | YES/NO |
| E1 vs E1s | 2000 | XXX | XXX | XX.XX | 0.XXX | YES/NO |
| E1s vs E2 | 2000 | XXX | XXX | XX.XX | 0.XXX | YES/NO |
| E2 vs E3 | 2000 | XXX | XXX | XX.XX | 0.XXX | YES/NO |
| E3 vs E4 | XXXX | XXX | XXX | XX.XX | 0.XXX | YES/NO |
| E4 vs E5 | XXXX | XXX | XXX | XX.XX | 0.XXX | YES/NO |
| E5 vs E6 | XXXX | XXX | XXX | XX.XX | 0.XXX | YES/NO |
| E5 vs E7 | XXXX | XXX | XXX | XX.XX | 0.XXX | YES/NO |

**Data**: `runs/final/mcnemar_bot.csv`

**Interpretation**:
- n_01 = flows where first config wrong, second config correct (improvement)
- n_10 = flows where first config correct, second config wrong (regression)
- If n_01 ≈ n_10, no significant difference

---

### 2.2 ToN-IoT Dataset

[Same table structure as 2.1]

**Data**: `runs/final/mcnemar_ton.csv`

---

## 3. Hypothesis Testing

### 3.1 H1: Numeric Retrieval Beats Text Retrieval

**Comparison**: E1s (text) vs E2 (numeric)

| Dataset | E1s F1 | E2 F1 | Δ | p-value | Result |
|---------|--------|-------|---|---------|--------|
| bot | XX.X% | XX.X% | +/-X.X pp | 0.XXX | YES/NO |
| ton | XX.X% | XX.X% | +/-X.X pp | 0.XXX | YES/NO |

**Conclusion**: H1 is [SUPPORTED / NOT SUPPORTED / MIXED]

**Evidence**:
- [Cite F1 improvements and statistical significance]
- [Explain if one dataset supports but other doesn't]

**Discussion**:
- [Why did numeric beat/fail to beat text?]
- [Feature engineering quality?]
- [Embedding quality?]

---

### 3.2 H2: Hybrid Retrieval Beats Single-Channel

**Comparison**: E2 (numeric only) vs E3 (hybrid)

| Dataset | E2 F1 | E3 F1 | Δ | p-value | Result |
|---------|-------|-------|---|---------|--------|
| bot | XX.X% | XX.X% | +/-X.X pp | 0.XXX | YES/NO |
| ton | XX.X% | XX.X% | +/-X.X pp | 0.XXX | YES/NO |

**Conclusion**: H2 is [SUPPORTED / NOT SUPPORTED / MIXED]

**Evidence**:
- [Cite F1 improvements and statistical significance]
- [RRF combining evidence from both channels]

**Discussion**:
- [Did RRF fusion help or hurt?]
- [Were the two channels complementary?]
- [Retrieval metrics: Precision@5, Hit@5, MRR]

---

### 3.3 H3: CRAG Beats Retrieval-Only

**Comparison**: E3 (hybrid retrieval) vs E5 (full CRAG)

| Dataset | E3 F1 | E5 F1 | Δ | p-value | Result |
|---------|-------|-------|---|---------|--------|
| bot | XX.X% | XX.X% | +/-X.X pp | 0.XXX | YES/NO |
| ton | XX.X% | XX.X% | +/-X.X pp | 0.XXX | YES/NO |

**Conclusion**: H3 is [SUPPORTED / NOT SUPPORTED / MIXED]

**Evidence**:
- [Cite F1 improvements and statistical significance]
- [Grader improved retrieval quality?]
- [Verdict-specific context helped?]

**Discussion**:
- [How much did grader help (E4 vs E3)?]
- [How much did exemplar correction help (E5 vs E4)?]
- [Which verdict types benefited most?]

---

## 4. Largest Gains Analysis

### 4.1 Largest F1 Improvement

**Step**: [EX] → [EY]  
**Dataset**: [bot/ton]  
**Gain**: [X.X] percentage points  
**p-value**: [0.XXX]

**Why This Step Mattered**:
- [Explain the mechanism]
- [What specific problem did it solve?]
- [Show example flows that were fixed]

---

### 4.2 Top 3 Improvements by Dataset

**BoT-IoT**:
1. [EX → EY]: +X.X pp
2. [EX → EY]: +X.X pp
3. [EX → EY]: +X.X pp

**ToN-IoT**:
1. [EX → EY]: +X.X pp
2. [EX → EY]: +X.X pp
3. [EX → EY]: +X.X pp

---

## 5. Confusion Matrix Analysis (E1 vs E5)

### 5.1 BoT-IoT

**Improvements** (fewer errors in E5):
1. [True Class] → [Pred Class]: XX → XX (-X errors)
2. [True Class] → [Pred Class]: XX → XX (-X errors)
3. ...

**Regressions** (more errors in E5):
1. [True Class] → [Pred Class]: XX → XX (+X errors)
2. ...

**Analysis**:
- CRAG fixed confusion between [Class A] and [Class B]
- CRAG did NOT fix confusion between [Class C] and [Class D]
- Hypothesis: [Why these confusions were/weren't fixed]

**Visualizations**: `runs/final/confusion_e1_vs_e5_bot.png`

---

### 5.2 ToN-IoT

[Same structure as 5.1]

---

## 6. Per-Class Performance

### 6.1 BoT-IoT Classes

| Class | E1 F1 | E5 F1 | Δ | Support |
|-------|-------|-------|---|---------|
| Benign | XX.X% | XX.X% | +/-X.X pp | 500 |
| DDoS | XX.X% | XX.X% | +/-X.X pp | 500 |
| DoS | XX.X% | XX.X% | +/-X.X pp | 500 |
| Reconnaissance | XX.X% | XX.X% | +/-X.X pp | 500 |

**Analysis**:
- [Which class benefited most from CRAG?]
- [Which class remains hardest to detect?]
- [Hypothesis for class-specific performance]

---

### 6.2 ToN-IoT Classes

[Same structure as 6.1]

---

## 7. Cost Analysis

### 7.1 Cost per Configuration

| Config | Dataset | Calls/Flow | Total USD | USD/Flow |
|--------|---------|------------|-----------|----------|
| E0a | bot | 1.0 | $XX.XX | $X.XXX |
| E1 | bot | ~1.X | $XX.XX | $X.XXX |
| ... | ... | ... | ... | ... |

**Observations**:
- E5 has highest cost due to exemplar context
- Cost vs performance tradeoff: [Analysis]

---

### 7.2 Total Project Cost

- Total LLM calls: [XXX,XXX]
- Total tokens: [XXX,XXX,XXX]
- Total USD: $[XXX.XX]

**Budget vs Actual**: [Compare to initial estimate]

---

## 8. LLM Variance Check

**Configuration**: E0a (zero-shot)  
**Flows**: 200  
**Runs**: 3

| Metric | Mean | Std Dev | Min | Max |
|--------|------|---------|-----|-----|
| Accuracy | XX.X% | X.X% | XX.X% | XX.X% |
| F1 | XX.X% | X.X% | XX.X% | XX.X% |

**Agreement Rate**: [XX.X%] of flows had identical predictions across all 3 runs

**Interpretation**:
- Low variance (< 1%): Results are stable and reproducible ✓
- Moderate variance (1-3%): Some non-determinism, but acceptable
- High variance (> 3%): Significant non-determinism, results less reliable ⚠️

**Actual**: [Interpret based on numbers]

**Data**: `runs/final/variance_check_bot.json`, `runs/final/variance_check_ton.json`

---

## 9. Robustness Results

### 9.1 Library Compaction (E6)

| Dataset | Original Rules | Merged Rules | Reduction | F1 Change |
|---------|----------------|--------------|-----------|-----------|
| bot | X,XXX | X,XXX | -XX.X% | +/-X.X pp |
| ton | X,XXX | X,XXX | -XX.X% | +/-X.X pp |

**Conclusion**: Library compaction [DID / DID NOT] hurt performance

---

### 9.2 Temporal Robustness (E7)

| Dataset | E5 F1 (Random) | E7 F1 (Time) | Temporal Gap |
|---------|----------------|--------------|--------------|
| bot | XX.X% | XX.X% | +/-X.X pp |
| ton | XX.X% | XX.X% | +/-X.X pp |

**Interpretation**:
- Gap < 2pp: Excellent temporal robustness ✓
- Gap 2-5pp: Acceptable, some temporal drift
- Gap > 5pp: Significant drift, library overfitting ⚠️

**Actual**: [Interpret based on numbers]

**Hypothesis**: [Why this gap? Concept drift? Near-duplicate inflation?]

---

## 10. Unexpected Results & Failures

### 10.1 Steps Where Expected Gain Did NOT Appear

[List from verify_stage_9.py check_4]

**Example**: [EX] → [EY] expected improvement but F1 stayed same/decreased

**Hypothesis**: [Why?]
- [Possible explanation 1]
- [Possible explanation 2]

**Investigation**: [What was done to understand this?]

---

### 10.2 Null Results

**Configuration**: [EX]  
**Expected**: [Description of expected improvement]  
**Actual**: [What happened]  
**p-value**: [X.XXX] (not significant)

**Conclusion**: This is a **genuine finding**, not a failure. The hypothesis was not supported by the data.

---

## 11. Comparison to Original Paper

### 11.1 MA-IDS Baseline (E1)

| Metric | Paper (GPT-4) | Ours (GPT-6-luna) | Δ |
|--------|---------------|-------------------|---|
| BoT-IoT F1 | XX.X% | XX.X% | +/-X.X pp |
| ToN-IoT F1 | XX.X% | XX.X% | +/-X.X pp |

**Differences**:
- Different LLM (GPT-4 vs GPT-6-luna)
- Reimplemented baseline
- 2,000-flow test sets (vs paper's [X,XXX])

**Interpretation**: [Are results comparable? Better or worse?]

---

### 11.2 CRAG Extensions (E4-E7)

The paper did not implement CRAG. Our E4-E7 are **novel contributions**:
- E4: Filter-only CRAG (drop Incorrect)
- E5: Full CRAG (grader + exemplar correction)
- E6: Library compaction
- E7: Temporal robustness

---

## 12. Limitations

### 12.1 Methodological Limitations

1. **Different LLM**: GPT-6-luna vs paper's GPT-4
2. **Reimplemented baseline**: Not using paper's exact code
3. **Small test sets**: 2,000 flows vs paper's larger evaluation
4. **Class-balanced sampling**: Not representative of real traffic mix
5. **Single-dataset training**: No cross-dataset generalization tested

---

### 12.2 Generalization Limitations

1. **Temporal**: E7 showed [X]pp drop on future flows
2. **Cross-dataset**: Not tested (train on bot, test on ton)
3. **Attack evolution**: May not generalize to novel attack types
4. **Feature set**: 14 features (paper's reconstruction, may differ from original)

---

### 12.3 Deployment Considerations

1. **Cost**: $[X.XX] per 2,000 flows → $[XX] per million flows
2. **Latency**: [X] seconds per flow (not measured, but API-dependent)
3. **Library size**: [X,XXX] rules may not scale to larger datasets
4. **Retraining**: Temporal drift suggests periodic retraining needed

---

## 13. Conclusions

### 13.1 Main Findings

1. **[Finding 1]**: [1-2 sentences]
2. **[Finding 2]**: [1-2 sentences]
3. **[Finding 3]**: [1-2 sentences]

---

### 13.2 Hypothesis Outcomes

- **H1 (Numeric > Text)**: [SUPPORTED / NOT SUPPORTED] - [Brief explanation]
- **H2 (Hybrid > Single)**: [SUPPORTED / NOT SUPPORTED] - [Brief explanation]
- **H3 (CRAG > Retrieval)**: [SUPPORTED / NOT SUPPORTED] - [Brief explanation]

---

### 13.3 Practical Implications

**For deployment**:
- Best configuration: [EX]
- Expected accuracy: [XX.X%] with [XX.X%, XX.X%] 95% CI
- Cost: $[X.XX] per 1,000 flows
- Retraining schedule: Every [X] days/weeks (based on E7 temporal gap)

**For research**:
- CRAG improved over retrieval-only by [X.X] pp
- Library compaction viable (E6 showed [minimal/no] performance loss)
- Temporal drift is [low/moderate/high], suggesting [interpretation]

---

## 14. Future Work

### 14.1 Immediate Extensions

1. **Cross-dataset evaluation**: Train on bot, test on ton
2. **Concept drift quantification**: Measure feature distribution shift
3. **Online learning**: Incremental library updates as new attacks emerge
4. **Local LLM**: Test with Llama 7B/13B (optional task 8.5)

---

### 14.2 Research Directions

1. **Active learning**: Prioritize flows for rule generation
2. **Multi-dataset library**: Single library trained on both datasets
3. **Attack attribution**: Not just detection, but attacker identification
4. **Real-time deployment**: Optimize for <100ms latency per flow

---

## Appendix A: Configurations

| Config | Description | Library | Retrieval | Grader | Exemplars |
|--------|-------------|---------|-----------|--------|-----------|
| E0a | Zero-shot baseline | None | None | No | No |
| E1 | MA-IDS (free text) | Free text | Text (top-1, τ≥0.5) | No | No |
| E1s | MA-IDS (structured) | Structured | Text (top-1, τ≥0.5) | No | No |
| E2 | Numeric retrieval | Structured | Numeric (top-k=5) | No | No |
| E3 | Hybrid retrieval | Structured | RRF (k=5, c=60) | No | No |
| E4 | Filter only | Structured | RRF (k=5) | Yes (drop Incorrect) | No |
| E5 | Full CRAG | Structured | RRF (k=5) | Yes | Ambiguous only |
| E6 | Merged library | Merged | RRF (k=5) | Yes | Ambiguous only |
| E7 | Time-ordered split | Structured (time) | RRF (k=5) | Yes | Ambiguous only |

---

## Appendix B: Methods

**Datasets**: NF-BoT-IoT-v3, NF-ToN-IoT-v3 (Luay et al., 2025)  
**Features**: 14 numeric features (excludes IPs)  
**Model**: gpt-6-luna (all experiments)  
**Run dates**: [Start date] to [End date]  
**Bootstrap**: 1,000 resamples for 95% CI  
**McNemar's test**: Two-tailed, continuity correction, α=0.05  
**Grader thresholds**: hi=[X.X], lo=[X.X] (tuned on validation)  

**Prompts**: See `src/prompts.py`  
**Code**: Available at [repository URL]

---

**Report completed**: [Date]  
**Author**: [Name]
