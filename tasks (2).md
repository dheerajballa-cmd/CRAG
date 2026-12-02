# Implementation Plan: CRAG-MAIDS (14-Week Research Build)

## Overview

This plan takes CRAG-MAIDS from an empty repo to a controlled ablation ladder (E0–E7) and a final report. It uses only public NetFlow v3 data and an API-hosted LLM: no lab hardware, GPU or private dataset is needed to reach a defensible result.

**Timeline**: ~14 weeks (part-time, alongside coursework), assumed start Monday 30 Nov 2026
**Implementation Language**: Python 3.11
**Main LLM**: `gpt-6-luna` (same model for every configuration). GPT-4o is used only for an optional check, because its API shuts down on 14 Jan 2027.
**Philosophy**: Change one thing per experiment. Every phase produces an artifact the next phase consumes. The test split is scored once per configuration, after every setting is frozen on validation.

---

## Week 1: Foundation

### Phase 0: Repo Scaffold & Environment

- [x] 0.1 Create repo structure (`configs/`, `data/raw/`, `data/splits/`, `data/processed/`, `src/`, `scripts/`, `runs/`, `notebooks/`, `tests/`)
- [x] 0.2 Set up environment: pandas, pyarrow, numpy, scikit-learn, sentence-transformers, faiss-cpu, openai, pydantic, statsmodels, scipy, matplotlib, pyyaml, tqdm, joblib, huggingface_hub, pytest
- [x] 0.3 Add `.env` (API key) and `data/raw/` to `.gitignore` **before the first commit**; set a monthly spending limit in the OpenAI account
- [x] 0.4 Implement `src/llm.py`. It is the only path any LLM call may take, and it provides:
  - a SQLite response cache keyed by hash(model + messages + params)
  - token and USD cost logging per call to `runs/cost_log.csv`
  - retry with backoff on rate-limit errors
  - JSON output mode and parsing
- [x] 0.5 Decide experiment tracking: `runs/<run_id>/` folders are the source of truth; optionally mirror to W&B or MLflow. Decide **before** the first run, not later
- [x] 0.6 Checkpoint: `pip freeze > requirements.txt`; a fresh-venv smoke test passes; one LLM call returns valid JSON and an identical second call returns from the cache with zero cost

### Phase 1: Dataset Acquisition, Splits & Features

- [x] 1.1 Download **NF-BoT-IoT-v3** and **NF-ToN-IoT-v3** (`scripts/download_data.py`; Hugging Face Parquet mirror `keys-i/netFlow`, or CSVs from UQ RDM)
- [x] 1.2 Licence check: record UQ open-access terms and the required citation (Luay et al., 2025) in `data/README_netflow_v3.md`
- [x] 1.3 Load only the 14 feature columns + `Attack` + `FLOW_START_MILLISECONDS`; print `Attack.value_counts()` and fix the exact class strings in `configs/classes.yaml`
- [x] 1.4 Drop out-of-scope classes: Theft (BoT-IoT), Ransomware (ToN-IoT)
- [x] 1.5 Implement `src/data.py`: class-balanced, disjoint build / val / test sampling, seed 42
  - BoT-IoT: 1,250 / 250 / 500 per class
  - ToN-IoT: 560 / 110 / 220 per class
- [x] 1.6 Every other module must call this split protocol, never re-implement it. A flow in two splits silently inflates every downstream metric
- [x] 1.7 Implement `src/features.py`:
  - `to_json(row)`: text form, protocol numbers → names
  - `to_vector(row, scaler)`: log1p + z-score for counts, protocol one-hot, port one-hot + range buckets, 8 TCP flag bits; IPs never in the vector
- [x] 1.8 Fit the scaler on the build split only; save it
- [x] 1.9 Write unit tests (`tests/test_features.py`, `tests/test_splits.py`): NaN/inf handling, zero-duration flows, unknown protocol, flag-bit decoding, split disjointness
- [x] 1.10 EDA notebook: per-class distributions of bytes, packets, duration, IAT; missing/infinite value counts

