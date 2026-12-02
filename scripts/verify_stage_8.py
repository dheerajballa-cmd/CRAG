#!/usr/bin/env python3
"""
Phase 8b Verification Script

Verifies Phase 8 (Rule Merging & Time-Ordered Split):
1. Every removed rule has a kept rule with same class, features, operators
2. All time-split test flows start later than build flows, per class
3. Prints library size before/after merging and E7 vs random-split F1 gap

Usage:
    python scripts/verify_stage_8.py --dataset bot
    python scripts/verify_stage_8.py --dataset both
"""

import argparse
import sys
from pathlib import Path
import json
import pandas as pd
from collections import defaultdict

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from structured_library import StructuredExperienceLibrary


def check_1_merge_validity(dataset: str) -> tuple[bool, str]:
    """Check that every removed rule has a kept rule with same class, features, operators"""
    
    merged_library_path = Path(f'runs/library_struct_merged_{dataset}')
    
    if not merged_library_path.exists():
        return False, f"Merged library not found: {merged_library_path}. Run scripts/merge_library.py first."
    
    merge_log_path = merged_library_path / "merge_log.jsonl"
    
    if not merge_log_path.exists():
        return False, f"Merge log not found: {merge_log_path}"
    
    # Load merge log
    merge_entries = []
    with open(merge_log_path) as f:
        for line in f:
            merge_entries.append(json.loads(line))
    
    if len(merge_entries) == 0:
        return True, "No merges performed (no near-duplicates found)"
    
    # Load original and merged libraries
    original_library_path = Path(f'runs/library_e1s_{dataset}')
    
    if not original_library_path.exists():
        return False, f"Original library not found: {original_library_path}"
    
    original_library = StructuredExperienceLibrary.load(str(original_library_path))
    merged_library = StructuredExperienceLibrary.load(str(merged_library_path))
    
    # Build lookups
    orig_entries = {e.flow_id: e.rule for e in original_library.get_all_entries()}
    merged_entries_dict = {e.flow_id: e.rule for e in merged_library.get_all_entries()}
    
    # Verify each merge
    invalid_merges = []
    
    for merge in merge_entries:
        kept_id = merge['kept_id']
        removed_id = merge['removed_id']
        
        # Check kept rule exists in merged library
        if kept_id not in merged_entries_dict:
            invalid_merges.append(f"Kept rule {kept_id} not found in merged library")
            continue
        
        # Check both rules exist in original library
        if kept_id not in orig_entries or removed_id not in orig_entries:
            invalid_merges.append(f"Merge entry references non-existent rule: kept={kept_id}, removed={removed_id}")
            continue
        
        kept_rule = orig_entries[kept_id]
        removed_rule = orig_entries[removed_id]
        
        # Verify same class
        if kept_rule.predicts != removed_rule.predicts:
            invalid_merges.append(
                f"Merge {kept_id}/{removed_id}: Different classes: {kept_rule.predicts} vs {removed_rule.predicts}"
            )
        
        # Verify same features and operators
        kept_features = sorted([(c.feature, c.operator) for c in kept_rule.conditions])
        removed_features = sorted([(c.feature, c.operator) for c in removed_rule.conditions])
        
        if kept_features != removed_features:
            invalid_merges.append(
                f"Merge {kept_id}/{removed_id}: Different features/operators"
            )
    
    if invalid_merges:
        return False, f"Invalid merges found:\n" + "\n".join(invalid_merges[:5])
    
    return True, f"All {len(merge_entries)} merges valid: kept rules match removed rules in class, features, operators"


