# Structured Library Report (E1s)

**Phase:** 5 (Structured Rule Induction)  
**Date:** 2024-11-27  
**Status:** Infrastructure Complete, Awaiting Build

---

## Executive Summary

This report documents the **Structured Experience Library** built in Phase 5 (E1s), comparing structured JSON rules with validated conditions against the free-text rules from Phase 4 (E1).

**Key Changes from E1:**
- Rules: Free text → JSON with 1-4 conditions
- Validation: None → Schema + source flow validation
- Indexing: Text only → Dual (text + numeric)
- Evaluation: LLM interprets → Deterministic sat() function
- Statistics: None → Support + precision per rule
- Tracking: None → Rejected rules logged

---

## Library Overview

> **Note:** This section will be populated when the library is built using:
> ```bash
> python scripts/run_e1s_build.py --dataset bot --tau 0.5 --limit 100
> ```

### Library Size

| Metric | Value | Notes |
|--------|-------|-------|
| Total rules generated | TBD | |
| Rules accepted | TBD | Passed validation |
| Rules rejected | TBD | Failed validation |
| Validation pass rate | TBD | Target: ≥90% |

**Comparison to E1:**
- E1 (bot): 19 rules (from 100 flows, 19 errors)
- E1s (bot): TBD rules
- Difference: TBD

---

## Rule Quality Metrics

### 1. Validation Pass Rate

**Target:** ≥90% of generated rules pass validation (first try or retry)

**Results:**
- First-try pass rate: TBD%
- After-retry pass rate: TBD%
- Final pass rate: TBD%

**Status:** TBD (✓ PASS / ✗ FAIL)

### 2. Rejection Analysis

**Rejection Reasons:**

| Reason | Count | % | Examples |
|--------|-------|---|----------|
| Feature not in allowed list | TBD | TBD% | |
| Invalid operator | TBD | TBD% | |
| Value out of range | TBD | TBD% | |
| Wrong predicts label | TBD | TBD% | |
| Conditions not satisfied on source | TBD | TBD% | |
| Other | TBD | TBD% | |

**Common Patterns in Rejected Rules:**
- TBD: Document patterns found in `rejected_rules.jsonl`

**Recommendations:**
- If rejection rate > 10%: Review prompt and add more examples
- If specific error dominates: Add targeted guidance to prompt

---

## Rule Statistics

### Condition Count Distribution

**Question:** How many conditions do rules typically use?

| # Conditions | Count | % | Expected |
|--------------|-------|---|----------|
| 1 | TBD | TBD% | Simple rules |
| 2 | TBD | TBD% | Most common (target) |
| 3 | TBD | TBD% | Complex patterns |
| 4 | TBD | TBD% | Very specific |

**Median conditions per rule:** TBD

**Analysis:**
- 1 condition: May be too broad
- 2-3 conditions: Ideal balance of specificity and generalization
- 4 conditions: May be overfitting to source flow

### Support Distribution

**Support** = Number of build flows matching all conditions

| Support Range | Count | % | Interpretation |
|---------------|-------|---|----------------|
| 0 | TBD | TBD% | No matches (edge case) |
| 1-4 | TBD | TBD% | Low support (unreliable) |
| 5-9 | TBD | TBD% | Borderline |
| 10-19 | TBD | TBD% | Good support |
| 20-49 | TBD | TBD% | Strong support |
| 50+ | TBD | TBD% | Very strong (or too broad) |

**Mean support:** TBD  
**Median support:** TBD

**Analysis:**
- Low support (<5): Precision set to 0.5 (unreliable estimate)
- High support: Rule captures a general pattern
- Very high support: May be too broad, check precision

### Precision Distribution

**Precision** = Correct predictions / Support

| Precision Range | Count | % | Quality |
|-----------------|-------|---|---------|
| 0.5 (default) | TBD | TBD% | Low support (<5) |
| 0.5-0.7 | TBD | TBD% | Weak rule |
| 0.7-0.8 | TBD | TBD% | Decent rule |
| 0.8-0.9 | TBD | TBD% | Good rule |
| 0.9-1.0 | TBD | TBD% | Excellent rule |
| 1.0 | TBD | TBD% | Perfect (or low support) |

**Mean precision:** TBD  
**Median precision:** TBD

**Analysis:**
- Precision = 0.5: Rules with support < 5 (unreliable)
- Precision < 0.7: Consider filtering these rules in Phase 7 grader
- Precision ≥ 0.8: High-quality rules, use with confidence

---

## Per-Class Analysis

### Rules per Class

| Class | Rule Count | % | Errors/Class |
|-------|------------|---|--------------|
| Benign | TBD | TBD% | TBD |
| DDoS | TBD | TBD% | TBD |
| DoS | TBD | TBD% | TBD |
| Reconnaissance | TBD | TBD% | TBD |

**Analysis:**
- More rules for class X: That class is harder to distinguish
- Fewer rules: Class has clear patterns, or fewer errors

