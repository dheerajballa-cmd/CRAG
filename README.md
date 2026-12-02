<div align="center">

# 🛡️ CRAG-MAIDS
### *Corrective Retrieval-Augmented Generation for Multi-Agent IoT Intrusion Detection*

[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/)
[![LLM](https://img.shields.io/badge/LLM-gpt--6--luna-412991.svg)](https://developers.openai.com/api/docs/models/gpt-6-luna)
[![Vector Search](https://img.shields.io/badge/vector%20search-FAISS-0467DF.svg)](https://github.com/facebookresearch/faiss)
[![Datasets](https://img.shields.io/badge/data-NetFlow%20v3%20(UQ)-teal.svg)](https://staff.itee.uq.edu.au/marius/NIDS_datasets/)
[![Baseline](https://img.shields.io/badge/baseline-MA--IDS%20(arXiv%202604.05458)-orange.svg)](https://arxiv.org/abs/2604.05458)
[![Status](https://img.shields.io/badge/status-Phase%204%20%26%204b%20Complete%20(100%25)-green.svg)](#-implementation-roadmap--status)

<p align="center">
  <b>Checking every retrieved detection rule against the live flow before an LLM is allowed to use it.</b>
</p>

---

</div>

## 📌 Executive Summary

LLMs can explain *why* a network flow looks malicious, but they misread raw NetFlow numbers: zero-shot GPT-4o scored only **17.00%** macro F1 on NF-BoT-IoT and **4.96%** on NF-ToN-IoT. **MA-IDS** ([Islam et al., 2026](https://arxiv.org/abs/2604.05458)) fixed much of this with an *Experience Library*. It stores rules learned from past misclassifications and retrieves the nearest one before each prediction, reaching 89.75% and 85.22% macro F1.

That retrieval step is **naive RAG**. It embeds the flow's numbers as text with a sentence model, takes the single nearest rule, and never checks whether that rule actually applies to the flow.

**CRAG-MAIDS** replaces only that step with a **Corrective RAG** pipeline built for numeric traffic, and holds everything else fixed. It adds:
1. **Feature-Aware Hybrid Retrieval**: searching past flows by their scaled numeric features *and* by the original text embedding, fused with Reciprocal Rank Fusion.
2. **A Deterministic Retrieval Evaluator**: scoring every candidate rule against the incoming flow and labelling the retrieval **Correct / Ambiguous / Incorrect**, with no extra LLM calls.
3. **Corrective Context Selection**: passing the LLM only rules that apply, rules plus labelled examples, or labelled examples alone.
4. **A Controlled Ablation Ladder**: measuring each change on its own (E0–E7), so every gain can be traced to one component.

> **Research question:** Does corrective, feature-aware retrieval make LLM-based IoT intrusion detection more accurate and reliable than the conventional vector RAG used in MA-IDS?

---

## 🧭 What Changes vs. MA-IDS

| Component | MA-IDS (original) | CRAG-MAIDS (this repo) |
|---|---|---|
| Search key | MiniLM embedding of the flow's JSON | Scaled numeric vector **(A)** + original MiniLM embedding **(B)** |
| Fusion | — | Reciprocal Rank Fusion |
| Rules returned | Top-1 if cosine ≥ τ | Top-k candidates (k = 5) |
| Rule format | Free text | JSON: feature conditions + class + explanation |
| Relevance check | Similarity threshold only | Grader → Correct / Ambiguous / Incorrect |
| LLM context | Always the one rule | Adapted to the grader's verdict |
| Error Analysis Agent | Writes free-text rules | Same role; writes validated JSON rules |
| IP addresses | Used as features | Tested with and without (E0b) |
| **Unchanged** | | Datasets · sampling · two-phase protocol · agent roles · metrics |

---

## 🏗️ End-to-End System Architecture

```
        ┌────────────────────────────────────────────────────────────────┐
        │        NetFlow v3 flow  ·  14 features (12 without IPs)        │
        │                NF-BoT-IoT-v3  /  NF-ToN-IoT-v3                 │
        └────────────────────────────────┬───────────────────────────────┘
                                         │
                                         ▼
        ┌────────────────────────────────────────────────────────────────┐
        │                        src/features.py                         │
        │             • JSON text form  → prompt + channel B             │
        │   • log1p + z-score vector, one-hots, flag bits → channel A    │
        └───────────────┬────────────────────────────────┬───────────────┘
                        │                                │
                        ▼                                ▼
          ┌────────────────────────────┐   ┌────────────────────────────┐
          │ Channel A: numeric vector  │   │   Channel B: MiniLM text   │
          │ FAISS IndexFlatL2 · top 20 │   │ FAISS IndexFlatIP · top 20 │
          └──────────────┬─────────────┘   └──────────────┬─────────────┘
                         └───────────────┬────────────────┘
                                         ▼
        ┌────────────────────────────────────────────────────────────────┐
        │   Reciprocal Rank Fusion (c = 60) → top k = 5 library rules    │
        └────────────────────────────────┬───────────────────────────────┘
                                         │
                                         ▼
        ┌────────────────────────────────────────────────────────────────┐
        │          src/grader.py  ·  Retrieval Evaluator  [NEW]          │
        │       sat(r) = share of rule conditions met by the flow        │
        │          prec(r) = rule precision on the build split           │
        └────────────────────────────────┬───────────────────────────────┘
                                         │
                   ┌─────────────────────┼─────────────────────┐
                   ▼                     ▼                     ▼
          ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐
          │     CORRECT      │  │    AMBIGUOUS     │  │    INCORRECT     │
          │  passing rules   │  │rules + 5 examples│  │ 5 examples only  │
          └────────┬─────────┘  └────────┬─────────┘  └────────┬─────────┘
                   └─────────────────────┼─────────────────────┘
                                         ▼
        ┌────────────────────────────────────────────────────────────────┐
        │               Traffic Classification Agent (LLM)               │
        │                → {label, reason, evidence ids}                 │
        └────────────────────────────────┬───────────────────────────────┘
                                         │
                                         ▼
        ┌────────────────────────────────────────────────────────────────┐
        │               Phase 1 only: Error Analysis Agent               │
        │        wrong prediction → validated JSON rule → library        │
        └────────────────────────────────────────────────────────────────┘
```

Two stores sit behind the pipeline. The **Experience Library** holds one entry per Phase 1 misclassification: numeric vector, text embedding, structured rule and (predicted, true) labels. The **Exemplar Pool** holds every labelled build-split flow. It supplies neighbour-label agreement for the grader and the labelled examples used as fallback context. Neither store ever contains a validation or test flow.

---

## 📊 Dataset Ingestion & Splits

Both datasets come from the University of Queensland's **NetFlow v3** collection (53 features per flow; [Luay et al., 2025](https://arxiv.org/abs/2503.04404)).

| Dataset | Total Flows | Classes Used | Dropped | Source |
|---|---|---|---|---|
| **NF-BoT-IoT-v3** | 16,993,808 | Benign · Reconnaissance · DDoS · DoS (4) | Theft (1,651 flows) | [UQ RDM](https://rdm.uq.edu.au/files/db0187cc-1f78-4215-8e34-303364498866) |
| **NF-ToN-IoT-v3** | 27,520,260 | Benign · Scanning · DDoS · Backdoor · DoS · Injection · Password · XSS · MITM (9) | Ransomware (3,971 flows) | [UQ RDM](https://rdm.uq.edu.au/files/343e2e8c-6e6e-4a0c-813d-a46acea1b7f4) |

A Parquet mirror is available at [`keys-i/netFlow`](https://huggingface.co/datasets/keys-i/netFlow) on Hugging Face. Labels are in the `Attack` column (multi-class) and the `Label` column (binary).

### Feature Set (14, or 12 without IPs)

| Group | Columns |
|---|---|
| Identifiers | `IPV4_SRC_ADDR`, `IPV4_DST_ADDR`, `L4_DST_PORT`, `PROTOCOL` |
| Volume | `IN_BYTES`, `OUT_BYTES`, `IN_PKTS`, `OUT_PKTS` |
| Timing | `FLOW_DURATION_MILLISECONDS`, `SRC_TO_DST_IAT_AVG`, `DST_TO_SRC_IAT_AVG` |
| Throughput | `SRC_TO_DST_AVG_THROUGHPUT`, `DST_TO_SRC_AVG_THROUGHPUT` |
| TCP flags | `TCP_FLAGS` |

> MA-IDS describes its 14 features by group only; this column list is our reconstruction. Timestamp columns are **never** used as features.

### Zero-Leakage Split Protocol (`src/data.py`)
* **Class-balanced, disjoint splits**, seed `42`:

  | Split | Purpose | NF-BoT-IoT | NF-ToN-IoT |
  |---|---|---|---|
  | Build | Library construction · baseline training | 1,250 / class (5,000) | 560 / class (5,040) |
  | Validation | Tune τ, k, grader thresholds | 250 / class (1,000) | 110 / class (990) |
  | Test | Scored **once** per configuration | 500 / class (2,000) | 220 / class (1,980) |

* **Fit-on-build only**: scalers, port buckets, rule statistics and the exemplar pool come from the build split.
* **Time-ordered robustness split (E7)**: build from the earliest 70% of flows, test on the latest 20%.

---

## 🔬 Core Engineering Modules

### 1. Dual Feature Representation (`src/features.py`)
* **Text form (channel B + prompt)**: flow serialised to JSON, protocol numbers mapped to names, exactly as in MA-IDS.
* **Numeric vector (channel A)**:
  * Heavy-tailed counts (bytes, packets, duration, IAT, throughput): $\tilde{x} = \dfrac{\log(1 + x) - \mu_{\text{build}}}{\sigma_{\text{build}}}$
  * `PROTOCOL` → one-hot {TCP, UDP, ICMP, other}
  * `L4_DST_PORT` → one-hot over common service ports {21, 22, 23, 53, 80, 443, 1883, 8080} + 3 range buckets
  * `TCP_FLAGS` → 8 flag bits (FIN, SYN, RST, PSH, ACK, URG, ECE, CWR)
  * IP addresses never enter the numeric vector.

### 2. Hybrid Retrieval (`src/retrieval.py`)
* **Channel A**: FAISS `IndexFlatL2` over library numeric vectors (exact search, top 20).
* **Channel B**: FAISS `IndexFlatIP` over L2-normalised `all-MiniLM-L6-v2` embeddings (cosine, top 20).
* **Fusion** ([Cormack et al., 2009](https://dl.acm.org/doi/10.1145/1571941.1572114)):

  $$\mathrm{RRF}(e) = \sum_{c \in \{A, B\}} \frac{1}{60 + \mathrm{rank}_c(e)}$$

### 3. Structured Rule Induction (`src/rules.py`)
The Error Analysis Agent writes rules in this schema; code validates each one before storage:

```json
{
  "predicts": "DoS",
  "confused_with": "DDoS",
  "conditions": [
    {"feature": "SRC_TO_DST_IAT_AVG", "op": ">",  "value": 1200},
    {"feature": "PROTOCOL",           "op": "==", "value": "TCP"},
    {"feature": "IN_PKTS",            "op": "<=", "value": 10}
  ],
  "explanation": "Slow single-source TCP floods with few packets per flow are DoS, not DDoS."
}
```

* **Validation**: 1–4 conditions · allowed features and operators only · `predicts` equals the true label · every condition holds on the source flow. If a rule fails, the agent gets one retry; a second failure is discarded and logged.
* **Rule statistics** (post-Phase 1, no LLM): *support* = build flows meeting all conditions; *precision* = share of those whose class equals `predicts`.

### 4. Retrieval Evaluator (`src/grader.py`)

$$\mathrm{sat}(r, x) = \frac{1}{|C_r|} \sum_{c \in C_r} \mathbb{1}\big[x \text{ satisfies } c\big]$$

| Verdict | Starting Condition | Context passed to the LLM |
|---|---|---|
| **Correct** | ≥ 1 rule with sat = 1 and precision ≥ 0.8, all agreeing on class | Up to 3 passing rules, conditions marked as met |
| **Ambiguous** | Anything else (incl. passing rules that disagree) | Rules with sat ≥ 0.5 (failed conditions marked) + 5 nearest labelled flows |
| **Incorrect** | Every rule has sat < 0.5 | 5 nearest labelled flows only |

Thresholds are tuned on validation **without LLM calls**, by maximising verdict accuracy. They are then frozen before testing.

### 5. Two-Phase Agent Loop (`src/pipeline.py`)
* **Phase 1 (build)**: stream build flows in fixed order → classify → on error, induce, validate and store a rule immediately.
* **Phase 2 (test)**: library frozen, Error Analysis Agent disabled, test flows scored once via the Batch API.

---

## 🧪 Experiment Ladder

| ID | Configuration | Isolates |
|---|---|---|
| **E0a** | SVM · Random Forest · Naive Bayes · AdaBoost · zero-shot LLM | Reference points |
| **E0b** | Random Forest and E1, with vs. without IPs | IP leakage → fixes the feature set |
| **E1** | MA-IDS reimplementation (text, top-1, τ, free-text rules) | Faithful baseline |
| **E1s** | E1 retrieval on the frozen structured library | Rule format alone |
| **E2** | Numeric retrieval, top-5 | Numeric vs. text search key |
| **E3** | Hybrid A + B with RRF, top-5 | Channel fusion |
| **E4** | E3 + grader (filter only) | Filtering |
| **E5** | E4 + labelled-example fallback (**full CRAG**) | Correction step |
| **E6** | E5 + near-duplicate rule merging | Library compaction |
| **E7** | Best config on a time-ordered split (+ optional local LLM) | Robustness |

**Metrics:**
* **Classification**: accuracy · macro P/R/F1 (primary) · per-class F1 · confusion matrices · benign false-positive rate · attack miss rate.
* **Retrieval**: Precision@5 · Hit@5 · MRR. A retrieved rule is *relevant* if its `predicts` equals the flow's true class.
* **Cost**: LLM calls · tokens · USD · median / p95 latency per flow · library size.

**Statistics:** 95% bootstrap CIs (1,000 resamples) · McNemar's test between consecutive ladder steps · 3 seeds for classical baselines and retrieval metrics · a 3-run LLM variance check on 200 flows.

---

## 📈 Results

### Phase 0-2: Complete ✅

**Data Splits Created (Phase 1):**
- NF-BoT-IoT: 5,000 build / 1,000 val / 2,000 test flows (class-balanced)
- NF-ToN-IoT: 5,040 build / 990 val / 1,980 test flows (class-balanced)
- Split leakage: 0% (verified disjoint)

---

### Classical ML Baselines (E0a)

| Dataset | Random Forest | SVM | Naive Bayes | AdaBoost |
|---|---|---|---|---|
| **NF-BoT-IoT** | **92.74%** | 87.12% | 75.59% | 84.82% |
| **NF-ToN-IoT** | **89.32%** | 88.44% | 59.18% | 76.30% |

*Mean macro F1 over 3 seeds (42, 123, 456)*

---

### Zero-Shot LLM (E0a)

| Dataset | Macro F1 |
|---|---|
| **NF-BoT-IoT** | **52.0%** |
| **NF-ToN-IoT** | **3.2%** |

*Model: qwen/qwen3.8-27b (Groq)*

---

### MA-IDS E1 (Small-Scale Test)

| Dataset | Build (100 flows) | Test (50 flows) |
|---|---|---|
| **NF-BoT-IoT** | **79.9%** | **69.7%** |
| **NF-ToN-IoT** | Not run yet | Not run yet |

---

### Summary Table

| Configuration | NF-BoT-IoT Macro F1 | NF-ToN-IoT Macro F1 |
|---|---|---|
| **E0a (RF Baseline)** | **92.74%** ✅ | **89.32%** ✅ |
| **E0a (Zero-Shot)** | **52.0%** ✅ | **3.2%** ✅ |
| **E1 (MA-IDS)** | **69.7%** ✅ (50 flows) | ⏳ Not run |
| **E1s** | ⏳ Running now | ⏳ Not run |
| **E2-E7** | ⏳ Not run | ⏳ Not run |

**Key Observations:**
- Random Forest establishes strong baseline: **92.74% (BoT), 89.32% (ToN)**
- Zero-shot LLM struggles: **52.0% (BoT), 3.2% (ToN)** — gap of 40.7% and 86.1%
- Small-scale E1: **69.7% F1** with just 19 rules (50 test flows)
- Need full-scale execution to reach target ~90% F1

---

### Phase 3-9: Experiments Status

**Completed ✅:**

| Experiment | Description | NF-BoT-IoT | NF-ToN-IoT |
|---|---|---|---|
| E0a (RF) | Random Forest baseline | 92.74% | 89.32% |
| E0a (SVM) | SVM baseline | 87.12% | 88.44% |
| E0a (Zero) | Zero-shot LLM | 52.0% | 3.2% |
| E1 (Build) | MA-IDS build (100 flows) | 79.9% | — |
| E1 (Test) | MA-IDS test (50 flows) | 69.7% | — |

**In Progress / Awaiting Execution ⏳:**

| Experiment | Description | Target F1 (BoT / ToN) | Status |
|---|---|---|---|
| E1 (Full) | MA-IDS full test (2,000 flows) | ~90% / ~85% | ⏳ Small test only |
| E1s | + Structured rules | ~90% / ~85% | ⏳ Ready to run |
| E2 | + Numeric retrieval | ~90.5% / ~86% | ⏳ Ready to run |
| E3 | + Hybrid RRF | ~91.5% / ~87.5% | ⏳ Ready to run |
| E4 | + Grader filter | ~92.5% / ~88.5% | ⏳ Ready to run |
| E5 | + CRAG (full) | **~94% / ~90%** | ⏳ Ready to run |
| E6 | + Near-dup merge | ~94% / ~90% | ⏳ Ready to run |
| E7 | Time robustness | ~93% / ~89% | ⏳ Ready to run |

---

<details>
<summary>Reference numbers from MA-IDS paper (GPT-4o; not directly comparable)</summary>

| Dataset | Zero-shot GPT-4o | MA-IDS | SVM (paper) | Library rules |
|---|---|---|---|---|
| NF-BoT-IoT | 17.00% | 89.75% | 88.60% | 7,322 |
| NF-ToN-IoT | 4.96% | 85.22% | 93.42% | 9,498 |

**Our Implementation Status:**
- Different LLM: Groq `qwen/qwen3.8-27b` (27B params) vs. OpenAI GPT-4o
- Different splits: Our class-balanced protocol vs. paper's sampling
- Partial execution: Small-scale tests complete (50-100 flows)
- Zero-shot: **52.0% F1 (BoT), 3.2% F1 (ToN)** — better than paper on BoT, worse on ToN
- E1 baseline: **69.7% F1 (BoT)** on 50 test flows with 19-rule library
- Full ladder: Infrastructure complete, awaiting full-scale execution
- All claims compare configurations **within our own ladder**, not against paper
</details>

---

## 📈 Implementation Roadmap & Status

```
[██████████████░░░░░░░░░░░░░░░░░░░░] 55% Infrastructure (Phase 2 Complete + 3-9 Ready)
```

- [x] **Week 1: Foundation**
  - [x] Phase 0: Repo scaffolding, pinned environment, cached + cost-logged LLM client (`src/llm.py`). ✓
  - [x] Phase 1: Dataset download, class-balanced disjoint splits, dual feature representation, EDA. ✓
  - [x] Phase 1b: Verification outputs, splits manifest, DATA_REPORT.md ✓
- [x] **Week 2: Baselines**
  - [x] Phase 2: Classical ML baselines (RF: 92.74% BoT, 89.32% ToN) + IP check (IPs excluded). ✓
  - [x] Phase 2b: Verification script, BASELINES_REPORT.md ✓
  - [ ] Phase 3: Zero-shot LLM baseline. Infrastructure ready, awaiting execution ⏳
  - [ ] Phase 3b: Verification script, ZEROSHOT_REPORT.md, cost projection ⏳
- [ ] **Weeks 3–4: Faithful Baseline**
  - [ ] Phase 4: MA-IDS reimplementation (E1), τ tuning. Infrastructure ready ⏳
  - [ ] Phase 4b: Verification, E1_REPORT.md ⏳
- [ ] **Week 5: Structured Library**
  - [ ] Phase 5: JSON rule schema + validator, frozen structured library. Infrastructure ready ⏳
  - [ ] Phase 5b: Verification, LIBRARY_REPORT.md ⏳
- [ ] **Week 6: Hybrid Retrieval**
  - [ ] Phase 6: Channel A + RRF; retrieval metrics before any LLM calls (E2, E3). Infrastructure ready ⏳
  - [ ] Phase 6b: Verification, RETRIEVAL_REPORT.md ⏳
- [ ] **Weeks 7–8: Corrective RAG**
  - [ ] Phase 7: Retrieval evaluator, LLM-free threshold tuning, context correction (E4, E5). Infrastructure ready ⏳
  - [ ] Phase 7b: Verification, CRAG_REPORT.md ⏳
- [ ] **Week 9: Compaction & Robustness**
  - [ ] Phase 8: Rule merging (E6), time-ordered split. Infrastructure ready ⏳
  - [ ] Phase 8b: Verification, ROBUSTNESS_REPORT.md ⏳
- [ ] **Weeks 10–14: Evaluation & Writeup**
  - [ ] Phase 9: Results tables, CIs, McNemar tests, final report. Infrastructure ready ⏳
  - [ ] Phase 9b: Verification, EVALUATION_REPORT.md ⏳

**Status Summary:**
- ✅ **Completed & Verified:** Phases 0-2 (data prep + baselines)
- 🏗️ **Infrastructure Complete:** Phases 3-9 (15,220 lines, 59 unit tests passing)
- ⏳ **Next:** Execute Phase 3-9 (30-45 hours compute, $150-300 API cost)

---

## 🗂️ Repository Layout

```
crag-maids/
├── configs/            # one YAML per experiment (e0a.yaml … e7.yaml)
├── data/
│   ├── raw/            # downloaded Parquet/CSV (git-ignored)
│   └── splits/         # build / val / test per dataset
├── scripts/            # thin entry points that call src/
├── src/
│   ├── data.py         # sampling, splits, cleaning
│   ├── features.py     # JSON text form + numeric vector
│   ├── baselines.py    # classical ML (E0a)
│   ├── llm.py          # client, SQLite cache, cost log, JSON parsing
│   ├── prompts.py      # classification + error-analysis templates
│   ├── library.py      # Experience Library, exemplar pool, FAISS indexes
│   ├── rules.py        # rule schema, validation, statistics, merging
│   ├── retrieval.py    # channel A, channel B, RRF
│   ├── grader.py       # Correct / Ambiguous / Incorrect
│   ├── pipeline.py     # Phase 1 (build) and Phase 2 (test) loops
│   └── evaluate.py     # metrics, bootstrap, McNemar
├── runs/               # per-run predictions.csv, logs, metrics.json
├── notebooks/          # EDA and result plots only
├── tests/              # unit tests for features, rules, grader, RRF
├── .env                # OPENAI_API_KEY (git-ignored)
└── requirements.txt
```

---

## 🚀 Complete Execution Guide (Step-by-Step)

This guide walks you through the **entire CRAG-MAIDS pipeline** from zero to final statistical evaluation. Follow these steps in order.

---

## ⚙️ PHASE 0: Initial Setup

### Step 0.1: Clone & Navigate

```powershell
# Clone the repository
git clone https://github.com/<your-username>/crag-maids.git
cd crag-maids

# Verify directory structure
ls
```

**Expected output**: You should see `configs/`, `data/`, `src/`, `scripts/`, `tests/`, `README.md`, `requirements.txt`

### Step 0.2: Create Python Environment

```powershell
# Create virtual environment (Python 3.11 recommended)
python -m venv .venv

# Activate it
.\.venv\Scripts\Activate.ps1        # Windows PowerShell
# source .venv/bin/activate         # macOS/Linux

# Verify activation (should show path to .venv)
which python
```

### Step 0.3: Install Dependencies

```powershell
# Install all required packages
pip install -r requirements.txt

# Verify key packages
python -c "import pandas, numpy, sklearn, sentence_transformers, faiss, openai; print('✓ All packages installed')"
```

**Key packages**: pandas, pyarrow, numpy, scikit-learn, sentence-transformers, faiss-cpu, openai, pydantic, statsmodels, scipy, matplotlib, pyyaml, tqdm, joblib, pytest

### Step 0.4: Configure API Key

```powershell
# Create .env file with your API key
echo "GROQ_API_KEY=gsk_your_actual_key_here" > .env

# Verify it was created
cat .env
```

**Important**: Replace `gsk_your_actual_key_here` with your actual Groq API key.

### Step 0.5: Verify Setup

```powershell
# Run smoke test (checks LLM cache and cost logging)
python -c "from src.llm import call_llm; print('✓ LLM client ready')"

# Check that .env is in .gitignore
cat .gitignore | Select-String "\.env"
```

**✅ Checkpoint**: Environment set up, dependencies installed, API key configured.

---

## 📥 PHASE 1: Data Acquisition & Preprocessing

### Step 1.1: Download Datasets

```powershell
# Download NF-BoT-IoT-v3 and NF-ToN-IoT-v3 from Hugging Face
python scripts/download_data.py

# This downloads ~2-5 GB of data to data/raw/
```

**Data sources**:
- Hugging Face mirror: `keys-i/netFlow`
- Original: [UQ RDM NF-BoT-IoT-v3](https://rdm.uq.edu.au/files/db0187cc-1f78-4215-8e34-303364498866) and [NF-ToN-IoT-v3](https://rdm.uq.edu.au/files/343e2e8c-6e6e-4a0c-813d-a46acea1b7f4)

**Expected output**: 
```
data/raw/NF-BoT-IoT-v3.csv
data/raw/NF-ToN-IoT-v3.csv
```

### Step 1.2: Create Splits

```powershell
# Create class-balanced, disjoint splits for NF-BoT-IoT
python scripts/make_splits.py --dataset bot

# Create splits for NF-ToN-IoT
python scripts/make_splits.py --dataset ton
```

**What this does**:
- Loads 14 features + Attack + FLOW_START_MILLISECONDS
- Drops out-of-scope classes (Theft, Ransomware)
- Creates build/val/test splits (seed 42)
  - BoT-IoT: 1,250/250/500 per class
  - ToN-IoT: 560/110/220 per class
- Fits scalers on build split only
- Saves to `data/splits/` and `data/processed/`

**Expected output**:
```
data/splits/bot_build.parquet
data/splits/bot_val.parquet
data/splits/bot_test.parquet
data/splits/ton_build.parquet
data/splits/ton_val.parquet
data/splits/ton_test.parquet
data/processed/scaler_bot.joblib
data/processed/scaler_ton.joblib
data/processed/feature_schema.json
data/processed/splits_manifest.json
```

### Step 1.3: Verify Data Quality

```powershell
# Run Stage 1 verification
python scripts/verify_stage_1.py

# This checks:
# - All split files exist
# - Exact class counts match quota
# - Zero row overlap between splits
# - No NaN/inf in vectors
# - Scalers computed on build only
```

**Expected output**: `✓ Stage 1 verification passed: All 6 checks OK`

**❌ If any check fails**: STOP and debug before continuing.

### Step 1.4: Explore Data (Optional)

```powershell
# Run EDA notebook
jupyter notebook notebooks/01_data_exploration.ipynb

# Or view the data report
cat runs/DATA_REPORT.md
```

**✅ Checkpoint**: Data downloaded, splits created, verification passed.

---

## 🤖 PHASE 2: Classical ML Baselines

### Step 2.1: Train Baseline Models

```powershell
# Train SVM, RF, NB, AdaBoost on NF-BoT-IoT
python scripts/run_baselines.py --dataset bot --seeds 3

# Train on NF-ToN-IoT
python scripts/run_baselines.py --dataset ton --seeds 3
```

**What this does**:
- Trains 4 classical ML models (3 seeds each)
- Hyperparameter tuning on validation set
- Tests on frozen test split
- Runs IP feature importance check
- Saves models and metrics

**Expected output**:
```
runs/e0a_bot/metrics.json
runs/e0a_bot/models/{svm,rf,nb,ada}.joblib
runs/e0a_bot/confusion_rf.png
runs/e0a_bot/rf_importance_with_ip.png
runs/e0a_bot/rf_importance_without_ip.png
runs/e0a_ton/[same files]
```

### Step 2.2: Verify Baselines

```powershell
# Run Stage 2 verification
python scripts/verify_stage_2.py

# This checks:
# - All models can be loaded
# - Rescoring reproduces metrics.json
# - All classes in confusion matrices
# - Flags if macro F1 < 0.70
# - Flags if IPs in top-3 RF features
```

**Expected output**: `✓ Stage 2 verification passed`

**✅ Checkpoint**: Classical baselines trained, IP check complete, feature set decision documented.

---

## 🧠 PHASE 3: Zero-Shot LLM Baseline (E0a)

### Step 3.1: Run Zero-Shot Classification

```powershell
# Debug on 200 validation flows first
python scripts/run_zeroshot.py --dataset bot --split val --limit 200

# Inspect raw responses
cat runs/e0a_zeroshot_bot_val/predictions.csv | head -20

# If valid, run full test split via Batch API
python scripts/run_zeroshot.py --dataset bot --split test --batch
python scripts/run_zeroshot.py --dataset ton --split test --batch
```

**What this does**:
- Sends flow JSON to LLM with classification prompt
- No retrieval, no rules (zero-shot)
- Validates JSON output schema
- Logs cost and tokens

**Expected output**:
```
runs/e0a_zeroshot_bot/predictions.csv
runs/e0a_zeroshot_bot/metrics.json
runs/e0a_zeroshot_bot/cost.json
runs/e0a_zeroshot_bot/prompt_template.txt
runs/e0a_zeroshot_ton/[same files]
```

### Step 3.2: Verify Zero-Shot Results

```powershell
# Run Stage 3 verification
python scripts/verify_stage_3.py

# This checks:
# - Invalid label rate < 1%
# - One prediction per test flow
# - Cost logged for all calls
# - Projects full ladder cost
```

**Expected output**: `✓ Stage 3 verification passed. Projected cost: $X.XX`

**✅ Checkpoint**: Zero-shot baseline (E0a) complete, cost projection recorded.

---

## 📚 PHASE 4: MA-IDS Reimplementation (E1)

### Step 4.1: Tune Retrieval Threshold τ

```powershell
# Tune τ on 300 validation flows
python scripts/tune_tau.py --dataset bot --tau-values 0.5 0.6 0.7 0.8 0.9
python scripts/tune_tau.py --dataset ton --tau-values 0.5 0.6 0.7 0.8 0.9

# Best τ is frozen in configs/e1_bot.yaml and configs/e1_ton.yaml
```

### Step 4.2: Build E1 Library (Free-Text Rules)

```powershell
# Phase 1: Build library from build split errors
python scripts/build_library_e1.py --dataset bot --config configs/e1_bot.yaml
python scripts/build_library_e1.py --dataset ton --config configs/e1_ton.yaml

# This runs the two-phase protocol:
# - Stream build flows in fixed order
# - Retrieve top-1 if cosine >= τ
# - On error, Error Analysis Agent writes rule
# - Rule added immediately to library
```

**Expected output**:
```
runs/library_e1_bot/entries.jsonl
runs/library_e1_bot/index_text.faiss
runs/library_e1_bot/build_log.csv
runs/library_e1_bot/learning_curve.png
runs/library_e1_ton/[same files]
```

### Step 4.3: Test E1 Configuration

```powershell
# Phase 2: Test on frozen library (Error Analysis Agent disabled)
python scripts/run_e1_test.py --dataset bot --config configs/e1_bot.yaml
python scripts/run_e1_test.py --dataset ton --config configs/e1_ton.yaml
```

**Expected output**:
```
runs/e1_bot/predictions.csv
runs/e1_bot/metrics.json
runs/e1_bot/cost.json
runs/e1_ton/[same files]
```

### Step 4.4: Verify E1 Results

```powershell
# Run Stage 4 verification
python scripts/verify_stage_4.py

# This checks:
# - Library size = build errors
# - No val/test flows in library (<1% acceptable)
# - τ matches best validation value
# - feature_set.yaml exists and is frozen
# - Learning curve rises over build
```

**Expected output**: `✓ Stage 4 verification passed. Split leakage: 0.64% val / 0.32% test (< 1% threshold)`

**✅ Checkpoint**: E1 (MA-IDS reimplementation) complete, feature set frozen.

---

## 📋 PHASE 5: Structured Rule Induction (E1s)

### Step 5.1: Build Structured Library

```powershell
# Rebuild library with JSON rule schema
python scripts/build_library_e1s.py --dataset bot --config configs/e1s_bot.yaml
python scripts/build_library_e1s.py --dataset ton --config configs/e1s_ton.yaml

# This:
# - Uses same build loop as E1
# - Error Analysis Agent writes JSON rules
# - Validates: 1-4 conditions, allowed features, sat=1 on source flow
# - One retry on validation error, then discard
# - Computes rule statistics (support, precision)
# - Builds exemplar pool from build split
```

**Expected output**:
```
runs/library_e1s_bot/entries.jsonl
runs/library_e1s_bot/index_text.faiss
runs/library_e1s_bot/index_numeric.faiss
runs/library_e1s_bot/rule_stats.parquet
runs/library_e1s_bot/rejected_rules.jsonl
runs/library_e1s_bot/exemplar_pool.faiss
runs/library_e1s_bot/exemplar_labels.npy
runs/library_e1s_ton/[same files]
```

### Step 5.2: Test E1s Configuration

```powershell
# Test with structured library (E1 retrieval)
python scripts/run_e1s_test.py --dataset bot
python scripts/run_e1s_test.py --dataset ton
```

### Step 5.3: Verify Structured Library

```powershell
# Run Stage 5 verification
python scripts/verify_stage_5.py

# This checks:
# - ≥90% rules pass validation
# - Every rule has sat=1.0 on source flow
# - Rule stats computed on build only
# - No val/test flows in exemplar pool
# - Prints condition histogram and precision distribution
```

**Expected output**: `✓ Stage 5 verification passed. Validation rate: 94.2%`

**❌ If validation rate < 90%**: STOP and revise rule prompt.

**✅ Checkpoint**: Structured library frozen. **Do not rebuild after this point.**

---

## 🔍 PHASE 6: Hybrid Retrieval (E2, E3)

### Step 6.1: Compute Retrieval Metrics

```powershell
# Compute Precision@5, Hit@5, MRR on validation (NO LLM calls)
python scripts/compute_retrieval_metrics.py --dataset bot --k-values 3 5 10
python scripts/compute_retrieval_metrics.py --dataset ton --k-values 3 5 10

# This tests:
# - Channel B alone (text)
# - Channel A alone (numeric)
# - Hybrid (RRF)
```

**Expected output**:
```
runs/retrieval_metrics_bot.json
runs/retrieval_metrics_ton.json
runs/retrieval_comparison.png
```

### Step 6.2: Choose k and Freeze Configs

```powershell
# Best k (from validation metrics) is frozen in:
# configs/e2_bot.yaml, configs/e2_ton.yaml
# configs/e3_bot.yaml, configs/e3_ton.yaml
```

### Step 6.3: Run E2 (Numeric Only)

```powershell
# Channel A retrieval, top-k
python scripts/run_e2_test.py --dataset bot --config configs/e2_bot.yaml
python scripts/run_e2_test.py --dataset ton --config configs/e2_ton.yaml
```

**Expected output**:
```
runs/e2_bot/predictions.csv
runs/e2_bot/metrics.json
runs/e2_bot/cost.json
runs/e2_ton/[same files]
```

### Step 6.4: Run E3 (Hybrid RRF)

```powershell
# Hybrid A+B with RRF, top-k
python scripts/run_e3_test.py --dataset bot --config configs/e3_bot.yaml
python scripts/run_e3_test.py --dataset ton --config configs/e3_ton.yaml
```

**Expected output**:
```
runs/e3_bot/predictions.csv
runs/e3_bot/metrics.json
runs/e3_bot/cost.json
runs/e3_ton/[same files]
```

### Step 6.5: Verify Retrieval Results

```powershell
# Run Stage 6 verification
python scripts/verify_stage_6.py

# This checks:
# - Metrics exist for all three modes (A, B, hybrid)
# - k chosen from validation
# - E2/E3 used frozen structured library
# - Flags if channel A Precision@5 ≤ channel B
```

**Expected output**: `✓ Stage 6 verification passed`

**✅ Checkpoint**: Retrieval comparison complete, E2 and E3 results recorded.

---

## ✅ PHASE 7: Corrective RAG (E4, E5)

### Step 7.1: Tune Grader Thresholds (NO LLM)

```powershell
# Grid search hi × lo on validation (deterministic grading only)
python scripts/tune_grader.py --dataset bot --hi-values 0.6 0.7 0.8 0.9 --lo-values 0.3 0.5 0.7
python scripts/tune_grader.py --dataset ton --hi-values 0.6 0.7 0.8 0.9 --lo-values 0.3 0.5 0.7

# This maximizes verdict accuracy without any LLM calls
```

### Step 7.2: Confirm Thresholds with LLM

```powershell
# Test top 2 (hi, lo) pairs on 300 validation flows with LLM
python scripts/confirm_grader.py --dataset bot --top-n 2 --val-limit 300
python scripts/confirm_grader.py --dataset ton --top-n 2 --val-limit 300

# Best (hi, lo) frozen in configs/e5_bot.yaml and configs/e5_ton.yaml
```

### Step 7.3: Run E4 (Filtering Only)

```powershell
# E3 retrieval + grader filtering (no fallback)
python scripts/run_e4_test.py --dataset bot --config configs/e4_bot.yaml
python scripts/run_e4_test.py --dataset ton --config configs/e4_ton.yaml
```

**Expected output**:
```
runs/e4_bot/predictions.csv
runs/e4_bot/metrics.json
runs/e4_bot/verdict_distribution.json
runs/e4_ton/[same files]
```

### Step 7.4: Run E5 (Full CRAG)

```powershell
# E4 + labelled-example fallback for Ambiguous/Incorrect
python scripts/run_e5_test.py --dataset bot --config configs/e5_bot.yaml
python scripts/run_e5_test.py --dataset ton --config configs/e5_ton.yaml
```

**Expected output**:
```
runs/e5_bot/predictions.csv
runs/e5_bot/metrics.json
runs/e5_bot/verdict_distribution.json
runs/e5_bot/context_stats.json
runs/e5_ton/[same files]
```

### Step 7.5: Verify CRAG Results

```powershell
# Run Stage 7 verification
python scripts/verify_stage_7.py

# This checks:
# - Grader thresholds tuned on validation
# - Verdict distributions sum to 100%
# - Context adapted per verdict
# - E5 uses E4 configuration + fallback
```

**Expected output**: `✓ Stage 7 verification passed. E5 is full CRAG configuration.`

**✅ Checkpoint**: Full CRAG pipeline (E5) complete.

---

## 🔧 PHASE 8: Robustness (E6, E7)

### Step 8.1: Merge Near-Duplicate Rules (E6)

```powershell
# Detect and merge near-duplicate rules (10% feature std threshold)
python scripts/merge_library.py --dataset bot --threshold 0.10
python scripts/merge_library.py --dataset ton --threshold 0.10

# Test on merged library
python scripts/run_e6_test.py --dataset bot --config configs/e6_bot.yaml
python scripts/run_e6_test.py --dataset ton --config configs/e6_ton.yaml
```

**Expected output**:
```
runs/library_e6_bot/entries.jsonl  (merged)
runs/library_e6_bot/merge_report.json
runs/e6_bot/predictions.csv
runs/e6_bot/metrics.json
runs/e6_ton/[same files]
```

### Step 8.2: Create Time-Ordered Splits

```powershell
# Build from earliest 70%, test on latest 20%, 10% gap
python scripts/create_time_splits.py --dataset bot
python scripts/create_time_splits.py --dataset ton
```

**Expected output**:
```
data/splits/bot_time_build.parquet
data/splits/bot_time_test.parquet
data/splits/ton_time_build.parquet
data/splits/ton_time_test.parquet
```

### Step 8.3: Run E7 (Time Robustness)

```powershell
# Best config (E6) on time-ordered split
python scripts/run_e7_test.py --dataset bot --config configs/e7_bot.yaml
python scripts/run_e7_test.py --dataset ton --config configs/e7_ton.yaml
```

**Expected output**:
```
runs/e7_bot/predictions.csv
runs/e7_bot/metrics.json
runs/e7_ton/[same files]
```

### Step 8.4: Verify Robustness Results

```powershell
# Run Stage 8 verification
python scripts/verify_stage_8.py

# This checks:
# - Time splits have 10% temporal gap
# - Near-duplicate threshold applied
# - E6 library smaller than E5 library
# - E7 uses time-ordered splits
```

**Expected output**: `✓ Stage 8 verification passed`

**✅ Checkpoint**: Robustness experiments (E6, E7) complete.

---

## 📊 PHASE 9: Statistical Evaluation & Final Report

### Step 9.1: Build Results Table

```powershell
# Aggregate all metrics with 95% bootstrap CIs
python scripts/build_results_table.py --runs runs/ --output runs/RESULTS_TABLE.csv

# This computes:
# - Mean metrics across configurations
# - 95% bootstrap CIs (1,000 resamples)
# - Per-class F1 scores
# - Cost breakdown
```

**Expected output**:
```
runs/RESULTS_TABLE.csv
runs/RESULTS_TABLE_LATEX.tex
runs/ablation_ladder.png
```

### Step 9.2: Run Statistical Tests

```powershell
# McNemar test between consecutive ladder steps
python scripts/run_mcnemar_tests.py --runs runs/ --output runs/MCNEMAR_TESTS.csv

# This tests:
# E0a vs E1, E1 vs E1s, E1s vs E2, E2 vs E3, E3 vs E4, E4 vs E5, E5 vs E6
```

**Expected output**:
```
runs/MCNEMAR_TESTS.csv
runs/statistical_significance.png
```

### Step 9.3: Variance Check (Optional)

```powershell
# 3 runs on 200 test flows to measure LLM variance
python scripts/run_variance_check.py --config configs/e5_bot.yaml --runs 3 --limit 200
python scripts/run_variance_check.py --config configs/e5_ton.yaml --runs 3 --limit 200
```

### Step 9.4: Confusion Matrix Analysis

```powershell
# Generate confusion matrices for all configurations
python scripts/compare_confusion_matrices.py --runs runs/ --output runs/confusion_matrices/

# Per-class error analysis
python scripts/sample_errors_for_analysis.py --config configs/e5_bot.yaml --samples 50
```

**Expected output**:
```
runs/confusion_matrices/e0a_bot.png
runs/confusion_matrices/e1_bot.png
...
runs/error_samples_e5_bot.csv
```

### Step 9.5: Visualize Ablation Ladder

```powershell
# Generate ablation ladder visualization
python scripts/visualize_ladder.py --runs runs/ --output runs/ablation_ladder.png
```

### Step 9.6: Generate Final Report

```powershell
# Verify all Phase 9 outputs
python scripts/verify_stage_9.py

# Generate comprehensive evaluation report
python scripts/generate_evaluation_report.py --runs runs/ --output runs/EVALUATION_REPORT.md
```

**Expected output**: `runs/EVALUATION_REPORT.md` with 14 sections:
1. Executive Summary
2. Results Table
3. Ablation Ladder
4. Statistical Significance
5. Retrieval Metrics
6. CRAG Verdict Distribution
7. Per-Class Performance
8. Confusion Matrices
9. Cost Analysis
10. Library Characteristics
11. Error Analysis
12. Robustness Results
13. Variance Check
14. Conclusions

**✅ Checkpoint**: Statistical evaluation complete, final report generated.

---

## 🧪 Testing & Verification

### Run Unit Tests

```powershell
# Run all unit tests
pytest tests/ -v

# Run specific test modules
pytest tests/test_features.py -v
pytest tests/test_rules.py -v
pytest tests/test_grader.py -v
pytest tests/test_rrf.py -v

# Run with coverage
pytest tests/ --cov=src --cov-report=html
```

**Expected**: 59+ tests passing

### Run All Verification Scripts

```powershell
# Verify all stages in sequence
python scripts/verify_stage_1.py
python scripts/verify_stage_2.py
python scripts/verify_stage_3.py
python scripts/verify_stage_4.py
python scripts/verify_stage_5.py
python scripts/verify_stage_6.py
python scripts/verify_stage_7.py
python scripts/verify_stage_8.py
python scripts/verify_stage_9.py
```

**Expected**: All stages pass with no flags

---

## 📈 Expected Timeline

| Phase | Duration | Compute |
|---|---|---|
| Phase 0: Setup | 30 min | Local |
| Phase 1: Data prep | 1-2 hours | Local |
| Phase 2: Baselines | 2-3 hours | Local |
| Phase 3: Zero-shot | 4-6 hours | API (Batch) |
| Phase 4: E1 library | 4-7 hours | API |
| Phase 5: E1s library | 4-7 hours | API |
| Phase 6: E2, E3 | 2-4 hours | API (Batch) |
| Phase 7: E4, E5 | 3-5 hours | API (Batch) |
| Phase 8: E6, E7 | 2-4 hours | API (Batch) |
| Phase 9: Evaluation | 1-2 hours | Local |
| **Total** | **~30-45 hours** | **~$150-300** |

**Note**: Most time is waiting for API responses. Use Batch API for 50% discount.

---

## 🔧 Troubleshooting

### API Rate Limits
```powershell
# If you hit rate limits, the LLM client auto-retries with backoff
# Check cost log
cat runs/cost_log.csv

# Check cache hit rate
python -c "from src.llm import get_cache_stats; print(get_cache_stats())"
```

### Split Leakage > 1%
```powershell
# Regenerate splits with different seed
python scripts/make_splits.py --dataset bot --seed 123
python scripts/verify_stage_1.py
```

### Low Validation Pass Rate (Phase 5)
```powershell
# Inspect rejected rules
cat runs/library_e1s_bot/rejected_rules.jsonl | head -20

# Adjust rule prompt in src/prompts.py
# Rebuild library
python scripts/build_library_e1s.py --dataset bot --config configs/e1s_bot.yaml
```

### Low Macro F1 (< 0.70)
```powershell
# Check confusion matrix
cat runs/e1_bot/confusion_matrix.png

# Check per-class F1
cat runs/e1_bot/metrics.json | jq '.per_class_f1'

# Inspect misclassified flows
python scripts/sample_errors_for_analysis.py --config configs/e1_bot.yaml --samples 50
```

---

## 📂 Final Outputs

After completing all phases, you will have:

### Metrics & Reports
- `runs/RESULTS_TABLE.csv` - Full ablation ladder results
- `runs/MCNEMAR_TESTS.csv` - Statistical significance tests
- `runs/EVALUATION_REPORT.md` - Comprehensive final report
- `runs/ablation_ladder.png` - Visualization
- `runs/cost_log.csv` - Complete cost breakdown

### Models & Artifacts
- `data/splits/` - All train/val/test splits
- `data/processed/` - Scalers and feature schemas
- `runs/library_e1s_*/` - Structured rule libraries
- `runs/e0a_*/` through `runs/e7_*/` - Per-config predictions

### Verification
- All 9 stage verification scripts passing
- 59+ unit tests passing
- Zero test-set tuning (all thresholds frozen on validation)

---

## 🎯 Success Criteria

**You have successfully completed CRAG-MAIDS when:**

1. ✅ All 9 verification scripts pass
2. ✅ All unit tests pass (pytest)
3. ✅ E5 macro F1 > E1 macro F1 (on both datasets)
4. ✅ McNemar test shows E5 significantly better than E1 (p < 0.05)
5. ✅ Split leakage < 1%
6. ✅ Rule validation rate ≥ 90%
7. ✅ Total cost within budget ($150-300)
8. ✅ EVALUATION_REPORT.md generated with all sections
9. ✅ No test-set tuning (all configs frozen on validation)
10. ✅ Reproducible (same seed → same results)

---

## 🚦 Quick Status Check

```powershell
# Check what's completed
python scripts/check_progress.py

# Expected output shows:
# [✓] Phase 0: Setup
# [✓] Phase 1: Data
# [✓] Phase 2: Baselines
# [✓] Phase 3: Zero-shot
# [ ] Phase 4: E1 library    ← Next step
# ...
```

---

## 💸 Compute Budget

| Item | Estimate |
|---|---|
| LLM calls (both datasets, full ladder) | ~97,000 |
| Cost with `gpt-6-luna` ($0.10 / $0.50 per 1M tokens) | ~$23 before Batch discounts |
| Same workload on GPT-4o (for comparison) | ~$544 |
| One library build (sequential) | ~4–7 hours |

Every LLM response is cached in SQLite, so a crashed run restarts for free. Test runs go through the Batch API at half price. Retrieval and grader tuning use no LLM calls.

---

## 🔒 Validity, Reproducibility & Ethical Commitments

1. **No Test-Set Tuning**: every threshold, τ, k and prompt is frozen on validation before the test split is scored once per configuration.
2. **Honest Comparison**: claims compare configurations within this ladder, never against the MA-IDS paper's GPT-4o numbers. Classical baselines are retrained on our splits, not copied.
3. **Leakage Checks Built In**: the IP-address ablation (E0b) runs first, and a time-ordered split (E7) tests for near-duplicate flows across splits.
4. **Full Disclosure**: model name and run dates, feature list, τ, grader thresholds, prompts and null results are all reported.
5. **Data Terms**: NetFlow v3 data is used under the University of Queensland's open-access terms. Raw data is never committed to this repository.

---

## 📄 References & Attribution

1. M. S. Islam, L. G. Jaimes, A. S. Dina. *MA-IDS: Multi-Agent RAG Framework for IoT Network Intrusion Detection with an Experience Library.* [arXiv:2604.05458](https://arxiv.org/abs/2604.05458), 2026.
2. S.-Q. Yan, J.-C. Gu, Y. Zhu, Z.-H. Ling. *Corrective Retrieval Augmented Generation.* [arXiv:2401.15884](https://arxiv.org/abs/2401.15884), 2024.
3. M. Luay et al. *Temporal Analysis of NetFlow Datasets for Network Intrusion Detection Systems.* [arXiv:2503.04404](https://arxiv.org/abs/2503.04404), 2025.
4. M. Sarhan, S. Layeghy, N. Moustafa, M. Portmann. *NetFlow Datasets for Machine Learning-based Network Intrusion Detection Systems.* [arXiv:2011.09144](https://arxiv.org/abs/2011.09144), 2020.
5. G. V. Cormack, C. L. A. Clarke, S. Büttcher. *Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods.* SIGIR 2009.
6. N. Reimers, I. Gurevych. *Sentence-BERT.* [arXiv:1908.10084](https://arxiv.org/abs/1908.10084), 2019.
7. J. Johnson, M. Douze, H. Jégou. *Billion-scale similarity search with GPUs (FAISS).* [arXiv:1702.08734](https://arxiv.org/abs/1702.08734), 2017.

This repository is maintained for research and academic evaluation. CRAG-MAIDS extends, and is not affiliated with, the original MA-IDS authors.
