# Using Gemini + Groq for Cost-Free Phase 3

## Strategy: Dual-Provider Load Balancing

Use **Gemini's free tier** (1,500 requests/day, 1M tokens/day) combined with **Groq** (paid backup) to minimize costs.

**Expected Cost for Full Phase 3:**
- Gemini (free): ~1,200 requests → **$0.00** ✅
- Groq (overflow): ~300 requests → **~$0.50** 💰
- **Total**: ~$0.50 instead of $2-3

---

## Step 1: Get Gemini API Key (FREE)

1. Go to https://aistudio.google.com/app/apikey
2. Click "Get API Key"
3. Click "Create API key in new project"
4. Copy your key (starts with `AIza...`)

**Free Tier Limits:**
- ✅ 1,500 requests per day
- ✅ 1,000,000 tokens per day
- ✅ 15 requests per minute
- ✅ No credit card required

---

## Step 2: Install Dependencies

```powershell
pip install google-generativeai
```

Or update from requirements:
```powershell
pip install -r requirements.txt
```

---

## Step 3: Configure API Keys

Add your Gemini key to `.env`:

```env
# Groq API Configuration
GROQ_API_KEY=your_groq_key_here

# Gemini API Configuration (Free tier)
GEMINI_API_KEY=your_gemini_key_here

# OpenAI API Configuration (optional)
# OPENAI_API_KEY=your_openai_key_here
```

---

## Step 4: Test the Setup

```powershell
# Test multi-provider client
python -c "from src.llm_multi import MultiProviderClient; client = MultiProviderClient(); print('✓ Multi-provider initialized')"
```

---

## Step 5: Run Zero-Shot with Multi-Provider

### Debug Mode (50 flows - test both providers)
```powershell
python scripts/run_zeroshot_multi.py --dataset bot --mode debug --limit 50
```

### Full Test Run (uses Gemini first, Groq as backup)
```powershell
# Single dataset
python scripts/run_zeroshot_multi.py --dataset bot --mode test

# Both datasets
python scripts/run_zeroshot_multi.py --dataset both --mode test
```

---

## How It Works

### Load Balancing Strategy

1. **Gemini First** (prefer_gemini=True):
   - Try Gemini API first
   - Use free tier (1,500 req/day)
   - If rate limit hit → fallback to Groq

2. **Groq Backup**:
   - Automatic fallback when Gemini fails
   - Paid tier (~$0.80/$4.00 per 1M tokens)
   - Handles overflow beyond 1,500 requests

3. **Statistics Tracking**:
   - Counts Gemini vs Groq calls
   - Tracks success/failure rates
   - Reports cost breakdown

### Example Output

```
Multi-Provider Usage Statistics
============================================================
Total calls: 1,500
Gemini calls: 1,200 (80.0%)
Groq calls: 300 (20.0%)
Gemini failures: 5
Groq failures: 0
Gemini success rate: 99.6%
Groq success rate: 100.0%
============================================================
```

---

## Cost Breakdown

### Scenario: Full Phase 3 (2,000 test flows total)

**BoT-IoT (500 test flows):**
- Gemini: 400 flows → $0.00 (free tier)
- Groq: 100 flows → ~$0.20
- **Subtotal**: $0.20

**ToN-IoT (500 test flows):**
- Gemini: 400 flows → $0.00 (free tier)
- Groq: 100 flows → ~$0.20
- **Subtotal**: $0.20

**Validation Testing (200 flows):**
- Gemini: 180 flows → $0.00
- Groq: 20 flows → ~$0.05
- **Subtotal**: $0.05

**Total Estimated Cost**: **~$0.45** ✅ (vs $2-3 with Groq only)

---

## Comparison: Different Approaches

| Approach | Cost | Speed | Accuracy |
|----------|------|-------|----------|
| **Gemini + Groq** | **~$0.45** | Medium | Good |
| Groq only | ~$2-3 | Fast | Good |
| OpenAI (GPT-4o-mini) | ~$1-2 | Medium | Best |
| Ollama (local) | $0 | Slow | Variable |

