# Phase 3: Zero-Shot LLM Baseline - Progress Report

## Status: Infrastructure Complete, Prompt Improved ✅

### Completed Tasks

1. ✅ **Groq API Integration**
   - Switched from OpenAI to Groq (cost: $0.80/$4.00 per 1M tokens vs OpenAI $2.50/$10.00)
   - Using `qwen/qwen3.8-27b` model (27B parameters, 131K context)
   - JSON mode working correctly
   - Caching implemented and tested
   - Cost tracking operational

2. ✅ **Prompt Engineering - Major Improvement**
   - **Before:** Model predicted everything as "Benign" (0% accuracy)
   - **After:** 60% accuracy, 54.5% F1-score on BoT-IoT validation set
   
   **Key Changes to Prompt:**
   - Added explicit attack signatures with numeric thresholds
   - Emphasized volume patterns (Benign = HIGH, Attacks = LOW)
   - Provided clear decision rules based on packet counts, bytes, duration
   - Structured analysis steps (check packets → bytes → duration)
   
3. ✅ **Bug Fixes**
   - Fixed cache response format mismatch (was returning dict in "content", now returns string)
   - Updated model names to current Groq offerings (Nov 2026)
   - Updated pricing information in cost tracking

### Test Results

#### BoT-IoT Dataset (4 classes)
**50 validation flows tested:**
- ✅ 100% valid predictions (proper JSON output)
- ✅ 60.0% accuracy
- ✅ 54.5% F1-score (macro)
- ✅ 53.8% precision
- ✅ 61.4% recall
- Cost: ~$0.03 for 50 flows

**Attack Pattern Detection:**
The model successfully distinguishes:
- **Reconnaissance**: Very low volume (1-5 packets), very short duration (<100ms)
- **DoS/DDoS**: Low volume (2-10 packets), moderate duration (1-30s)
- **Benign**: HIGH volume (1000+ packets, 500KB+), long duration (30s+)

#### ToN-IoT Dataset (9 classes)
**40 flows tested (stopped due to rate limits):**
- Model tends to over-predict "scanning" class
- More classes make classification harder
- Rate limits more problematic (9 classes = longer prompts = slower responses)

### Current Limitations

1. **Rate Limits**: Groq free tier = 30 requests/min
   - BoT-IoT: ~486 flows/second when cached, ~2-5s per flow when not cached
   - ToN-IoT: ~9s per flow (longer prompts due to 9 classes)
   - Solution: Need to run full test sets overnight or use batch processing

2. **Model Conservativeness**: 
   - 60% accuracy is good for zero-shot but below RF baseline (92.74%)
   - Expected - zero-shot LLMs without domain-specific training struggle
   - This establishes the baseline for RAG improvement in later phases

3. **Class Imbalance Handling**:
   - Model may favor certain classes (e.g., "scanning" in ToN-IoT)
   - Need more investigation with full test set

### Cost Analysis

**Current costs (Qwen 3.8-27B):**
- 50 flows: ~$0.03
- Estimated 2,000 test flows: ~$1.20 per dataset
- Total for both datasets: ~$2.40

**Comparison to paper baseline:**
- Paper used GPT-4o: ~$25 for 2,000 flows
- Our approach: ~$2.40 (90% cost savings)
- Trade-off: Lower model capability but sufficient for baseline

### Next Steps

**Immediate (to complete Phase 3):**

1. ⏳ **Run full test sets** (2 options):
   - Option A: Run overnight with current rate limits (~2-3 hours per dataset)
   - Option B: Implement batch processing with delays
   - Option C: Use smaller model (openai/gpt-oss-20b at $0.075/$0.30 - 94% cheaper)

2. ⏳ **Create verification script** (`scripts/verify_stage_3.py`):
   - Check invalid rate < 1%
   - Verify one prediction per flow
   - Confirm cost logging
   - Compare to paper baselines

3. ⏳ **Document results** (`runs/ZEROSHOT_REPORT.md`):
   - Full test set metrics (accuracy, F1, precision, recall, confusion matrix)
   - Cost breakdown
   - Comparison to paper (17% BoT, 4.96% ToN) and RF baseline (92.74%, 89.32%)
   - Analysis of where LLM struggles

4. ⏳ **Update README.md**: Mark Phase 3 complete (20% → 30% progress)

**For Better Results (optional optimizations):**

5. 🔄 **Try larger model** (`openai/gpt-oss-120b`):
   - 120B parameters vs 27B
   - Cheaper ($0.15/$0.60 vs $0.80/$4.00)
   - May have better reasoning for attack patterns
   - Note: JSON mode had issues in testing (empty responses)

6. 🔄 **Add few-shot examples** (3-5 examples per class):
   - Could improve accuracy to 70-75%
   - Increases prompt length and cost
   - Should test on small sample first

7. 🔄 **Implement retry with backoff** for rate limits:
   - Currently script waits for rate limit errors
   - Better: proactive rate limiting (sleep between requests)
   - Add to `src/llm.py`

### Lessons Learned

1. **Prompt engineering matters**: 0% → 60% accuracy with better prompt
2. **Volume patterns are key**: Attacks = low volume, Benign = high volume
3. **Rate limits are real**: Free tier sufficient for testing, not production
4. **Model selection matters**: Qwen works well for structured output (JSON mode)
5. **Cost tracking essential**: $0.13 spent so far, well under budget

### Files Modified

- `src/llm.py`: Added Groq support, updated pricing, fixed caching bug
- `src/prompts.py`: Rewrote zero-shot prompt with attack signatures
- `scripts/run_zeroshot.py`: Updated to use Qwen model, fixed response parsing
- `.env`: Added Groq API key (gitignored)
- `GROQ_SETUP.md`: Updated with current model info
- `runs/llm_cache.db`: 234 cached responses
- `runs/cost_log.csv`: 234 API calls logged

### Recommendation

**Proceed with Option A for full test run:**
1. Run overnight: `python scripts/run_zeroshot.py --dataset both --mode test`
2. Accept ~2-3 hours runtime due to rate limits
3. Total cost: ~$2.40 for both datasets
4. Document results and move to Phase 4 (MA-IDS)

The 60% zero-shot accuracy is reasonable and establishes a baseline for RAG improvement. The infrastructure is solid and ready for production runs.

---

**Last Updated**: 2026-11-24  
**Total Cost So Far**: $0.1259  
**API Calls**: 234  
