# Phase 6: Retrieval Report (E2, E3)

**Date**: [TO BE FILLED]  
**Status**: [TO BE FILLED]  
**Experiments**: E2 (Numeric Retrieval), E3 (Hybrid RRF)

---

## Executive Summary

[TO BE FILLED: 3-4 sentences summarizing key findings]

**Key Results**:
- E2 (Numeric) macro F1: [BOT]% / [TON]%
- E3 (Hybrid) macro F1: [BOT]% / [TON]%
- E3 improvement over E2: [BOT]+X.X% / [TON]+X.X%

**Hypotheses**:
- **H1** (Numeric > Text): [SUPPORTED / NOT SUPPORTED]
- **H2** (Hybrid > Numeric): [SUPPORTED / NOT SUPPORTED]

---

## 1. Retrieval Metrics (Validation)

### 1.1 BoT-IoT

Retrieval quality metrics computed on validation set (before any LLM calls):

| Mode | k | Precision@k | Hit@k | MRR |
|------|---|-------------|-------|-----|
| Channel B (Text) | 3 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Channel B (Text) | 5 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Channel B (Text) | 10 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Channel A (Numeric) | 3 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Channel A (Numeric) | 5 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Channel A (Numeric) | 10 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Hybrid (RRF) | 3 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Hybrid (RRF) | 5 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Hybrid (RRF) | 10 | [X.XXXX] | [X.XXXX] | [X.XXXX] |

**Chosen k**: [X] (based on [hit rate / precision / both])

**Rationale**: [TO BE FILLED: Why this k was chosen]

### 1.2 ToN-IoT

| Mode | k | Precision@k | Hit@k | MRR |
|------|---|-------------|-------|-----|
| Channel B (Text) | 3 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Channel B (Text) | 5 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Channel B (Text) | 10 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Channel A (Numeric) | 3 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Channel A (Numeric) | 5 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Channel A (Numeric) | 10 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Hybrid (RRF) | 3 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Hybrid (RRF) | 5 | [X.XXXX] | [X.XXXX] | [X.XXXX] |
| Hybrid (RRF) | 10 | [X.XXXX] | [X.XXXX] | [X.XXXX] |

**Chosen k**: [X] (based on [hit rate / precision / both])

**Rationale**: [TO BE FILLED: Why this k was chosen]

---

## 2. Classification Results (Test)

### 2.1 BoT-IoT

| Configuration | Accuracy | Macro P | Macro R | Macro F1 | Cost | Calls |
|---------------|----------|---------|---------|----------|------|-------|
| E1s (Baseline) | [XX.X]% | [XX.X]% | [XX.X]% | [XX.X]% | $[X.XX] | [XXX] |
| E2 (Numeric) | [XX.X]% | [XX.X]% | [XX.X]% | [XX.X]% | $[X.XX] | [XXX] |
| E3 (Hybrid) | [XX.X]% | [XX.X]% | [XX.X]% | [XX.X]% | $[X.XX] | [XXX] |

**E2 vs E1s**: [+/-X.X]% F1
**E3 vs E2**: [+/-X.X]% F1

#### Per-Class F1 (BoT-IoT)

| Class | E1s | E2 | E3 | Change (E3-E1s) |
|-------|-----|----|----|-----------------|
| Benign | [XX.X]% | [XX.X]% | [XX.X]% | [+/-X.X]% |
| DDoS | [XX.X]% | [XX.X]% | [XX.X]% | [+/-X.X]% |
| DoS | [XX.X]% | [XX.X]% | [XX.X]% | [+/-X.X]% |
| Reconnaissance | [XX.X]% | [XX.X]% | [XX.X]% | [+/-X.X]% |

### 2.2 ToN-IoT

| Configuration | Accuracy | Macro P | Macro R | Macro F1 | Cost | Calls |
|---------------|----------|---------|---------|----------|------|-------|
| E1s (Baseline) | [XX.X]% | [XX.X]% | [XX.X]% | [XX.X]% | $[X.XX] | [XXX] |
| E2 (Numeric) | [XX.X]% | [XX.X]% | [XX.X]% | [XX.X]% | $[X.XX] | [XXX] |
| E3 (Hybrid) | [XX.X]% | [XX.X]% | [XX.X]% | [XX.X]% | $[X.XX] | [XXX] |

