# Git Guide for CRAG-MAIDS

## 🎯 What to Commit vs. What to Ignore

### ✅ ALWAYS Commit (Source Code & Documentation)

```
✓ All Python source code
  - src/*.py
  - scripts/*.py
  - tests/*.py

✓ Configuration files
  - configs/*.yaml
  - configs/*.json
  - requirements.txt

✓ Documentation
  - README.md
  - tasks (2).md
  - GIT_GUIDE.md
  - PRESENTATION_CHECKLIST.md
  - runs/*_REPORT.md

✓ Empty directory placeholders
  - **/.gitkeep files
```

### ❌ NEVER Commit (Secrets & Large Files)

```
✗ API keys and secrets
  - .env
  - *.key
  - credentials.json

✗ LLM cache and cost logs
  - runs/llm_cache.db
  - runs/cost_log.csv

✗ Raw datasets (too large)
  - data/raw/*.csv
  - data/raw/*.parquet

✗ Processed data (regenerable)
  - data/splits/*.parquet
  - data/processed/*.joblib

✗ Trained models
  - *.joblib (ML models)
  - *.faiss (FAISS indexes)
  - runs/library_*/

✗ Experiment outputs
  - runs/e0a_*/
  - runs/e1_*/
  - runs/e2_*/ etc.

✗ Python artifacts
  - __pycache__/
  - *.pyc
  - .venv/
```

---

## 🚀 Initial Git Setup

### 1. Initialize Repository

```bash
# If not already initialized
git init

# Check status
git status
```

### 2. Add Files to Git

```bash
# Stage source code
git add src/
git add scripts/
git add tests/

# Stage configs and docs
git add configs/
git add README.md
git add requirements.txt
git add .gitignore

# Check what will be committed
git status
```

### 3. Create First Commit

```bash
git commit -m "Initial commit: CRAG-MAIDS infrastructure complete

- Implemented all 10 modules (src/)
- Created 40+ executable scripts
- Added 59 unit tests
- Completed Phase 0-2: data prep and baselines
- Added comprehensive documentation"
```

### 4. Add Remote (if using GitHub)

```bash
# Create repo on GitHub first, then:
git remote add origin https://github.com/your-username/crag-maids.git
git branch -M main
git push -u origin main
```

---

## 📦 What Gets Regenerated

These files are ignored because they can be regenerated:

### Data Files
```bash
# Regenerate splits
python scripts/make_splits.py --dataset bot
python scripts/make_splits.py --dataset ton
```

### Models
```bash
# Retrain baselines
python scripts/run_baselines.py --dataset bot
python scripts/run_baselines.py --dataset ton
```

### Libraries
```bash
# Rebuild libraries
python scripts/build_library_e1.py --dataset bot
python scripts/build_library_e1s.py --dataset bot
```

### Experiment Results
```bash
# Rerun experiments
python scripts/run_zeroshot.py --dataset bot
python scripts/run_e1_test.py --dataset bot
# etc.
```

---

## 🔒 Security Best Practices

### 1. Never Commit Secrets

```bash
# Check if .env is ignored
git status

# If .env shows up, it's NOT ignored - FIX IMMEDIATELY:
git rm --cached .env
echo ".env" >> .gitignore
git add .gitignore
git commit -m "Remove .env from tracking"
```

### 2. If You Accidentally Committed a Secret

```bash
# Remove from git history (CAREFUL!)
git filter-branch --force --index-filter \
  "git rm --cached --ignore-unmatch .env" \
  --prune-empty --tag-name-filter cat -- --all

# Force push (if already pushed)
git push origin --force --all
git push origin --force --tags

# THEN: Rotate the exposed API key immediately!
```

### 3. Check Before Pushing

```bash
# Always review what you're about to push
git diff --cached

# Check for large files
git ls-files | xargs du -h | sort -h | tail -20

# If any file is > 50MB, it shouldn't be committed
```

---

## 📂 Directory Structure (What's Tracked)

```
crag-maids/
├── .gitignore              ✓ Tracked
├── README.md               ✓ Tracked
├── requirements.txt        ✓ Tracked
├── GIT_GUIDE.md           ✓ Tracked
│
├── src/                    ✓ All .py files tracked
│   ├── data.py
│   ├── features.py
│   └── ...
│
├── scripts/                ✓ All .py files tracked
│   ├── run_baselines.py
│   ├── make_splits.py
│   └── ...
│
├── tests/                  ✓ All .py files tracked
│   ├── test_features.py
│   └── ...
│
├── configs/                ✓ All .yaml tracked
│   ├── e1_bot.yaml
│   └── ...
│
├── data/
│   ├── raw/               ✗ Ignored (too large)
│   │   └── .gitkeep       ✓ Tracked (placeholder)
│   ├── splits/            ✗ Ignored (regenerable)
│   │   └── .gitkeep       ✓ Tracked
│   └── processed/         ✗ Ignored (regenerable)
│       └── .gitkeep       ✓ Tracked
│
├── runs/
│   ├── *.md               ✓ Reports tracked
│   ├── llm_cache.db       ✗ Ignored (sensitive)
│   ├── cost_log.csv       ✗ Ignored (sensitive)
│   ├── e0a_bot/           ✗ Ignored (regenerable)
│   └── library_*/         ✗ Ignored (regenerable)
│
└── notebooks/
    ├── .gitkeep           ✓ Tracked
    └── *.ipynb            ✓ Tracked (if small)
```

---

## 🔄 Typical Git Workflow

