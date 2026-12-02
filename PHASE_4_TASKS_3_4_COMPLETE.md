# Phase 4 Tasks #3 & #4 Complete: MA-IDS Build Loop

**Date:** 2024-11-24  
**Tasks:** Implement Phase 1 build loop + rolling F1 logging

## Implementation Summary

Successfully implemented the MA-IDS build loop with Experience Library construction and real-time learning curve tracking.

### Files Created/Modified

1. **src/pipeline.py** (NEW)
   - `MAIDSPipeline` class with build/test methods
   - Build loop: retrieve → classify → analyze → add to library
   - Rolling F1 calculation every 50 flows
   - Build log tracking per-flow predictions and retrievals
   
2. **scripts/run_e1_build.py** (NEW)
   - Command-line interface for E1 build
   - Supports both datasets (bot/ton)
   - Configurable τ, limit, rolling window
   - Cost tracking and summary

### Test Run (10 flows, BoT-IoT)

```
Configuration:
- Dataset: BoT-IoT
- Tau: 0.7
- Rolling window: 500
- Error Analysis Agent: Enabled

Results:
- Total flows: 10
- Errors: 6 (60.0%)
- Library size: 6 entries
- Final accuracy: 40.0%
- Final macro F1: 43.75%

Per-class F1:
- Benign: 100%
- DDoS: 0%
- DoS: 0%
- Reconnaissance: 75%

Retrieval stats:
- Retrievals: 9/10 flows had library search
- Injections: 9/10 flows had rule injected (cosine >= 0.7)
- Mean cosine: 0.992 (very high similarity)

Performance:
- Mean latency: 4.49s per flow
- Cost: $0.57 for 10 flows (~$57 per 1000 flows)

✓ Library saved with 6 error correction rules
✓ Build log saved with per-flow details
✓ Rolling F1 curve ready (empty for < 500 flows)
```

## Pipeline Architecture

### Build Loop Flow

```
For each flow in build split:
  1. Query library for top-1 similar error
  2. If library.size() > 0 AND cosine >= τ:
       Inject retrieved rule into classification prompt
  3. Call LLM for classification
  4. If prediction != true_label (ERROR):
       a. Call Error Analysis Agent
       b. Add flow + rule to Experience Library
  5. Every 50 flows: compute rolling-window F1
  6. Log: flow_id, prediction, retrieval, injection, latency
```

### Key Design Decisions

1. **Immediate library update:** Rules added to library as soon as error is detected (no batch processing)

2. **Rule injection threshold:** Only inject rule if cosine >= τ (default 0.7)

3. **Rolling F1 window:** 500 flows (as per Phase 4 spec)

4. **Error handling:** If Error Analysis Agent fails, we still log the error but don't add entry to library

5. **Flow representation:** JSON text format for embeddings (MiniLM processes text)

## Output Files

```
runs/library_e1_{bot,ton}/
├── library/
│   ├── entries.json          # Stored rules and metadata
│   ├── index.faiss          # FAISS similarity index
│   └── metadata.json        # Library configuration
├── build_log.csv            # Per-flow predictions
├── build_stats.json         # Summary statistics
└── rolling_f1_curve.csv     # F1 over time (every 50 flows)
```

## Next Steps

**Task #5: Tune τ on validation** (CRITICAL)
- Grid search τ ∈ {0.5, 0.6, 0.7, 0.8, 0.9} on 300 validation flows
- Freeze best τ in `configs/e1.yaml`
- This determines when to trust retrieved rules

**Task #6: Run Phase 2 test**
- Test frozen library on test split
- Disable Error Analysis Agent (Phase 2 = frozen library)
- Compare E1 vs E0 (zero-shot baseline)

**Task #7: IP ablation**
- Rebuild E1 without IP features
- Retest to confirm IP leakage decision

**Task #8: Feature set decision**
- Based on E0b + E1 results
- Document in `configs/feature_set.yaml`
- FROZEN for E1s-E7

## Cost Estimates

Based on test run (10 flows, $0.57):

**Full build (1000 flows per dataset):**
- Classification: 1000 calls × ~$0.04 = ~$40
- Error analysis: ~400 errors × ~$0.04 = ~$16
- **Total per dataset: ~$56**

**BoT + ToN full build: ~$112**

**τ tuning (300 val flows, 5 values):**
- 300 × 5 = 1500 flow classifications
- **Total: ~$60**

**E1 Build + Tuning estimate: ~$172**

(Note: Actual may be lower due to caching and shorter prompts on later flows)

## Code Quality

✓ Type hints for all functions  
✓ Comprehensive docstrings  
✓ Progress bars for long operations  
✓ Detailed logging and cost tracking  
✓ Modular design (easy to extend for E1s, E2, E3...)  

## Known Issues / Future Work

1. **High LLM call count:** Need to verify cache is working correctly (1130 calls for 10 flows seems high, but might be cumulative across all today's runs)

2. **Rolling F1 not calculated:** Only computed when len(predictions) >= rolling_window (500), so our 10-flow test didn't trigger it

3. **Error Analysis Agent fallback:** Currently we skip library entry if rule generation fails; might want to add a default rule instead

4. **Latency:** 4.5s per flow is acceptable for research but would need optimization for production

## Success Criteria Met

✅ Build loop streams flows in order  
✅ Retrieval working (9/10 flows retrieved)  
✅ Rule injection working (cosine-based threshold)  
✅ Error Analysis Agent generating rules (6/6 errors)  
✅ Library growing during build  
✅ Rolling F1 tracking implemented  
✅ Build log captures all details  
✅ Cost tracking functional  

**Ready for Task #5: τ tuning on validation data**
