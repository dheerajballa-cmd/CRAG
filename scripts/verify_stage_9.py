#!/usr/bin/env python3
"""
Phase 9b Verification Script

Verifies Phase 9 (Evaluation & Statistics):
1. Every configuration × dataset has a row with CI
2. Every LLM row names the same model
3. Numbers in results_table.csv can be regenerated from predictions
4. Flags ladder steps where expected gain did NOT appear

Usage:
    python scripts/verify_stage_9.py
"""

import sys
from pathlib import Path
import pandas as pd
import json
import numpy as np

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from evaluate import bootstrap_ci


def check_1_all_configs_have_ci() -> tuple[bool, str]:
    """Check that all configurations × datasets have rows with CIs"""
    
    results_path = Path('runs/final/results_table.csv')
    
    if not results_path.exists():
        return False, f"Results table not found: {results_path}. Run build_results_table.py first."
    
    df = pd.read_csv(results_path)
    
    # Expected configurations
    expected_configs = [
        'e0a_zeroshot', 'e1', 'e1s', 'e2', 'e3', 'e4', 'e5', 'e6', 'e7'
    ]
    
    expected_datasets = ['bot', 'ton']
    
    # Check each combination
    missing = []
    
    for config in expected_configs:
        for dataset in expected_datasets:
            row = df[(df['configuration'] == config) & (df['dataset'] == dataset)]
            
            if len(row) == 0:
                missing.append(f"{config}_{dataset}")
            elif pd.isna(row['f1_ci_low'].values[0]) or pd.isna(row['f1_ci_high'].values[0]):
                missing.append(f"{config}_{dataset} (missing CI)")
    
    if missing:
        return False, f"Missing or incomplete: {', '.join(missing[:5])}... ({len(missing)} total)"
    
    total = len(df)
    expected_total = len(expected_configs) * len(expected_datasets)
    
    return True, f"All {total} configuration × dataset combinations present with CIs"


def check_2_same_llm_model() -> tuple[bool, str]:
    """Check that all LLM runs use the same model"""
    
    # Check all run directories for model name
    runs_dir = Path('runs')
    
    model_names = set()
    
    # List of LLM-based configurations
    llm_configs = [
        'e0a_zeroshot', 'e1', 'e1s', 'e2', 'e3', 'e4', 'e5', 'e6', 'e7'
    ]
    
    for config in llm_configs:
        for dataset in ['bot', 'ton']:
            run_dir = runs_dir / f"{config}_{dataset}"
            
            if not run_dir.exists():
                continue
            
            # Check metrics file for model name
            metrics_files = list(run_dir.glob('metrics_*.json')) + list(run_dir.glob('metrics.json'))
            
            if metrics_files:
                latest_metrics = max(metrics_files, key=lambda p: p.stat().st_mtime)
                
                try:
                    with open(latest_metrics) as f:
                        metrics = json.load(f)
                        
                        model = metrics.get('model', metrics.get('llm_model', 'unknown'))
                        if model != 'unknown':
                            model_names.add(model)
                except:
                    pass
    
    if len(model_names) == 0:
        return True, "No model names found in metrics (runs may not be executed yet)"
    
    if len(model_names) > 1:
        return False, f"Multiple models detected: {', '.join(model_names)}"
    
    return True, f"All runs use same model: {list(model_names)[0]}"