def check_2_time_ordering(dataset: str) -> tuple[bool, str]:
    """Check that time-split test flows start later than build flows, per class"""
    
    # Check time splits exist
    splits_dir = Path('data/splits')
    build_path = splits_dir / f"{dataset}_time_build.parquet"
    test_path = splits_dir / f"{dataset}_time_test.parquet"
    
    if not build_path.exists():
        return False, f"Time-ordered build split not found: {build_path}. Run scripts/create_time_splits.py first."
    
    if not test_path.exists():
        return False, f"Time-ordered test split not found: {test_path}"
    
    # Load splits
    build_df = pd.read_parquet(build_path)
    test_df = pd.read_parquet(test_path)
    
    if 'FLOW_START_MILLISECONDS' not in build_df.columns:
        return False, "FLOW_START_MILLISECONDS not found in build split"
    
    if 'FLOW_START_MILLISECONDS' not in test_df.columns:
        return False, "FLOW_START_MILLISECONDS not found in test split"
    
    # Check per class
    from data import DataConfig
    config = DataConfig()
    ds_config = config.get_dataset_config(dataset)
    classes = ds_config['classes']
    
    violations = []
    class_gaps = []
    
    for class_name in classes:
        build_times = build_df[build_df['Attack'] == class_name]['FLOW_START_MILLISECONDS']
        test_times = test_df[test_df['Attack'] == class_name]['FLOW_START_MILLISECONDS']
        
        if len(build_times) == 0 or len(test_times) == 0:
            continue
        
        latest_build = build_times.max()
        earliest_test = test_times.min()
        
        # Check if test flows start later
        gap_ms = earliest_test - latest_build
        
        if gap_ms < 0:
            violations.append(
                f"{class_name}: Latest build ({latest_build}) > Earliest test ({earliest_test}), gap={gap_ms}ms"
            )
        else:
            class_gaps.append((class_name, gap_ms))
    
    if violations:
        return False, f"Time ordering violated:\n" + "\n".join(violations)
    
    # Report gaps
    gap_summary = ", ".join([f"{c}={g/1000:.1f}s" for c, g in class_gaps[:3]])
    
    return True, f"Time ordering valid for {len(class_gaps)} classes. Sample gaps: {gap_summary}"


def check_3_library_sizes_and_f1_gap(dataset: str) -> tuple[bool, str]:
    """Print library sizes and F1 gap (informational, doesn't fail)"""
    
    # Check libraries exist
    original_path = Path(f'runs/library_e1s_{dataset}')
    merged_path = Path(f'runs/library_struct_merged_{dataset}')
    
    if not original_path.exists():
        return True, f"Original library not found (not yet built). No comparison available."
    
    # Load original library
    original_library = StructuredExperienceLibrary.load(str(original_path))
    original_size = original_library.size()
    
    # Check if merged exists
    if merged_path.exists():
        merged_library = StructuredExperienceLibrary.load(str(merged_path))
        merged_size = merged_library.size()
        reduction = (original_size - merged_size) / original_size * 100
        
        merge_summary = f"Library size: {original_size} → {merged_size} (-{reduction:.1f}%)"
    else:
        merge_summary = f"Library size: {original_size} (merged library not yet built)"
    
    # Check E5/E7 metrics
    e5_path = Path(f'runs/e5_{dataset}')
    e7_path = Path(f'runs/e7_{dataset}_e5')
    
    e5_f1 = None
    e7_f1 = None
    
    if e5_path.exists():
        # Find latest metrics file
        metrics_files = list(e5_path.glob('metrics_*.json'))
        if metrics_files:
            latest_metrics = max(metrics_files, key=lambda p: p.stat().st_mtime)
            with open(latest_metrics) as f:
                e5_metrics = json.load(f)
                e5_f1 = e5_metrics.get('f1')
    
    if e7_path.exists():
        metrics_files = list(e7_path.glob('metrics_*.json'))
        if metrics_files:
            latest_metrics = max(metrics_files, key=lambda p: p.stat().st_mtime)
            with open(latest_metrics) as f:
                e7_metrics = json.load(f)
                e7_f1 = e7_metrics.get('f1')
    
    if e5_f1 is not None and e7_f1 is not None:
        f1_gap = (e5_f1 - e7_f1) * 100
        f1_summary = f" | E5 F1={e5_f1*100:.1f}%, E7 F1={e7_f1*100:.1f}%, Gap={f1_gap:+.1f}pp"
    else:
        f1_summary = " | E5/E7 not yet run"
    
    return True, merge_summary + f1_summary


def run_all_checks(dataset: str) -> dict:
    """Run all Phase 8b verification checks"""
    
    checks = [
        ("Merge validity (class, features, operators match)", check_1_merge_validity),
        ("Time ordering (test flows later than build)", check_2_time_ordering),
        ("Library sizes and F1 gap", check_3_library_sizes_and_f1_gap),
    ]
    
    results = {}
    
    print(f"\n{'='*70}")
    print(f"Phase 8b Verification: {dataset.upper()}")
    print(f"{'='*70}\n")
    
    all_passed = True
    
    for i, (name, check_fn) in enumerate(checks, 1):
        print(f"Check {i}/3: {name}...", end=' ')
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
    parser = argparse.ArgumentParser(description='Verify Phase 8b (Rule Merging & Time Splits)')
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