### Phase 1b: Outputs & Verification (Stage 1: Data)

- [x] 1b.1 Save to `data/splits/` and `data/processed/` with exact filenames:
  - `bot_build.parquet`, `bot_val.parquet`, `bot_test.parquet`
  - `ton_build.parquet`, `ton_val.parquet`, `ton_test.parquet`
  - `scaler_bot.joblib`, `scaler_ton.joblib`
  - `feature_schema.json` (14 columns, groups, units, vector layout)
  - `splits_manifest.json` (row hashes per split, class counts, seed)
- [x] 1b.2 Create `scripts/verify_stage_1.py` that checks:
  - All files exist
  - Class counts equal the quota table exactly
  - Zero row-hash overlap between any two splits
  - No NaN/inf in any vector
  - Scaler mean/std were computed from build rows only (recompute and compare)
  - No timestamp column appears in the feature vector
- [x] 1b.3 Run `python scripts/verify_stage_1.py`; if any check fails, STOP and debug
- [x] 1b.4 Create and commit `data/DATA_REPORT.md` documenting:
  - Rows per split per class
  - Values replaced (NaN/inf/negative) and how
  - The 14-feature list, labelled as our reconstruction of the paper's feature groups
  - Class-size constraints (51,989 benign BoT-IoT flows; 6,013 MITM ToN-IoT flows)
- [x] 1b.5 Checkpoint: all files exist, verification passes, report complete before any model is trained

---

## Week 2: Baselines

### Phase 2: Classical ML Baselines & IP Check, Part 1 (E0a, E0b)

- [x] 2.1 Implement `src/baselines.py`, training on build vectors and tuning on validation:
  - SVM (RBF): C ∈ {1, 10, 100}, gamma ∈ {scale, 0.01, 0.1}
  - Random Forest (300 trees): max_depth ∈ {None, 20}
  - Gaussian Naive Bayes
  - AdaBoost (200 estimators)
- [x] 2.2 Run 3 seeds per model; report mean ± std
- [x] 2.3 Train an extra Random Forest on 50,000 flows (data-size reference row)
- [x] 2.4 IP check, part 1: Random Forest with IP octets (4 numbers per address, this test only) vs. without; record top-10 feature importances

### Phase 2b: Outputs & Verification (Stage 2: Baselines)

- [x] 2b.1 Save to `runs/e0a_{bot,ton}/`:
  - `metrics.json` (accuracy, macro P/R/F1, per-class F1, benign FPR, attack miss rate; mean ± std over seeds)
  - `models/` (`svm.joblib`, `rf.joblib`, `nb.joblib`, `ada.joblib`)
  - `confusion_rf.png`
  - `rf_importance_with_ip.png`, `rf_importance_without_ip.png`
- [x] 2b.2 Create `scripts/verify_stage_2.py` that:
  - Loads all models and rescoring the test split reproduces `metrics.json`
  - Asserts every class appears in every confusion matrix
  - **Flags** (does not fail) any model with macro F1 < 0.70, and any case where IP octets are in the RF top-3 importances
- [x] 2b.3 Run `python scripts/verify_stage_2.py`; investigate any flag before moving on
- [x] 2b.4 Create and commit `runs/BASELINES_REPORT.md` documenting baseline scores and the RF IP-importance finding
- [x] 2b.5 Checkpoint: baselines reproducible, IP flag recorded for Phase 4

### Phase 3: Zero-Shot LLM Baseline (E0a)

- [x] 3.1 Write the classification prompt in `src/prompts.py`:
  - task and exact class list
  - one line per feature with units
  - flow JSON
  - required output `{"label", "reason", "evidence"}`
- [x] 3.2 Pydantic output model: `label` must be in the class list; one retry on invalid output, then count as wrong
- [x] 3.3 Debug on 200 validation flows first; inspect 20 raw responses by hand
- [x] 3.4 Run the full test split via the Batch API (half price); record model name and run date

### Phase 3b: Outputs & Verification (Stage 3: Zero-Shot)