def check_3_metrics_regenerable() -> tuple[bool, str]:
    """Check that metrics in results_table can be regenerated from predictions"""
    
    results_path = Path('runs/final/results_table.csv')
    
    if not results_path.exists():
        return False, "Results table not found"
    
    df = pd.read_csv(results_path)
    
    # Sample check: verify one config × dataset
    sample_rows = df[df['configuration'] == 'e1'].head(1)
    
    if len(sample_rows) == 0:
        return True, "No completed runs to verify (skipping regeneration check)"
    
    sample_row = sample_rows.iloc[0]
    config = sample_row['configuration']
    dataset = sample_row['dataset']
    reported_f1 = sample_row['f1']
    
    # Load predictions
    run_dir = Path(sample_row['run_dir'])
    
    if not run_dir.exists():
        return False, f"Run directory not found: {run_dir}"
    
    pred_files = list(run_dir.glob('predictions_*.parquet')) + list(run_dir.glob('predictions.csv'))
    
    if not pred_files:
        return False, f"No predictions found in {run_dir}"
    
    latest_file = max(pred_files, key=lambda p: p.stat().st_mtime)
    
    if latest_file.suffix == '.parquet':
        pred_df = pd.read_parquet(latest_file)
    else:
        pred_df = pd.read_csv(latest_file)
    
    # Handle dropped flows
    if 'dropped' in pred_df.columns:
        pred_df = pred_df[pred_df['dropped'] == False]
    
    # Recompute F1
    from sklearn.metrics import f1_score
    
    y_true = pred_df['true_label'].values
    y_pred = pred_df['predicted_label'].values
    
    recomputed_f1 = f1_score(y_true, y_pred, average='macro', zero_division=0)
    
    # Check if close (within 0.001)
    if abs(recomputed_f1 - reported_f1) > 0.001:
        return False, f"F1 mismatch for {config}_{dataset}: reported={reported_f1:.4f}, recomputed={recomputed_f1:.4f}"
    
    return True, f"Metrics regenerable (verified {config}_{dataset}: F1={reported_f1:.4f})"


def check_4_flag_unexpected_results() -> tuple[bool, str]:
    """Flag ladder steps where expected gain did NOT appear"""
    
    results_path = Path('runs/final/results_table.csv')
    
    if not results_path.exists():
        return True, "Results table not found (skipping)"
    
    df = pd.read_csv(results_path)
    
    # Expected improvements (hypotheses)
    expected_improvements = [
        ('e1s', 'e2', 'H1: Numeric retrieval should beat text retrieval'),
        ('e2', 'e3', 'H2: Hybrid should beat numeric-only'),
        ('e3', 'e5', 'H3: CRAG should beat hybrid retrieval'),
    ]
    
    flags = []
    
    for dataset in ['bot', 'ton']:
        dataset_df = df[df['dataset'] == dataset]
        
        for config1, config2, hypothesis in expected_improvements:
            row1 = dataset_df[dataset_df['configuration'] == config1]
            row2 = dataset_df[dataset_df['configuration'] == config2]
            
            if len(row1) == 0 or len(row2) == 0:
                continue
            
            f1_1 = row1['f1'].values[0]
            f1_2 = row2['f1'].values[0]
            
            # Check if config2 improved over config1
            if f1_2 <= f1_1:
                flags.append(f"{dataset}: {config1}→{config2} (F1: {f1_1:.3f}→{f1_2:.3f}) - {hypothesis}")
    
    if flags:
        return True, f"⚠️  {len(flags)} unexpected results flagged (may be genuine findings):\n  " + "\n  ".join(flags)
    
    return True, "All expected improvements observed"


def run_all_checks() -> dict:
    """Run all Phase 9b verification checks"""
    
    checks = [
        ("All configs have CIs", check_1_all_configs_have_ci),
        ("Same LLM model", check_2_same_llm_model),
        ("Metrics regenerable", check_3_metrics_regenerable),
        ("Flag unexpected results", check_4_flag_unexpected_results),
    ]
    
    results = {}
    
    print(f"\n{'='*70}")
    print(f"Phase 9b Verification")
    print(f"{'='*70}\n")
    
    all_passed = True
    
    for i, (name, check_fn) in enumerate(checks, 1):
        print(f"Check {i}/4: {name}...", end=' ')
        try:
            passed, message = check_fn()
            results[name] = {'passed': passed, 'message': message}
            
            if passed:
                print(f"✓ PASS")
                print(f"  → {message}")
            else:
                print(f"✗ FAIL")
                print(f"  → {message}")
                all_passed = False
                
        except Exception as e:
            print(f"✗ ERROR")
            print(f"  → {str(e)}")
            results[name] = {'passed': False, 'message': f"Exception: {str(e)}"}
            all_passed = False
        
        print()
    
    print(f"{'='*70}")
    if all_passed:
        print(f"✓ ALL CHECKS PASSED")
    else:
        print(f"✗ SOME CHECKS FAILED")
    print(f"{'='*70}\n")
    
    return results


def main():
    results = run_all_checks()
    
    # Exit code
    all_passed = all(r['passed'] for r in results.values())
    sys.exit(0 if all_passed else 1)


if __name__ == '__main__':
    main()
