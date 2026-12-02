# Cost Log Schema

The `runs/cost_log.csv` file tracks every LLM API call made during the CRAG-MAIDS experiments.

## Format

```csv
timestamp,model,cache_hit,input_tokens,output_tokens,input_cost_usd,output_cost_usd,total_cost_usd
2026-11-30 10:23:45,gpt-6-luna,False,1234,567,0.000123,0.000284,0.000407
2026-11-30 10:23:50,gpt-6-luna,True,0,0,0.000000,0.000000,0.000000
```

## Columns

| Column | Type | Description |
|--------|------|-------------|
| `timestamp` | ISO 8601 | Local time when call completed |
| `model` | string | OpenAI model identifier (e.g., `gpt-6-luna`) |
| `cache_hit` | boolean | `True` if response came from cache, `False` for API call |
| `input_tokens` | integer | Prompt tokens (0 for cache hits) |
| `output_tokens` | integer | Completion tokens (0 for cache hits) |
| `input_cost_usd` | float | Cost of input tokens in USD |
| `output_cost_usd` | float | Cost of output tokens in USD |
| `total_cost_usd` | float | Sum of input and output costs |

## Pricing (as of model deployment)

| Model | Input (per 1M tokens) | Output (per 1M tokens) |
|-------|----------------------|------------------------|
| gpt-6-luna | $0.10 | $0.50 |
| gpt-4o | $2.50 | $10.00 |
| gpt-4o-mini | $0.15 | $0.60 |

Batch API calls receive 50% discount on these prices.

## Cache Hit Behavior

When `cache_hit=True`:
- No API call was made
- `input_tokens=0`, `output_tokens=0`
- All cost fields are `0.000000`
- Response was retrieved from `runs/llm_cache.db`

This ensures accurate cost tracking: total USD = sum of `total_cost_usd` column.

## Usage Examples

### Total Spending

```bash
# PowerShell
Get-Content runs/cost_log.csv | Select-Object -Skip 1 | ForEach-Object { ($_ -split ',')[7] } | Measure-Object -Sum

# Python
import pandas as pd
log = pd.read_csv('runs/cost_log.csv')
print(f"Total: ${log['total_cost_usd'].sum():.2f}")
```

### Cache Hit Rate

```python
import pandas as pd
log = pd.read_csv('runs/cost_log.csv')
hit_rate = log['cache_hit'].mean()
print(f"Cache hit rate: {hit_rate:.1%}")
```

### Cost by Experiment

Requires augmenting the log with run IDs (Phase 9).

### Tokens per Call

```python
import pandas as pd
log = pd.read_csv('runs/cost_log.csv')
api_calls = log[log['cache_hit'] == False]
print(f"Avg input tokens: {api_calls['input_tokens'].mean():.0f}")
print(f"Avg output tokens: {api_calls['output_tokens'].mean():.0f}")
```

## Notes

- **Append-only**: Never delete or modify historical entries
- **Persistence**: Survives crashes; log is written immediately after each call
- **Timezone**: All timestamps are local time
- **Audit trail**: Can verify costs against OpenAI billing dashboard

## Verification

Phase 0 checkpoint verifies:
1. Log file exists
2. Header matches expected format
3. Entries are parseable
4. Cache hits have zero tokens and cost