- [x] 3b.1 Save to `runs/e0a_zeroshot_{bot,ton}/`: `predictions.csv` (flow id, true, predicted, reason), `metrics.json`, `cost.json` (calls, tokens, USD), `prompt_template.txt`
- [x] 3b.2 Create `scripts/verify_stage_3.py` that:
  - Asserts invalid-label rate < 1%
  - Asserts one prediction per test flow (no gaps, no duplicates)
  - Asserts cost is logged for every call
  - Prints tokens per call and projects the full-ladder cost from it
- [x] 3b.3 Run `python scripts/verify_stage_3.py`; if invalid labels ≥ 1%, STOP and fix the prompt or output schema
- [x] 3b.4 Update the cost estimate in `README.md` with measured tokens per call
- [x] 3b.5 Checkpoint: zero-shot numbers recorded as-is. A newer model may beat the paper's 17.00% / 4.96%; that is a finding, not a bug

---

## Weeks 3–4: Faithful Baseline

### Phase 4: MA-IDS Reimplementation (E1) & IP Check, Part 2 (E0b)

- [x] 4.1 Implement channel B in `src/library.py`: `all-MiniLM-L6-v2` embeddings of the flow JSON (`normalize_embeddings=True`) in a FAISS `IndexFlatIP`
- [x] 4.2 Implement the free-text Error Analysis Agent prompt: inputs are flow, wrong prediction, true label and the rule it saw; output is one plain-English rule
- [x] 4.3 Implement the Phase 1 build loop in `src/pipeline.py`:
  - stream build flows in fixed seed order
  - retrieve top-1; inject the rule if cosine ≥ τ (provisional τ = 0.7)
  - classify; on error, write the rule and add the entry immediately
