# CRAG-MAIDS Live Demo Script
# Run this during your presentation

Write-Host "`n=== CRAG-MAIDS Project Demo ===" -ForegroundColor Cyan
Write-Host "IoT Intrusion Detection with Corrective RAG`n" -ForegroundColor Cyan

# 1. Show Project Structure
Write-Host "`n[1/7] Project Structure" -ForegroundColor Green
Write-Host "--------------------------------------"
tree /F /A d:\CRAG\src | Select-Object -First 20
tree /F /A d:\CRAG\data\splits | Select-Object -First 15

# 2. Show Data Splits
Write-Host "`n[2/7] Data Splits (Class-Balanced)" -ForegroundColor Green
Write-Host "--------------------------------------"
python -c @"
import pandas as pd
bot_test = pd.read_parquet('data/splits/bot_test.parquet')
print(f'Bot Test Split: {len(bot_test)} flows')
print(bot_test['Attack'].value_counts())
print(f'\nColumns: {list(bot_test.columns[:5])}...')
"@

# 3. Show Feature Conversion
Write-Host "`n[3/7] Feature Engineering (Dual Representation)" -ForegroundColor Green
Write-Host "--------------------------------------"
Write-Host "TEXT FORM (Channel B - for LLM and text retrieval):"
python -c @"
from src.data import load_split
from src.features import to_json
import json

df = load_split('bot', 'test')
flow_json = to_json(df.iloc[0])
print(json.dumps(flow_json, indent=2)[:500] + '...')
"@

Write-Host "`nNUMERIC VECTOR (Channel A - for numeric retrieval):"
python -c @"
from src.data import load_split
from src.features import to_vector
import joblib

df = load_split('bot', 'test')
scaler = joblib.load('data/processed/scaler_bot.joblib')
vec = to_vector(df.iloc[0], scaler)
print(f'Vector shape: {vec.shape}')
print(f'First 10 values: {vec[:10]}')
"@

# 4. Show Baseline Results
Write-Host "`n[4/7] Classical ML Baselines (Phase 2)" -ForegroundColor Green
Write-Host "--------------------------------------"
python -c @"
import json
with open('runs/e0a_bot/metrics.json', 'r') as f:
    metrics = json.load(f)
    
print('Model Performance on NF-BoT-IoT:')
print(f"Random Forest: {metrics['rf']['f1_macro_mean']*100:.2f}% F1")
print(f"SVM:           {metrics['svm']['f1_macro_mean']*100:.2f}% F1")
print(f"Naive Bayes:   {metrics['nb']['f1_macro_mean']*100:.2f}% F1")
print(f"AdaBoost:      {metrics['ada']['f1_macro_mean']*100:.2f}% F1")
"@

# 5. Show Structured Rule
Write-Host "`n[5/7] Structured Rule Example" -ForegroundColor Green
Write-Host "--------------------------------------"
if (Test-Path "runs/library_e1s_bot/entries.jsonl") {
    python -c @"
import json
with open('runs/library_e1s_bot/entries.jsonl', 'r') as f:
    rule = json.loads(f.readline())
    print(json.dumps(rule, indent=2))
"@
} else {
    Write-Host "Library not built yet. Example rule structure:" -ForegroundColor Yellow
    Write-Host @"
{
  "predicts": "DoS",
  "confused_with": "DDoS",
  "conditions": [
    {"feature": "IN_PKTS", "op": "<=", "value": 10},
    {"feature": "PROTOCOL", "op": "==", "value": "TCP"}
  ],
  "explanation": "Low packets + TCP = DoS",
  "support": 47,
  "precision": 0.936
}
"@
}

# 6. Run Unit Tests
Write-Host "`n[6/7] Unit Tests (59 tests)" -ForegroundColor Green
Write-Host "--------------------------------------"
pytest tests/ -v --tb=no -q

# 7. Show Cost Tracking
Write-Host "`n[7/7] Cost Tracking" -ForegroundColor Green
Write-Host "--------------------------------------"
if (Test-Path "runs/cost_log.csv") {
    python -c @"
import pandas as pd
df = pd.read_csv('runs/cost_log.csv')
print(f'Total LLM calls: {len(df)}')
print(f'Total tokens: {df['total_tokens'].sum():,}')
print(f'Total cost: \${df['cost_usd'].sum():.2f}')
print('\nRecent calls:')
print(df[['model', 'total_tokens', 'cost_usd']].tail(5))
"@
} else {
    Write-Host "No LLM calls yet. Cost tracking starts with Phase 3." -ForegroundColor Yellow
}

Write-Host "`n=== Demo Complete ===" -ForegroundColor Cyan
Write-Host "`nNext steps:" -ForegroundColor Cyan
Write-Host "  1. Run Phase 3 (zero-shot): python scripts/run_zeroshot.py"
Write-Host "  2. Build E1 library: python scripts/build_library_e1.py"
Write-Host "  3. Full ablation ladder: Phases 4-9"