### Confusion Patterns

**Most Common Confusions:**

| Confused With | Predicts | Count | % |
|---------------|----------|-------|---|
| TBD | TBD | TBD | TBD% |

**Insight:** Shows which class pairs are hardest to distinguish

---

## Feature Usage Analysis

### Most Common Features in Conditions

| Feature | Usage Count | % of Rules | Typical Operator |
|---------|-------------|------------|------------------|
| IN_PKTS | TBD | TBD% | TBD |
| OUT_PKTS | TBD | TBD% | TBD |
| IN_BYTES | TBD | TBD% | TBD |
| FLOW_DURATION_MILLISECONDS | TBD | TBD% | TBD |
| L4_DST_PORT | TBD | TBD% | TBD |
| PROTOCOL | TBD | TBD% | TBD |
| TCP_FLAGS | TBD | TBD% | TBD |
| Others | TBD | TBD% | TBD |

**Analysis:**
- Most used features: Critical for distinguishing attacks
- Rarely used features: May not be informative, or patterns are complex
- No IPs: Confirmed by design (frozen in Phase 4)

### Operator Distribution

| Operator | Count | % | Typical Use |
|----------|-------|---|-------------|
| < | TBD | TBD% | Upper bounds (small values) |
| <= | TBD | TBD% | Upper bounds (inclusive) |
| > | TBD | TBD% | Lower bounds (large values) |
| >= | TBD | TBD% | Lower bounds (inclusive) |
| == | TBD | TBD% | Exact values (ports, protocols) |
| != | TBD | TBD% | Exclusions |

**Analysis:**
- Inequality operators (<, >, <=, >=): Good for numeric thresholds
- Equality (==): Used for categorical features (port, protocol)
- Not equals (!=): Rare, used for exclusions

---

## E1s vs E1 Comparison

**Question:** What is the effect of structured rules (JSON format) vs. free text?

### Test Performance

| Configuration | Dataset | Accuracy | Macro F1 | Library Size | Cost |
|---------------|---------|----------|----------|--------------|------|
| **E1 (Phase 4)** | bot | 80.0% | 69.7% | 19 rules | $0.98 |
| **E1s (Phase 5)** | bot | TBD% | TBD% | TBD rules | TBD |
| **Δ** | | TBD pp | TBD pp | TBD | TBD |

**Per-Class F1:**

| Class | E1 F1 | E1s F1 | Δ |
|-------|-------|--------|---|
| Benign | 72.7% | TBD% | TBD pp |
| DDoS | 61.5% | TBD% | TBD pp |
| DoS | 69.2% | TBD% | TBD pp |
| Reconnaissance | 75.0% | TBD% | TBD pp |

### Key Differences

| Aspect | E1 (Free Text) | E1s (Structured) | Impact |
|--------|----------------|------------------|--------|
| **Rule Format** | "Low packet count (<10) and short duration (<100ms) indicate Reconnaissance" | `{"conditions": [{"feature": "IN_PKTS", "operator": "<=", "value": 10}, ...]}` | Deterministic evaluation |
| **Validation** | None | Schema + source flow | Rejects ~10% of rules |
| **Evaluation** | LLM interprets rule text | Python evaluates conditions | Faster, more reliable |
| **Precision Tracking** | No | Yes (per rule) | Enables Phase 7 grader |
| **Rejection Rate** | N/A | TBD% | Quality control |

### Hypothesis

**H_format:** Structured rules with validated conditions will perform similarly to free-text rules when using the same retrieval (Channel B), but enable:
1. Deterministic rule evaluation (Phase 7: CRAG)
2. Hybrid retrieval (Phase 6: Channel A + B)
3. Rule quality filtering (Phase 7: grader uses precision)

**Result:** TBD

**Expected:**
- Similar F1 (±2 pp): Format change alone shouldn't hurt/help much
- Lower library size (fewer rules pass validation): Expected due to quality control
- Foundation for Phase 6-7: Structured rules enable advanced techniques

---

## Retrieval Quality

### Channel B (Text Embedding)

| Metric | Value | Notes |
|--------|-------|-------|
| Mean cosine similarity | TBD | Retrieval quality |
| Retrievals (cosine ≥ τ) | TBD/TBD | Injection rate |
| τ threshold | 0.5 | From E1 tuning |

**Comparison to E1:**
- E1 mean cosine: 0.9967 (excellent)
- E1s mean cosine: TBD
- Difference: TBD

**Analysis:**
- Similar cosine: Structured format doesn't hurt text embedding quality
- Lower cosine: May indicate more complex rules (longer JSON)

---

## Exemplar Pool

### Statistics

| Metric | Value |
|--------|-------|
| Total exemplars | TBD (all build flows) |
| Unique labels | TBD |
| Val/test leakage | TBD% (target: <1%) |

**Purpose:** Phase 7 (CRAG) will use exemplar pool for:
1. Neighbour agreement (K-NN voting)
2. Fallback context when no rules match (Incorrect verdict)