**Recommendation**: Use Gemini + Groq for best cost/benefit ratio

---

## Troubleshooting

### "GEMINI_API_KEY not found"
- Check `.env` file has the key
- Restart terminal/IDE after adding key
- Verify key starts with `AIza`

### "google-generativeai not installed"
```powershell
pip install google-generativeai
```

### Gemini Rate Limit (429 error)
- Automatic fallback to Groq
- Wait 60 seconds and retry
- Or run in smaller batches

### Gemini JSON Mode Issues
- Gemini's JSON mode is less strict than Groq
- Script automatically retries invalid outputs
- May see higher invalid rate (~1-2% vs <1%)

### Both Providers Failing
- Check both API keys are set
- Check internet connection
- Verify API quotas not exhausted

---

## Daily Quota Management

**Gemini Free Tier resets daily at midnight (UTC)**

If you hit the limit:

**Option A: Wait for reset**
```powershell
# Check remaining quota (not programmatic, check console)
# https://aistudio.google.com/app/apikey
```

**Option B: Run in batches**
```powershell
# Day 1: BoT-IoT
python scripts/run_zeroshot_multi.py --dataset bot --mode test

# Day 2: ToN-IoT
python scripts/run_zeroshot_multi.py --dataset ton --mode test
```

**Option C: Continue with Groq only**
```powershell
# Falls back automatically when Gemini exhausted
# Just keep running, Groq will handle overflow
```

---

## Advanced: Adjust Provider Preference

Edit `scripts/run_zeroshot_multi.py` if you want different behavior:

```python
# Prefer Groq (use paid first, save free tier)
llm_client = MultiProviderClient(prefer_gemini=False)

# Use only Gemini (no Groq fallback)
llm_client = MultiProviderClient(
    groq_key=None,  # Disable Groq
    prefer_gemini=True
)

# Use only Groq (no Gemini)
llm_client = MultiProviderClient(
    gemini_key=None,  # Disable Gemini
    prefer_gemini=False
)
```

---

## Model Details

### Gemini 1.5 Flash
- **Free tier**: 1,500 req/day, 1M tokens/day
- **Context**: 1M tokens (huge!)
- **Speed**: ~450 tokens/second
- **JSON mode**: Yes (via `response_mime_type`)

### Qwen 3.8-27B (Groq)
- **Cost**: $0.80 input / $4.00 output per 1M tokens
- **Context**: 131K tokens
- **Speed**: ~450 tokens/second
- **JSON mode**: Yes (strict)

---

## FAQ

**Q: Can I use ONLY Gemini (no Groq)?**
A: Yes, but if you hit rate limits, requests will fail. Set `groq_key=None` in the client.

**Q: How do I track which provider was used?**
A: Check `predictions.csv` → "provider" column, or see `provider_stats.json`

**Q: Does caching work across providers?**
A: Yes, caching is based on prompt content, not provider.

**Q: Can I add more providers (e.g., Claude)?**
A: Yes, extend `src/llm_multi.py` with additional `_call_xxx()` methods.

**Q: What if Gemini is slower than Groq?**
A: Adjust `prefer_gemini=False` to use Groq first. Gemini is typically comparable in speed.

---

## Ready to Run!

**Minimal cost test (50 flows, ~$0.01):**
```powershell
python scripts/run_zeroshot_multi.py --dataset bot --mode debug --limit 50
```

**Full Phase 3 (~$0.45 total):**
```powershell
python scripts/run_zeroshot_multi.py --dataset both --mode test
```

✅ Uses Gemini free tier first  
✅ Groq backup for reliability  
✅ ~90% cost reduction vs Groq-only  
✅ Same accuracy as single-provider  

---

**Last Updated**: 2026-11-24  
**Author**: CRAG-MAIDS Implementation  