**E2 vs E1s**: [+/-X.X]% F1
**E3 vs E2**: [+/-X.X]% F1

#### Per-Class F1 (ToN-IoT)

| Class | E1s | E2 | E3 | Change (E3-E1s) |
|-------|-----|----|----|-----------------|
| Benign | [XX.X]% | [XX.X]% | [XX.X]% | [+/-X.X]% |
| scanning | [XX.X]% | [XX.X]% | [XX.X]% | [+/-X.X]% |
| ddos | [XX.X]% | [XX.X]% | [XX.X]% | [+/-X.X]% |
| Backdoor | [XX.X]% | [XX.X]% | [XX.X]% | [+/-X.X]% |
| dos | [XX.X]% | [XX.X]% | [XX.X]% | [+/-X.X]% |
| injection | [XX.X]% | [XX.X]% | [XX.X]% | [+/-X.X]% |
| password | [XX.X]% | [XX.X]% | [XX.X]% | [+/-X.X]% |
| xss | [XX.X]% | [XX.X]% | [XX.X]% | [+/-X.X]% |
| mitm | [XX.X]% | [XX.X]% | [XX.X]% | [+/-X.X]% |

---

## 3. Hypothesis Tests

### 3.1 H1: Numeric Retrieval Beats Text Retrieval

**Claim**: Channel A (numeric vectors with L2 distance) retrieves more relevant rules than Channel B (text embeddings with cosine similarity).

**Evidence** (Validation Metrics):

| Dataset | Channel A Prec@5 | Channel B Prec@5 | Difference | Supported? |
|---------|------------------|------------------|------------|------------|
| BoT-IoT | [X.XXXX] | [X.XXXX] | [+/-X.XXXX] | [YES/NO] |
| ToN-IoT | [X.XXXX] | [X.XXXX] | [+/-X.XXXX] | [YES/NO] |

**Interpretation**:

[TO BE FILLED: Explain whether H1 is supported and why. If not supported, investigate feature scaling, vector normalization, or the choice of L2 vs other distance metrics.]

**Possible explanations if H1 not supported**:
- Feature scaling issues (log1p + z-score may not preserve similarity structure)
- Text embeddings capture semantic similarity better than numeric L2
- Structured rules may naturally cluster better in embedding space
- L2 distance on mixed features (counts, flags, one-hots) may not be meaningful

### 3.2 H2: Hybrid Retrieval Beats Single-Channel

**Claim**: RRF fusion of Channel A and Channel B retrieves better rules than Channel A alone, leading to higher classification F1.

**Evidence** (Test Classification):

| Dataset | E2 Macro F1 | E3 Macro F1 | Difference | Supported? |
|---------|-------------|-------------|------------|------------|
| BoT-IoT | [X.XXXX] | [X.XXXX] | [+/-X.XXXX] | [YES/NO] |
| ToN-IoT | [X.XXXX] | [X.XXXX] | [+/-X.XXXX] | [YES/NO] |

**Interpretation**:

[TO BE FILLED: Explain whether H2 is supported and why. If not supported, investigate RRF parameters, k choice, or whether the two channels retrieve redundant rules.]

**Possible explanations if H2 not supported**:
- Channels retrieve largely overlapping rules
- LLM ignores or is confused by larger context (k too high)
- RRF c=60 may not be optimal for this task
- Numeric channel alone may already retrieve optimal rules

---

## 4. Worked Examples

### 4.1 Example 1: [Class Name] - [Correct/Incorrect] Classification

**Dataset**: [BoT-IoT / ToN-IoT]  
**Flow ID**: [XXXX]  
**True Label**: [XXXX]  
**E1s Prediction**: [XXXX] ([Correct/Wrong])  
**E2 Prediction**: [XXXX] ([Correct/Wrong])  
**E3 Prediction**: [XXXX] ([Correct/Wrong])