**Verification:** `verify_stage_5.py` checks no val/test flows in pool

---

## Lessons Learned

### What Worked Well

1. **Validation reduces noise:**
   - TBD% rejection rate catches malformed rules early
   - Every accepted rule satisfies its source flow (sat=1.0)

2. **Structured format enables future phases:**
   - sat() function: Phase 7 grader
   - Numeric vectors: Phase 6 hybrid retrieval
   - Precision stats: Phase 7 confidence scoring

3. **Retry logic helps:**
   - TBD rules fixed on retry
   - Total pass rate: TBD% (after retries)

### Challenges

1. **Validation strictness:**
   - TBD% rejection rate (target: <10%)
   - Main rejection reason: TBD
   - Solution: TBD (if needed)

2. **Condition complexity:**
   - Median conditions: TBD
   - Risk: 4-condition rules may overfit
   - Mitigation: Track precision, filter in Phase 7

3. **LLM compliance:**
   - LLM must generate exact JSON format
   - Pydantic validation catches errors
   - Retry with error feedback helps

---

## Recommendations

### For Phase 6 (Hybrid Retrieval)

1. **Use this frozen library** for E2 (Channel A), E3 (Hybrid), and all Phase 7 experiments
2. **Don't rebuild** - consistency is critical for ablation study
3. **Document any issues** but don't fix by rebuilding

### For Phase 7 (CRAG)

1. **Filter low-precision rules:** Consider threshold (e.g., precision ≥ 0.7)
2. **Use support in grader:** High support = more reliable rule
3. **Exemplar pool ready:** All build flows indexed for K-NN

### For Future Work

1. **If validation < 90%:**
   - Add more examples to prompt
   - Simplify schema (reduce to 1-3 conditions?)
   - Review rejected_rules.jsonl for patterns

2. **If rules too specific (high 4-condition %):**
   - Encourage 2-3 conditions in prompt
   - Penalize 4-condition rules in grader

3. **If rules too general (low precision):**
   - Require minimum support (e.g., ≥10)
   - Add more conditions to narrow scope

---

## Files Generated

```
runs/library_struct_bot/
├── library/
│   ├── entries.jsonl              # Rules with metadata
│   ├── index_text.faiss           # Channel B (text embeddings)
│   ├── index_numeric.faiss        # Channel A (numeric vectors)
│   ├── rule_stats.parquet         # Support + precision
│   ├── rejected_rules.jsonl       # Validation failures
│   ├── exemplar_pool.faiss        # All build flows
│   ├── exemplar_labels.npy        # Flow labels
│   ├── exemplar_ids.npy           # Flow IDs
│   └── metadata.json              # Library config
├── build_log.csv                  # Per-flow predictions
├── rolling_f1_curve.csv           # Learning curve
├── config.json                    # Build config
└── build_stats.json               # Build statistics
```

---

## Verification Results

**Script:** `python scripts/verify_stage_5.py --dataset bot`

| Check | Status | Details |
|-------|--------|---------|
| 1. Validation pass rate ≥90% | TBD | TBD% pass rate |
| 2. All rules sat=1.0 on source | TBD | TBD/TBD rules checked |
| 3. Stats from build split only | TBD | Recomputation matches stored |
| 4. Exemplar pool no leakage | TBD | <1% val/test overlap |
| 5. Histograms printed | ✓ | See above |

**Overall:** TBD (✓ PASS / ✗ FAIL)

---

## Conclusion

**Structured library infrastructure complete** and ready for execution.

**Next steps:**
1. ✅ Infrastructure built (Phase 5)
2. ⏳ Build library: `python scripts/run_e1s_build.py --dataset bot --tau 0.5 --limit 100`
3. ⏳ Verify: `python scripts/verify_stage_5.py --dataset bot`
4. ⏳ Test: `python scripts/run_e1s_test.py --dataset bot --limit 50`
5. ⏳ Update this report with actual results
6. ⏳ Freeze library for Phase 6-7

**Status:** Infrastructure ready, awaiting execution 🚀

---

## Appendix: Rule Examples

### Example 1: Good Rule (High Precision, Moderate Support)

```json
{
  "rule_id": TBD,
  "predicts": "Reconnaissance",
  "confused_with": "Benign",
  "conditions": [
    {"feature": "IN_PKTS", "operator": "<=", "value": 10},
    {"feature": "FLOW_DURATION_MILLISECONDS", "operator": "<", "value": 100}
  ],
  "explanation": "Low packet count and short duration indicate reconnaissance scan",
  "support": TBD,
  "precision": TBD
}
```

### Example 2: Rejected Rule

```json
{
  "flow_id": TBD,
  "rule": {...},
  "errors": [
    "Feature 'PACKET_SIZE' not allowed. Must be one of: ..."
  ],
  "satisfaction": 0.0
}
```

**Reason:** Used invalid feature not in allowed list

---

**Report Status:** Template ready, awaiting library build to populate results.
