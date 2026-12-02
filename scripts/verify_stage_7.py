#!/usr/bin/env python3
"""
Phase 7b Verification Script

Verifies CRAG implementation (Phases 7):
1. Grader thresholds match grid search results
2. Configuration hash integrity
3. Non-degenerate grader (verdicts distributed across all 3 categories)
4. Verdict logging completeness
5. Performance check: Correct accuracy should be highest (FLAG warning if not)

Usage:
    python scripts/verify_stage_7.py --dataset bot
    python scripts/verify_stage_7.py --dataset both
"""

import argparse
import sys
from pathlib import Path
import json
import hashlib
import pandas as pd
import yaml
from collections import Counter

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

def check_1_thresholds_match_grid(dataset: str) -> tuple[bool, str]:
    """Check that config thresholds match grid search results"""
    
    config_path = Path(f'configs/e5_{dataset}.yaml')
    grid_path = Path(f'runs/grader_tuning_{dataset}/threshold_grid_results.json')
    
    if not config_path.exists():
        return False, f"Config file missing: {config_path}"
    
    if not grid_path.exists():
        return False, f"Grid search results missing: {grid_path}"
    
    # Load config
    with open(config_path) as f:
        config = yaml.safe_load(f)
    
    # Load grid results
    with open(grid_path) as f:
        grid_results = json.load(f)
    
    if not grid_results:
        return False, "Grid search results empty"
    
    # Find best combination
    best = max(grid_results, key=lambda x: x['accuracy'])
    
    # Compare
    config_hi = config['grader']['hi']
    config_lo = config['grader']['lo']
    grid_hi = best['hi']
    grid_lo = best['lo']
    
    if config_hi != grid_hi or config_lo != grid_lo:
        return False, f"Threshold mismatch: config has hi={config_hi}, lo={config_lo} but grid search found best at hi={grid_hi}, lo={grid_lo}"
    
    return True, f"Thresholds match grid search results: hi={config_hi}, lo={config_lo} (accuracy={best['accuracy']:.3f})"


def check_2_config_hash_integrity(dataset: str) -> tuple[bool, str]:
    """Check that config hash matches the actual configuration"""
    
    config_path = Path(f'configs/e5_{dataset}.yaml')
    
    if not config_path.exists():
        return False, f"Config file missing: {config_path}"
    
    with open(config_path) as f:
        config = yaml.safe_load(f)
    
    # Reconstruct hash from critical parameters
    critical_params = {
        'hi': config['grader']['hi'],
        'lo': config['grader']['lo'],
        'library_path': config['library']['path'],
        'validation_size': config.get('validation_size', 1000)
    }
    
    # Compute hash
    hash_input = json.dumps(critical_params, sort_keys=True).encode()
    computed_hash = hashlib.sha256(hash_input).hexdigest()[:8]
    
    stored_hash = config.get('config_hash')
    
    if not stored_hash:
        return False, "Config hash missing in YAML"
    
    if computed_hash != stored_hash:
        return False, f"Hash mismatch: stored={stored_hash}, computed={computed_hash}"
    
    return True, f"Config hash verified: {stored_hash}"


def check_3_non_degenerate_grader(dataset: str) -> tuple[bool, str]:
    """Check that grader produces all 3 verdict types (not degenerate)"""
    
    # Look for most recent E4 test results (uses grader)
    results_dir = Path(f'runs/e4_{dataset}')
    
    if not results_dir.exists():
        return False, f"E4 results directory missing: {results_dir}. Run scripts/run_e4_test.py first."
    
    # Find most recent predictions file
    prediction_files = list(results_dir.glob('predictions_*.parquet'))
    if not prediction_files:
        return False, f"No prediction files found in {results_dir}"
    
    latest_file = max(prediction_files, key=lambda p: p.stat().st_mtime)
    
    # Load predictions
    df = pd.read_parquet(latest_file)
    
    if 'verdict' not in df.columns:
        return False, f"No 'verdict' column in predictions file"
    
    # Count verdicts
    verdict_counts = Counter(df['verdict'])
    
    # Check all 3 verdicts present
    expected_verdicts = {'Correct', 'Incorrect', 'Ambiguous'}
    actual_verdicts = set(verdict_counts.keys())
    
    if not expected_verdicts.issubset(actual_verdicts):
        missing = expected_verdicts - actual_verdicts
        return False, f"Degenerate grader: missing verdicts {missing}. Counts: {dict(verdict_counts)}"
    
    # Check no verdict is < 5% of total
    total = sum(verdict_counts.values())
    min_pct = min(verdict_counts.values()) / total
    
    if min_pct < 0.05:
        rare_verdict = min(verdict_counts, key=verdict_counts.get)
        return False, f"Near-degenerate grader: '{rare_verdict}' verdict appears in only {min_pct*100:.1f}% of cases. Counts: {dict(verdict_counts)}"
    
    # Format output
    summary = ', '.join([f"{v}={c} ({c/total*100:.1f}%)" for v, c in sorted(verdict_counts.items())])
    
    return True, f"Grader produces all 3 verdicts: {summary}"