### Daily Work

```bash
# 1. Check status
git status

# 2. Add changes
git add src/features.py
git add tests/test_features.py

# 3. Commit with descriptive message
git commit -m "Add log1p transformation to feature engineering

- Implement log1p for heavy-tailed features
- Add unit tests for NaN handling
- Update documentation"

# 4. Push to remote
git push
```

### After Completing a Phase

```bash
# Mark phase complete
git add tasks\ \(2\).md
git add runs/PHASE_4_COMPLETION.md
git commit -m "Complete Phase 4: E1 library build

- Library size: 3,847 rules (BoT), 5,123 (ToN)
- Split leakage verified: 0.64% / 0.32%
- Feature set frozen (IPs excluded)
- τ = 0.5 chosen from validation"

git push
```

### Before Major Changes

```bash
# Create a branch
git checkout -b experiment/try-different-grader

# Make changes
# ...

# If it works, merge back
git checkout main
git merge experiment/try-different-grader

# If it doesn't work, delete branch
git branch -D experiment/try-different-grader
```

---

## 📊 Repository Size Management

### Check Repository Size

```bash
# Total size
du -sh .git/

# Size by directory
du -sh * | sort -h

# If .git is > 100MB, you may have committed large files
```

### Find Large Files

```bash
# Find files > 10MB
git rev-list --objects --all | \
  git cat-file --batch-check='%(objecttype) %(objectname) %(objectsize) %(rest)' | \
  awk '/^blob/ {if ($3 > 10485760) print $3/1048576 " MB " $4}'
```

---

## 🧹 Cleanup Commands

### Remove Untracked Files

```bash
# Dry run (see what would be deleted)
git clean -n

# Delete untracked files
git clean -f

# Delete untracked files AND directories
git clean -fd

# Delete ignored files too
git clean -fdx
```

### Reset to Clean State

```bash
# Discard all local changes
git reset --hard HEAD

# Remove untracked files
git clean -fdx

# Pull latest from remote
git pull
```

---

## 🎯 Pre-Push Checklist

Before `git push`, verify:

- [ ] No secrets in staged files (`git diff --cached | grep -i "api_key\|secret\|password"`)
- [ ] No large files > 50MB (`git ls-files | xargs du -h | sort -h | tail -5`)
- [ ] All tests pass (`pytest tests/ -v`)
- [ ] Code is formatted and linted
- [ ] Commit message is descriptive
- [ ] Correct branch (usually `main`)

---

## 🔗 GitHub Best Practices

### README Badges

Add to README.md:
```markdown
![Python](https://img.shields.io/badge/python-3.11-blue)
![Tests](https://img.shields.io/badge/tests-59%20passing-green)
![License](https://img.shields.io/badge/license-MIT-blue)
```

### Releases

Tag important milestones:
```bash
# After Phase 2 complete
git tag -a v0.1-data-ready -m "Phase 0-2 complete: data and baselines ready"

# After Phase 5 complete
git tag -a v0.5-library-ready -m "Phase 5 complete: structured library frozen"

# Push tags
git push --tags
```

### Issues & Projects

Use GitHub Issues to track:
- Phase execution status
- Bug reports
- Feature requests
- Experiment results

---

## 📝 Commit Message Guidelines

### Format

```
<type>: <short summary> (50 chars max)

<longer description if needed>

<list of changes>
- Change 1
- Change 2
- Change 3
```

### Types

- `feat:` New feature
- `fix:` Bug fix
- `docs:` Documentation only
- `test:` Adding tests
- `refactor:` Code restructuring
- `perf:` Performance improvement
- `chore:` Maintenance tasks

### Examples

```bash
# Good
git commit -m "feat: Add hybrid RRF retrieval

Implement Reciprocal Rank Fusion for channels A+B
- Add rrf() function with c=60
- Add unit tests for rank fusion
- Update retrieval.py documentation"

# Bad
git commit -m "update stuff"
git commit -m "fixed bug"
```

---

## 🚨 Common Mistakes to Avoid

### ❌ Don't Do This

```bash
# Committing everything blindly
git add .
git commit -m "update"

# Committing secrets
git add .env

# Committing large data files
git add data/raw/NF-BoT-IoT-v3.csv

# Force pushing to main
git push --force origin main

# Committing API responses
git add runs/llm_cache.db
```

### ✅ Do This Instead

```bash
# Commit specific files
git add src/features.py tests/test_features.py
git commit -m "feat: Add log1p transformation"

# Check before committing
git status
git diff --cached

# Use .gitignore
# (already done!)

# Never force push to main
# (use branches for experiments)
```

---

## 📚 Further Reading

- [Git Documentation](https://git-scm.com/doc)
- [GitHub Guides](https://guides.github.com/)
- [Conventional Commits](https://www.conventionalcommits.org/)
- [Git Best Practices](https://www.atlassian.com/git/tutorials/comparing-workflows)

---

## ✅ Quick Start

```bash
# Initial setup (do once)
git init
git add .gitignore src/ scripts/ tests/ configs/ README.md requirements.txt
git commit -m "Initial commit: CRAG-MAIDS infrastructure"
git remote add origin https://github.com/your-username/crag-maids.git
git push -u origin main

# Daily workflow
git add <changed-files>
git commit -m "descriptive message"
git push

# Before major changes
git checkout -b experiment/my-idea

# Check repository health
git status
du -sh .git/
pytest tests/ -v
```

Done! Your repository is now properly configured. 🎉
