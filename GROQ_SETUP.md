# Using Groq API with CRAG-MAIDS

## Why Groq?

**Groq is recommended over OpenAI for CRAG-MAIDS because:**
- ⚡ **Much faster** (up to 10x faster inference)
- 💰 **Much cheaper** (various models available)
- 🔓 **Open models** (Qwen, GPT-OSS, Llama via enterprise)
- 🎯 **Same API interface** (OpenAI-compatible)

### Cost Comparison (per 1M tokens)

| Model | Provider | Input | Output | Total (avg) |
|-------|----------|-------|--------|-------------|
| **qwen/qwen3.8-27b** | Groq | $0.80 | $4.00 | **~$2.40** |
| openai/gpt-oss-120b | Groq | $0.15 | $0.60 | ~$0.38 |
| gpt-4o | OpenAI | $2.50 | $10.00 | ~$6.25 |
| gpt-6-luna | OpenAI | $0.10 | $0.50 | ~$0.30 |

**For 2,000 test flows (~4M tokens):** Groq costs ~$9.60 (Qwen) or ~$1.52 (GPT-OSS-120B) vs OpenAI ~$25

---

## Setup Instructions

### 1. Get Your Groq API Key

1. Go to [https://console.groq.com](https://console.groq.com)
2. Sign up for free account
3. Navigate to [API Keys](https://console.groq.com/keys)
4. Click "Create API Key"
5. Copy your key (starts with `gsk_...`)

### 2. Configure Environment

```powershell
# Copy the template
copy .env.template .env

# Edit .env and add your key
# GROQ_API_KEY=gsk_your_actual_key_here
```

Or set directly in PowerShell:
```powershell
$env:GROQ_API_KEY = "gsk_your_actual_key_here"
```

### 3. Test the Setup

```powershell
# Test with 5 flows
python scripts/run_zeroshot.py --dataset bot --mode debug --limit 5
```

---

## Available Groq Models (Nov 2026)

### Recommended for CRAG-MAIDS

**qwen/qwen3.8-27b** (default)
- Best available free-tier model
- 27B parameters
- 131K context window
- Supports JSON mode
- Good at structured output

### Alternative Models

**openai/gpt-oss-120b**
- Largest open model (120B parameters)
- Lower cost per token ($0.15/$0.60)
- 131K context window
- Note: JSON mode may have issues (empty responses observed)

**openai/gpt-oss-20b**
- Faster, cheaper alternative (20B parameters)
- Lowest cost option ($0.075/$0.30)
- 131K context window

### Enterprise Models (require paid plan)
- llama-3.1-8b-instant
- llama-3.3-70b-versatile
- Contact Groq sales for access

---

## Usage Examples

### Default (uses Groq qwen/qwen3.8-27b)

```powershell
python scripts/run_zeroshot.py --dataset bot --mode debug --limit 200
```

### Use Different Groq Model

Edit `scripts/run_zeroshot.py` line ~143:
```python
llm_client = LLMClient(
    model="openai/gpt-oss-120b",  # Change this
    provider="groq"
)
```

### Use OpenAI Instead

Edit `scripts/run_zeroshot.py` line ~143:
```python
llm_client = LLMClient(
    model="gpt-4o-mini",
    provider="openai"
)
```

And set `OPENAI_API_KEY` in `.env`

---

## Performance Expectations

Based on Groq's specifications:

**Speed:**
- qwen/qwen3.8-27b: ~450 tokens/second
- openai/gpt-oss-120b: ~500 tokens/second
- openai/gpt-oss-20b: ~1000 tokens/second

**For 2,000 test flows:**
- Estimated time: 10-20 minutes (Groq) vs 60-120 minutes (OpenAI)
- Estimated cost: $2-10 (Groq) vs $15-25 (OpenAI)

---

## Troubleshooting

### "API key not found"
- Ensure `GROQ_API_KEY` is set in `.env` or environment
- Check that `.env` file is in the project root
- Restart your terminal/IDE after setting environment variables

### Rate Limits
Groq free tier limits:
- 30 requests/minute
- 6,000 requests/day

The script includes automatic retry with backoff if you hit limits.

### "Model not found"
Ensure model name is exactly:
- `qwen/qwen3.8-27b` (default, works with JSON mode)
- `openai/gpt-oss-120b` or `openai/gpt-oss-20b`
- Check [Groq Models](https://console.groq.com/docs/models) for available models
- Note: Llama 3.1/3.3 models require enterprise plan as of Nov 2026

---

## Cost Tracking

All API calls are logged to `runs/cost_log.csv`:
```csv
timestamp,model,cache_hit,input_tokens,output_tokens,input_cost_usd,output_cost_usd,total_cost_usd
2026-11-24 14:23:01,llama-3.1-70b-versatile,False,245,89,0.000145,0.000070,0.000215
```

View total cost:
```powershell
python -c "import pandas as pd; df = pd.read_csv('runs/cost_log.csv'); print(f'Total: ${df['total_cost_usd'].sum():.4f}')"
```

---

## FAQ

**Q: Can I use Groq for all phases?**
A: Yes! Groq works for Phase 3 (zero-shot), Phase 4 (MA-IDS), and all CRAG phases.

**Q: Does Groq support JSON mode?**
A: Yes, Groq is OpenAI-compatible and supports `response_format={"type": "json_object"}`.

**Q: Will results differ from the paper?**
A: Yes. The paper used GPT-4o. Qwen 3.8-27B is a different model and will perform differently. This is expected and should be documented.

**Q: Can I use both OpenAI and Groq?**
A: Yes. Set both API keys and change the `provider` parameter as needed.

---

## Ready to Run!

Once your API key is set:

```powershell
# Debug on 200 validation flows
python scripts/run_zeroshot.py --dataset bot --mode debug --limit 200

# Full test run on both datasets
python scripts/run_zeroshot.py --dataset both --mode test
```

Expected output: predictions.csv, metrics.json, cost.json, prompt_template.txt
