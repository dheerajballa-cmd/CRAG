# CRAG-MAIDS Setup Guide

Quick start guide for setting up the CRAG-MAIDS development environment.

## Prerequisites

- Python 3.11 or higher
- Git
- OpenAI API key (for LLM calls)
- ~10 GB disk space (for datasets)

## Installation

### 1. Clone Repository

```bash
git clone https://github.com/<your-username>/crag-maids.git
cd crag-maids
```

### 2. Create Virtual Environment

**Windows (PowerShell)**:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS/Linux**:
```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

This installs all pinned dependencies (~2-3 minutes).

### 4. Configure API Key

```bash
# Copy template
copy .env.template .env  # Windows
# OR
cp .env.template .env     # macOS/Linux
```

Edit `.env` and add your OpenAI API key:

```bash
OPENAI_API_KEY=sk-your-actual-key-here
```

**Important**: Never commit `.env` to version control!

### 5. Verify Installation

```bash
# Check Phase 0 setup
python scripts/verify_phase_0.py
```

Expected output: `✓ ALL CHECKS PASSED`

### 6. Run Smoke Test (Optional)

Verify LLM client with a live API call:

```bash
python tests/smoke_test_llm.py
```

This makes two API calls (second hits cache) and verifies:
- API connectivity
- Response caching
- JSON mode
- Cost logging

**Cost**: < $0.01

### 7. Run Unit Tests (Optional)

```bash
pytest tests/ -v
```

## Project Structure

```
crag-maids/
├── .env                 # API key (create from .env.template)
├── .gitignore           # Excludes .env and data/raw/
├── requirements.txt     # Pinned dependencies
├── README.md            # Project overview
├── SETUP.md            # This file
├── PHASE_0_COMPLETE.md  # Phase 0 summary
│
├── configs/             # Experiment configurations (E0-E7)
├── data/
│   ├── raw/            # Downloaded datasets (git-ignored)
│   ├── splits/         # Build/val/test splits
│   └── processed/      # Processed features
├── src/                # Core implementation
│   ├── llm.py          # LLM client (Phase 0 ✓)
│   ├── data.py         # Data loading and sampling (Phase 1)
│   ├── features.py     # Feature extraction (Phase 1)
│   ├── baselines.py    # Classical ML (Phase 2)
│   ├── prompts.py      # LLM prompts (Phase 3)
│   ├── library.py      # Experience library (Phase 4)
│   ├── rules.py        # Structured rules (Phase 5)
│   ├── retrieval.py    # Hybrid retrieval (Phase 6)
│   ├── grader.py       # CRAG evaluator (Phase 7)
│   ├── pipeline.py     # Build & test loops (Phase 4)
│   └── evaluate.py     # Metrics & statistics (Phase 9)
│
├── scripts/            # Entry point scripts
│   ├── verify_phase_0.py         # Phase 0 checkpoint ✓
│   ├── download_data.py          # Phase 1
│   ├── make_splits.py            # Phase 1
│   ├── run_baselines.py          # Phase 2
│   ├── build_library.py          # Phase 4
│   ├── run_experiment.py         # Phases 6-8
│   └── evaluate.py               # Phase 9
│
├── runs/               # Experiment outputs (git-ignored)
│   ├── llm_cache.db   # LLM response cache
│   ├── cost_log.csv   # Token usage log
│   └── <experiment>/  # Per-run artifacts
│
├── notebooks/          # Analysis notebooks
└── tests/              # Unit and integration tests
    ├── test_llm.py    # LLM client tests ✓
    └── smoke_test_llm.py  # End-to-end test ✓
```

## Workflow

### Phase 0: Setup (Complete ✓)

```bash
python scripts/verify_phase_0.py
```

### Phase 1: Data Preparation (Next)

```bash
# Download datasets
python scripts/download_data.py

# Create splits
python scripts/make_splits.py --dataset bot
python scripts/make_splits.py --dataset ton

# Verify
python scripts/verify_stage_1.py
```

### Phase 2: Baselines

```bash
# Classical ML baselines
python scripts/run_baselines.py --dataset bot
python scripts/run_baselines.py --dataset ton

# Zero-shot LLM
python scripts/run_zeroshot.py --dataset bot
```

### Phase 4: Build Library

```bash
# MA-IDS reimplementation (E1)
python scripts/build_library.py --config configs/e1.yaml

# Structured library (E1s)
python scripts/build_library.py --config configs/e1s.yaml
```

### Phase 6-8: CRAG Experiments

```bash
# Run any configuration
python scripts/run_experiment.py --config configs/e5.yaml --dataset bot
```

### Phase 9: Evaluation

```bash
# Aggregate results
python scripts/evaluate.py --runs runs/
```

## Cost Management

### Expected Costs (Full Ladder)

| Item | Calls | Cost (gpt-6-luna) |
|------|-------|-------------------|
| Zero-shot baseline | ~4,000 | ~$2 |
| Library builds (2 datasets) | ~20,000 | ~$10 |
| CRAG experiments (E2-E7) | ~73,000 | ~$11 |
| **Total** | **~97,000** | **~$23** |

Costs are **halved** when using Batch API for test runs.

### Monitoring Spending

```bash
# View cost log
cat runs/cost_log.csv

# Analyze costs by experiment
python scripts/analyze_costs.py
```

### Set Spending Limits

**Recommended**: Set a $50-100 monthly limit in your OpenAI dashboard before starting experiments.

## Troubleshooting

### Import Errors

```bash
# Ensure virtual environment is activated
# Windows
.\.venv\Scripts\Activate.ps1

# macOS/Linux
source .venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt
```

### API Key Issues

```bash
# Check .env exists
ls .env  # Should exist

# Check key is set
python -c "import os; from dotenv import load_dotenv; load_dotenv(); print('Key found' if os.getenv('OPENAI_API_KEY') else 'Key missing')"
```

### Cache Database Locked

```bash
# SQLite lock (rare)
# Option 1: Close all Python processes
# Option 2: Delete cache (safe, just slower)
rm runs/llm_cache.db
```

### Tests Failing

```bash
# Run with verbose output
pytest tests/ -v -s

# Run specific test
pytest tests/test_llm.py::test_cache_key_computation -v
```

## Development

### Adding New Tests

```bash
# Create test file
# tests/test_<module>.py

# Import module
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.<module> import ...
```

### Running Linters

```bash
# Install dev dependencies
pip install black flake8 mypy

# Format code
black src/ tests/ scripts/

# Check style
flake8 src/ tests/ scripts/

# Type check
mypy src/ --ignore-missing-imports
```

### Git Workflow

```bash
# Never commit these
# (already in .gitignore)
# - .env
# - data/raw/
# - runs/*.db
# - runs/*.csv (except manifests)
# - *.joblib, *.faiss

# Always commit
# - Code (src/, scripts/, tests/)
# - Config (configs/)
# - Documentation (*.md)
# - requirements.txt
```

## Support

- **Issues**: Open an issue on GitHub
- **Documentation**: See README.md and docs in each directory
- **Paper**: [MA-IDS (arXiv:2604.05458)](https://arxiv.org/abs/2604.05458)

---

**Next**: After setup is verified, proceed to Phase 1 in `tasks (2).md`