def check_4_verdict_logging(dataset: str) -> tuple[bool, str]:
    """Check that verdict logging is complete (all flows have verdicts + reasoning)"""
    
    results_dir = Path(f'runs/e4_{dataset}')
    
    if not results_dir.exists():
        return False, f"E4 results directory missing: {results_dir}"
    
    # Find most recent predictions file
    prediction_files = list(results_dir.glob('predictions_*.parquet'))
    if not prediction_files:
        return False, f"No prediction files found in {results_dir}"
    
    latest_file = max(prediction_files, key=lambda p: p.stat().st_mtime)
    
    # Load predictions
    df = pd.read_parquet(latest_file)
    
    # Check required columns
    required = ['verdict', 'reasoning', 'agreement_score', 'num_neighbours']
    missing = [col for col in required if col not in df.columns]
    
    if missing:
        return False, f"Missing verdict columns: {missing}"
    
    # Check for null values
    null_counts = df[required].isnull().sum()
    
    if null_counts.any():
        problems = [f"{col}={null_counts[col]}" for col in required if null_counts[col] > 0]
        return False, f"Null values in verdict logging: {', '.join(problems)}"
    
    # Check reasoning is non-empty
    empty_reasoning = (df['reasoning'].str.len() == 0).sum()
    if empty_reasoning > 0:
        return False, f"{empty_reasoning} flows have empty reasoning strings"
    
    return True, f"Verdict logging complete for {len(df)} flows: all verdicts + reasoning present"


def check_5_correct_accuracy_highest(dataset: str) -> tuple[bool, str]:
    """Check that Correct verdict has highest accuracy (FLAG warning if not)"""
    
    results_dir = Path(f'runs/e4_{dataset}')
    
    if not results_dir.exists():
        return False, f"E4 results directory missing: {results_dir}"
    
    # Find most recent predictions file
    prediction_files = list(results_dir.glob('predictions_*.parquet'))
    if not prediction_files:
        return False, f"No prediction files found in {results_dir}"
    
    latest_file = max(prediction_files, key=lambda p: p.stat().st_mtime)
    
    # Load predictions
    df = pd.read_parquet(latest_file)
    
    if 'verdict' not in df.columns or 'is_correct' not in df.columns:
        return False, f"Missing required columns: verdict or is_correct"
    
    # Compute accuracy per verdict
    verdict_accuracy = {}
    for verdict in ['Correct', 'Incorrect', 'Ambiguous']:
        subset = df[df['verdict'] == verdict]
        if len(subset) == 0:
            verdict_accuracy[verdict] = 0.0
        else:
            verdict_accuracy[verdict] = subset['is_correct'].mean()
    
    # Check if Correct has highest accuracy
    correct_acc = verdict_accuracy['Correct']
    max_acc = max(verdict_accuracy.values())
    
    summary = ', '.join([f"{v}={acc:.3f}" for v, acc in sorted(verdict_accuracy.items())])
    
    if correct_acc < max_acc:
        # FLAG warning but don't fail
        highest_verdict = max(verdict_accuracy, key=verdict_accuracy.get)
        return True, f"⚠️  FLAG: 'Correct' verdict does NOT have highest accuracy! {summary}. Highest is '{highest_verdict}' at {max_acc:.3f}. This suggests grader thresholds may need retuning."
    
    return True, f"✓ 'Correct' verdict has highest accuracy: {summary}"


def run_all_checks(dataset: str) -> dict:
    """Run all Phase 7b verification checks"""
    
    checks = [
        ("Thresholds match grid search", check_1_thresholds_match_grid),
        ("Config hash integrity", check_2_config_hash_integrity),
        ("Non-degenerate grader", check_3_non_degenerate_grader),
        ("Verdict logging completeness", check_4_verdict_logging),
        ("Correct accuracy highest", check_5_correct_accuracy_highest),
    ]
    
    results = {}
    
    print(f"\n{'='*70}")
    print(f"Phase 7b Verification: {dataset.upper()}")
    print(f"{'='*70}\n")
    
    all_passed = True
    
    for i, (name, check_fn) in enumerate(checks, 1):
        print(f"Check {i}/5: {name}...", end=' ')
        try:
            passed, message = check_fn(dataset)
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
        print(f"✓ ALL CHECKS PASSED for {dataset}")
    else:
        print(f"✗ SOME CHECKS FAILED for {dataset}")
    print(f"{'='*70}\n")
    
    return results


def main():
    parser = argparse.ArgumentParser(description='Verify Phase 7b (CRAG implementation)')
    parser.add_argument('--dataset', required=True, choices=['bot', 'ton', 'both'],
                       help='Dataset to verify')
    
    args = parser.parse_args()
    
    if args.dataset == 'both':
        datasets = ['bot', 'ton']
    else:
        datasets = [args.dataset]
    
    all_results = {}
    
    for dataset in datasets:
        results = run_all_checks(dataset)
        all_results[dataset] = results
    
    # Overall summary
    print("\n" + "="*70)
    print("OVERALL SUMMARY")
    print("="*70)
    
    for dataset, results in all_results.items():
        total = len(results)
        passed = sum(1 for r in results.values() if r['passed'])
        print(f"\n{dataset.upper()}: {passed}/{total} checks passed")
        
        if passed < total:
            print("  Failed checks:")
            for name, result in results.items():
                if not result['passed']:
                    print(f"    - {name}")
    
    print()
    
    # Exit code
    all_passed = all(
        all(r['passed'] for r in results.values())
        for results in all_results.values()
    )
    
    sys.exit(0 if all_passed else 1)


if __name__ == '__main__':
    main()