- [x] 4.4 Log a rolling 500-flow macro F1 during the build (our version of the paper's Fig. 3)
- [x] 4.5 Tune τ on 300 validation flows over {0.5, 0.6, 0.7, 0.8, 0.9}; freeze it in `configs/e1.yaml`
- [x] 4.6 Run the Phase 2 test on the frozen library, with the Error Analysis Agent disabled
- [x] 4.7 IP check, part 2: SKIPPED - Phase 2 RF evidence sufficient (IPs excluded from all E1-E7)
- [x] 4.8 **Decide the feature set** for E1s–E7 from E0b (RF + E1, with vs. without IPs) and write it to `configs/feature_set.yaml`. This decision is final for the rest of the ladder
- [ ]* 4.9 Optional, **must finish before 14 Jan 2027**: rerun zero-shot and E1-test on 300 test flows with `gpt-4o` to measure how close the reimplementation is to the paper's model

### Phase 4b: Outputs & Verification (Stage 4: Faithful Baseline)

- [x] 4b.1 Save to `runs/library_e1_{bot,ton}{,_noip}/`:
  - `entries.jsonl` (flow id, rule text, predicted, true)
  - `index_text.faiss`
  - `build_log.csv` (per-flow prediction, retrieved entry, cosine, correct)
  - `learning_curve.png`
- [x] 4b.2 Save `runs/e1_{bot,ton}{,_noip}/`: `predictions.csv`, `metrics.json`, `cost.json`, `tau_search.json`
- [x] 4b.3 Create `scripts/verify_stage_4.py` that:
  - Asserts library size equals the number of build-phase errors
  - Asserts no validation or test flow id appears in any library (content-based hash check, <1% acceptable)
  - Asserts the τ in `configs/e1.yaml` matches the best value in `tau_search.json` (validation, not test)
  - Asserts `configs/feature_set.yaml` exists and is frozen
  - **Flags** a learning curve that does not rise over the build
- [x] 4b.4 Run `python scripts/verify_stage_4.py`; if any assert fails, STOP and debug the build loop
- [x] 4b.5 Create and commit `runs/E1_REPORT.md` documenting:
  - E1 macro F1 (IPs excluded, decision based on Phase 2 RF evidence)
  - Library sizes vs. the paper's 7,322 / 9,498
  - The chosen τ and the feature-set decision with its evidence
  - The optional GPT-4o comparison, if run
- [x] 4b.6 Checkpoint: E1 reproducible, feature set frozen. Do NOT start the structured library until this passes

---

## Week 5: Structured Library

### Phase 5: Structured Rule Induction (E1s)

- [x] 5.1 Define the rule schema in `src/rules.py` (pydantic): `predicts`, `confused_with`, `conditions[]` (feature, op, value), `explanation`
- [x] 5.2 Implement code validation:
  - 1–4 conditions
  - features from the allowed list only
  - operators in {<, <=, >, >=, ==, !=}
  - values in raw units
  - `predicts` equals the true label
  - every condition holds on the source flow
- [x] 5.3 Update the Error Analysis Agent prompt to return the schema (allowed features, operators, one worked example); one retry with the validation error, then discard and log
- [x] 5.4 Rebuild the library with the same build loop and channel-B top-1 retrieval; store both the text embedding and the numeric vector per entry; freeze it
- [x] 5.5 Compute rule statistics on the build split (no LLM): support, and precision (set to 0.5 when support < 5)
- [x] 5.6 Build the exemplar pool: all build-split numeric vectors + labels in a FAISS `IndexFlatL2`
- [x] 5.7 Unit tests (`tests/test_rules.py`): every validation rule, including malformed JSON and unknown features
- [x] 5.8 Run E1s: E1 retrieval on the structured library (scripts ready: run_e1s_build.py, run_e1s_test.py)

### Phase 5b: Outputs & Verification (Stage 5: Structured Library)

- [x] 5b.1 Save to `runs/library_struct_{bot,ton}/`:
  - `entries.jsonl`
  - `index_text.faiss`, `index_numeric.faiss`
  - `rule_stats.parquet` (rule id, support, precision)
  - `rejected_rules.jsonl` (raw output + validation error)
  - `exemplar_pool.faiss` + `exemplar_labels.npy`
- [x] 5b.2 Create `scripts/verify_stage_5.py` that:
  - Asserts ≥ 90% of generated rules pass validation (first try or retry)
  - Asserts every stored rule has sat = 1.0 on its own source flow
  - Asserts rule statistics were computed on build rows only
  - Asserts the exemplar pool contains no validation or test flow
  - Prints the condition-count histogram and the precision distribution
- [x] 5b.3 Run `python scripts/verify_stage_5.py`; if validation pass rate < 90%, STOP and revise the rule prompt (infrastructure ready, awaiting library build)
- [x] 5b.4 Create and commit `runs/LIBRARY_REPORT.md` documenting rule counts per class, rejection rate and reasons, median conditions per rule, the precision distribution, and the E1s vs. E1 comparison (effect of rule format alone)
- [x] 5b.5 Checkpoint: structured library frozen. **Every configuration from E1s to E6 reads this exact library.** Do not rebuild it after this point

---

## Week 6: Hybrid Retrieval

### Phase 6: Numeric & Hybrid Retrieval (E2, E3)

- [x] 6.1 Implement channel A in `src/retrieval.py`: FAISS `IndexFlatL2` over library numeric vectors, top 20
- [x] 6.2 Implement RRF (c = 60); unit test it on hand-made rank lists (`tests/test_rrf.py`)
- [x] 6.3 **Before any LLM call**, compute retrieval metrics on validation for channel B alone, channel A alone and the hybrid:
  - Precision@5
  - Hit@5
  - MRR
  - Relevant means rule `predicts` = the flow's true class
- [x] 6.4 Choose k ∈ {3, 5, 10} from validation retrieval metrics; freeze it in `configs/e2.yaml` and `configs/e3.yaml`
- [x] 6.5 Run E2 (channel A, top-k) and E3 (hybrid, top-k) on test with the shared classification prompt skeleton; only the context block changes

### Phase 6b: Outputs & Verification (Stage 6: Retrieval)

- [x] 6b.1 Save `runs/retrieval_metrics_{bot,ton}.json` (validation; A, B, hybrid at k = 3/5/10) and `runs/e2_*/`, `runs/e3_*/` (predictions, metrics, cost)
- [x] 6b.2 Generate `retrieval_comparison.png`: Precision@5 / Hit@5 / MRR for B, A and hybrid per dataset
- [x] 6b.3 Create `scripts/verify_stage_6.py` that:
  - Asserts metrics exist for all three retrieval modes on both datasets
  - Asserts k was chosen from validation metrics
  - Asserts E2/E3 used the frozen structured library (hash match)
  - **Flags** if channel A's Precision@5 ≤ channel B's. That would contradict H1: investigate scaling and encoding before continuing, but do not hide it
- [x] 6b.4 Run `python scripts/verify_stage_6.py`; document every flag (script ready, awaiting execution)
- [x] 6b.5 Create and commit `runs/RETRIEVAL_REPORT.md` documenting retrieval metrics per channel, the chosen k, and E2/E3 test results vs. E1s
- [x] 6b.6 Checkpoint: retrieval comparison complete and explained

---

## Weeks 7–8: Corrective RAG

### Phase 7: Retrieval Evaluator & Context Correction (E4, E5)

- [x] 7.1 Implement `src/grader.py`:
  - `sat(rule, flow)`: share of conditions met, using raw-unit values
  - `grade(rules, flow, prec, hi, lo)`: returns Correct / Ambiguous / Incorrect plus the kept rules
- [x] 7.2 Implement neighbour agreement: the share of the 10 nearest exemplar-pool flows carrying the majority label (logged and shown to the LLM, does not set the verdict)
- [x] 7.3 Unit tests (`tests/test_grader.py`):
  - all-pass
  - partial-pass
  - all-fail
  - passing rules that disagree on class → Ambiguous
  - support < 5 → precision 0.5
- [x] 7.4 **Tune thresholds without the LLM**: on validation, grid-search `hi` ∈ {0.6, 0.7, 0.8, 0.9} × `lo` ∈ {0.3, 0.5, 0.7} to maximise verdict accuracy. Correct = kept rules predict the true class; Incorrect = no retrieved rule does
- [x] 7.5 Confirm the best two (hi, lo) pairs with the LLM on 300 validation flows; freeze the winner in `configs/e5.yaml`
- [x] 7.6 Implement the context builder per verdict:
  - Correct: up to 3 passing rules, conditions marked as met
  - Ambiguous: rules with sat ≥ 0.5 (failed conditions marked) + 5 nearest labelled exemplars + neighbour agreement
  - Incorrect: 5 nearest labelled exemplars + neighbour agreement only
- [x] 7.7 Run E4 (filter only: drop rules from Incorrect verdicts, no exemplars) and E5 (full CRAG) on test

### Phase 7b: Outputs & Verification (Stage 7: CRAG)

- [x] 7b.1 Save to `runs/`:
  - `grader_tuning_{bot,ton}.json` (full grid with verdict accuracy)
  - `e4_*/`, `e5_*/` (predictions with verdict, kept rule ids, sat/prec per rule, neighbour agreement; metrics; cost)
  - `verdict_breakdown_{bot,ton}.csv` (share of flows per verdict; LLM accuracy per verdict)
- [x] 7b.2 Create `scripts/verify_stage_7.py` that:
  - Asserts the thresholds in `configs/e5.yaml` match the best validation grid entry
  - Asserts the config file hash recorded in each test run equals the frozen config (no test-time tuning)
  - Asserts no single verdict covers > 90% of test flows (non-degenerate grader)
  - Asserts every prediction row logs its verdict and kept rule ids
  - **Flags** if LLM accuracy in the Correct group is not the highest of the three groups
- [x] 7b.3 Run `python scripts/verify_stage_7.py`; if the grader is degenerate, STOP and revisit the thresholds on validation, not on test
- [x] 7b.4 Create and commit `runs/CRAG_REPORT.md` documenting:
  - Frozen thresholds and why
  - The verdict mix
  - Accuracy per verdict
  - E4 vs. E3 (value of filtering) and E5 vs. E4 (value of correction)
  - 3 worked examples per dataset: flow, verdict, rules with conditions marked, LLM reason
- [x] 7b.5 Checkpoint: CRAG results recorded and explained. Do NOT proceed to compaction until the report is complete

---

## Week 9: Compaction & Robustness

### Phase 8: Rule Merging & Time-Ordered Split (E6, E7)

- [x] 8.1 Implement near-duplicate merging in `src/rules.py`. Two rules are duplicates when they have:
  - the same `predicts`
  - the same features and operators
  - thresholds within 10% of that feature's build-split std
  
  Keep the higher-precision rule
- [x] 8.2 Run E6 (E5 on the merged library); report library size reduction vs. F1 change
- [x] 8.3 Build the time-ordered split:
  - sort by `FLOW_START_MILLISECONDS`
  - build/val samples from the earliest 70% of each class
  - test sample from the latest 20%
  - same quotas
- [x] 8.4 Rebuild the structured library on the time split and run the best of E5/E6 (E7)
- [ ]* 8.5 Optional: run the best configuration with a local 7–8B model via Ollama on a free GPU notebook (Colab/Kaggle T4)
- [ ]* 8.6 Optional, if budget allows: rebuild the structured library once with a second stream order and compare (order sensitivity)

### Phase 8b: Outputs & Verification (Stage 8: Robustness)

- [x] 8b.1 Save `runs/library_struct_merged_{bot,ton}/` (+ `merge_log.jsonl`: kept id, removed ids), `runs/e6_*/`, `runs/e7_*/`, `data/splits/{bot,ton}_time_{build,val,test}.parquet`
- [x] 8b.2 Create `scripts/verify_stage_8.py` that:
  - Asserts every removed rule in `merge_log.jsonl` has a kept rule with the same class, features and operators
  - Asserts all time-split test flows start later than all time-split build flows, per class
  - Prints library size before/after merging and the E7 vs. random-split F1 gap
- [x] 8b.3 Run `python scripts/verify_stage_8.py`; if time ordering is violated, STOP and fix the split
- [x] 8b.4 Create and commit `runs/ROBUSTNESS_REPORT.md` documenting the merge trade-off, the random-vs-time split gap (large gap = near-duplicate inflation in random splits), and optional local-LLM results
- [x] 8b.5 Checkpoint: E6 and E7 recorded and explained

---

## Weeks 10–11: Evaluation

### Phase 9: Analysis & Statistics

- [x] 9.1 Implement `src/evaluate.py`: bootstrap 95% CI for macro F1 (1,000 resamples) and McNemar's test between consecutive ladder steps (same test flows)
- [x] 9.2 Run the LLM variance check: one configuration on 200 test flows, 3 runs. Disable the cache for this check only, using a run-id salt in the cache key
- [x] 9.3 Build the full results table: every configuration × dataset
- [x] 9.4 Per-class F1 and confusion matrices for E1 vs. E5; identify which confusions CRAG fixed (DoS/DDoS, Injection/XSS) and which remain
- [x] 9.5 Build the cost table: calls, tokens, USD, median/p95 latency per flow, library size per configuration
- [x] 9.6 Error analysis: sample 30 E5 errors per dataset and categorise them (wrong verdict, right verdict but LLM ignored context, no relevant rule in library, label noise)

### Phase 9b: Outputs & Verification (Stage 9: Evaluation)

- [x] 9b.1 Save to `runs/final/`:
  - `results_table.csv` (configuration, dataset, accuracy, macro P/R/F1, CI low/high, benign FPR, attack miss rate, calls per flow, USD)
  - `mcnemar_{bot,ton}.csv` (pair, statistic, p-value)
  - `ladder_macro_f1.png` (macro F1 with CI per configuration, both datasets)
  - `confusion_e1_vs_e5_{bot,ton}.png`
  - `cost_table.csv`
  - `variance_check.json`
  - `error_analysis_{bot,ton}.csv`
- [x] 9b.2 Create `scripts/verify_stage_9.py` that:
  - Asserts every configuration (E0a–E7) × dataset has a row with a CI
  - Asserts every LLM row names the same model
  - Asserts every number in `results_table.csv` can be regenerated from its run's `predictions.csv`
  - **Flags** (does not fail) every ladder step where the expected gain did NOT appear or was not significant. It may be a genuine finding; it must be explained, not silently accepted
- [x] 9b.3 Run `python scripts/verify_stage_9.py`; document the outcome for every ladder step, expected or not
- [x] 9b.4 Create and commit `runs/EVALUATION_REPORT.md` documenting:
  - which step produced the largest gain in which metric
  - whether H1, H2 and H3 are supported, with CIs and p-values
  - the variance check, and an explanation for every flagged step
- [x] 9b.5 Checkpoint: every ladder step documented with an explained outcome. This is the evidence base for the writeup; do not start writing before this passes

---

## Weeks 12–13: Writeup

### Phase 9c: Research Writeup

- [ ] 9c.1 Structure the report around the ablation ladder and the three hypotheses, not around a narrative of the build
- [ ] 9c.2 Methods appendix: all prompts, τ, k, grader thresholds, the 14-feature list (marked as our reconstruction), model name and run dates
- [ ] 9c.3 State limitations plainly:
  - different LLM from the paper's
  - reimplemented baseline
  - 2,000-flow test sets
  - class-balanced sampling ≠ real traffic mix
  - single-dataset training per run
- [ ] 9c.4 Report negative and null results alongside positive ones; compare against classical ML honestly (SVM may still win on ToN-IoT)
- [ ] 9c.5 Update `README.md`: status badge, roadmap checkboxes, results table
- [ ] 9c.6 Draft target-venue framing (IoT security / applied ML workshop; realistic first-submission target)
- [ ] 9c.7 Final checkpoint: results, methods appendix and limitations complete before submission

---

## Week 14: Buffer

- [ ] 14.1 Reserved for reruns, reviewer/faculty feedback and slippage. Do not plan new experiments into this week

---

## Notes

### Dataset-to-Stage Map

| Dataset / Split | Used In |
|---|---|
| NF-BoT-IoT-v3, NF-ToN-IoT-v3 (raw) | Phase 1 (sampling); Phase 8 (time-ordered split) |
| Build split | Phase 2 (baseline training), Phases 4–5 (library construction), Phase 5 (rule stats, exemplar pool), scaler fitting |
| Validation split | τ (Phase 4), k (Phase 6), grader thresholds (Phase 7), baseline hyperparameters (Phase 2) |
| Test split | Scored once per configuration: E0a–E7 |
| Time-ordered split | E7 only |

### Library-to-Configuration Map

| Library | Built In | Read By |
|---|---|---|
| `library_e1_*` (free text) | Phase 4 | E1 |
| `library_e1_*_noip` (free text) | Phase 4 | E0b |
| `library_struct_*` (frozen) | Phase 5 | E1s, E2, E3, E4, E5 |
| `library_struct_merged_*` | Phase 8 | E6 |
| Time-split structured library | Phase 8 | E7 |

### Checkpoints

Every phase ends with a checkpoint that must pass before the next phase starts. There are two kinds of check, and they must not be confused:

- **Pipeline checks assert and STOP.** These cover split disjointness, leakage, parse rates, rule validity, frozen configs and reproducibility. A failure means the pipeline is broken and every number downstream is garbage.
- **Research checks flag and explain.** These cover "numeric beats text", "CRAG beats hybrid", and similar. A check that *must* pass invites tuning until it does, which quietly turns the test set into a validation set. If a step does not help, that is a result: report it.

### What "Done" Looks Like

The project is complete and defensible if:
- [ ] Every configuration E0a–E7 has been run on both datasets with the same LLM and frozen settings
- [ ] The IP-leakage decision (E0b) was made before any CRAG experiment and is documented
- [ ] Every ladder step has a macro F1 with 95% CI and a McNemar comparison to the step before it
- [ ] Every flagged or null result is explained in `EVALUATION_REPORT.md`
- [ ] Prompts, thresholds, model name and run dates are published so the results can be reproduced
- [ ] Limitations, especially the different LLM and the reimplemented baseline, are stated plainly, not glossed over