**Flow Features** (key fields):
```
L4_DST_PORT: [XXXX]
PROTOCOL: [XXXX]
IN_BYTES: [XXXX]
OUT_BYTES: [XXXX]
TCP_FLAGS: [XXXX]
...
```

**E2 Retrieved Rules** (Channel A, k=[X]):
1. Rule [ID]: [TEXT]
   - Distance: [X.XXXX]
   - Predicts: [CLASS]
2. Rule [ID]: [TEXT]
   - Distance: [X.XXXX]
   - Predicts: [CLASS]
...

**E3 Retrieved Rules** (Hybrid RRF, k=[X]):
1. Rule [ID]: [TEXT]
   - RRF Score: [X.XXXX]
   - Predicts: [CLASS]
   - Source: [Channel A / Channel B / Both]
2. Rule [ID]: [TEXT]
   - RRF Score: [X.XXXX]
   - Predicts: [CLASS]
   - Source: [Channel A / Channel B / Both]
...

**Analysis**:

[TO BE FILLED: Explain why E3 succeeded/failed where E2 succeeded/failed. What did the hybrid retrieval add? Did RRF surface a better rule?]

### 4.2 Example 2: [Class Name] - [Correct/Incorrect] Classification

[Same structure as 4.1]

### 4.3 Example 3: [Class Name] - [Correct/Incorrect] Classification

[Same structure as 4.1]

---

## 5. Retrieval Quality Analysis

### 5.1 RRF Score Distribution

[TO BE FILLED: Histogram or statistics on RRF scores in E3. Are most rules from one channel, or is fusion balanced?]

### 5.2 Channel Agreement

[TO BE FILLED: How often do Channel A and Channel B retrieve the same rule in the top-k? High overlap suggests redundancy, low overlap suggests complementary information.]

### 5.3 Retrieval Diversity

[TO BE FILLED: How many unique rules are retrieved across test flows? Low diversity may indicate a small set of "universal" rules dominate.]

---

## 6. Cost Analysis

| Experiment | Dataset | Flows | Calls | Tokens | USD | $/flow |
|------------|---------|-------|-------|--------|-----|--------|
| E2 | BoT-IoT | [XXX] | [XXX] | [XXX,XXX] | $[X.XX] | $[X.XXX] |
| E2 | ToN-IoT | [XXX] | [XXX] | [XXX,XXX] | $[X.XX] | $[X.XXX] |
| E3 | BoT-IoT | [XXX] | [XXX] | [XXX,XXX] | $[X.XX] | $[X.XXX] |
| E3 | ToN-IoT | [XXX] | [XXX] | [XXX,XXX] | $[X.XX] | $[X.XXX] |

**Total Phase 6 Cost**: $[X.XX]

**Notes**:
- E3 has same call count as E2 (k unchanged)
- Higher token count in E3 if k is large (more rules in context)
- Retrieval metrics computation was free (no LLM)

---

## 7. Discussion

### 7.1 Why Numeric Retrieval Works (or Doesn't)

[TO BE FILLED: Discuss H1 results. If numeric beat text, explain why (feature engineering, L2 captures flow similarity). If not, explain why (semantic vs numeric similarity).]

### 7.2 Why Hybrid Helps (or Doesn't)

[TO BE FILLED: Discuss H2 results. If hybrid beat numeric, explain the complementarity. If not, explain the redundancy or LLM behavior.]

### 7.3 Implications for CRAG (Phase 7)

[TO BE FILLED: How do these results inform the design of the retrieval evaluator in Phase 7? Should CRAG filter based on numeric similarity, text similarity, or both?]

---

## 8. Limitations

1. **k Selection**: Chosen from validation retrieval metrics, not validation classification metrics. May not be optimal for LLM performance.

2. **RRF c=60**: Standard value, not tuned. Sensitivity analysis deferred to future work.

3. **Distance Metrics**: L2 for numeric, cosine for text. Alternative metrics (Mahalanobis, angular) not tested.

4. **Feature Scaling**: Log1p + z-score may not preserve similarity structure for all features.

5. **Library Size**: Small libraries (19-100 rules) may not benefit from retrieval as much as larger libraries would.

---

## 9. Frozen Configurations

### 9.1 E2 (Numeric Retrieval)

**BoT-IoT** (`configs/e2_bot.yaml`):
```yaml
retrieval:
  mode: channel_a
  k: [X]
  chosen_from: validation_hit_rate_and_precision
library:
  path: runs/library_e1s_bot
  index: index_numeric.faiss
frozen: true
frozen_date: 2024-11-27
```

**ToN-IoT** (`configs/e2_ton.yaml`):
```yaml
retrieval:
  mode: channel_a
  k: [X]
  chosen_from: validation_hit_rate_and_precision
library:
  path: runs/library_e1s_ton
  index: index_numeric.faiss
frozen: true
frozen_date: 2024-11-27
```

### 9.2 E3 (Hybrid Retrieval)

**BoT-IoT** (`configs/e3_bot.yaml`):
```yaml
retrieval:
  mode: hybrid
  k: [X]
  rrf_c: 60
  chosen_from: validation_hit_rate_and_precision
library:
  path: runs/library_e1s_bot
  index_numeric: index_numeric.faiss
  index_text: index_text.faiss
frozen: true
frozen_date: 2024-11-27
```

**ToN-IoT** (`configs/e3_ton.yaml`):
```yaml
retrieval:
  mode: hybrid
  k: [X]
  rrf_c: 60
  chosen_from: validation_hit_rate_and_precision
library:
  path: runs/library_e1s_ton
  index_numeric: index_numeric.faiss
  index_text: index_text.faiss
frozen: true
frozen_date: 2024-11-27
```

---

## 10. Comparison with Paper

| Metric | Paper (E3) | Ours (E3) | Difference |
|--------|------------|-----------|------------|
| BoT-IoT Macro F1 | [XX.X]% | [XX.X]% | [+/-X.X]% |
| ToN-IoT Macro F1 | [XX.X]% | [XX.X]% | [+/-X.X]% |

**Notes**:
- Different LLM: Paper used [MODEL], we use qwen-2.5-72b-instruct
- Different library size: Paper had [XXXX] rules, we have [XXX]
- Different test set size: Paper [XXXX] flows, we use [XXX]

---

## 11. Conclusions

[TO BE FILLED: 5-6 sentences summarizing Phase 6 findings]

1. **H1 (Numeric > Text)**: [SUPPORTED / NOT SUPPORTED] - [Brief explanation]

2. **H2 (Hybrid > Numeric)**: [SUPPORTED / NOT SUPPORTED] - [Brief explanation]

3. **Optimal k**: [X] for both datasets based on [criterion]

4. **E2 vs E1s**: [Improvement / Degradation / No change] of [+/-X.X]% F1

5. **E3 vs E2**: [Improvement / Degradation / No change] of [+/-X.X]% F1

6. **Next Step**: Phase 7 CRAG will [use hybrid / use numeric only / try different fusion] based on these results

---

## 12. Files Generated

### Validation Metrics
- `runs/retrieval_metrics_bot.json`
- `runs/retrieval_metrics_ton.json`

### Configs
- `configs/e2_bot.yaml`, `configs/e2_ton.yaml`
- `configs/e3_bot.yaml`, `configs/e3_ton.yaml`

### Test Results
- `runs/e2_bot/`: predictions.csv, metrics.json, cost.json, config_hash.txt
- `runs/e2_ton/`: predictions.csv, metrics.json, cost.json, config_hash.txt
- `runs/e3_bot/`: predictions.csv, metrics.json, cost.json, config_hash.txt
- `runs/e3_ton/`: predictions.csv, metrics.json, cost.json, config_hash.txt

### Verification
- `scripts/verify_stage_6.py` output log

---

**Last Updated**: [TO BE FILLED]  
**Phase 6 Status**: [TO BE FILLED: COMPLETE / INCOMPLETE]
