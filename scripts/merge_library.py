#!/usr/bin/env python3
"""
Merge Near-Duplicate Rules (Phase 8, Task 8.1)

Implements near-duplicate detection and merging for structured rule library.
Two rules are duplicates when they have:
- Same `predicts` class
- Same features and operators
- Thresholds within 10% of feature's build-split std

Keeps the higher-precision rule from each duplicate group.

Usage:
    python scripts/merge_library.py --dataset bot
    python scripts/merge_library.py --dataset ton
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import numpy as np
import json
from tqdm import tqdm

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.structured_library import StructuredExperienceLibrary
from src.rules import merge_near_duplicate_rules
from src.data import load_splits


def compute_feature_stds(dataset: str) -> dict:
    """
    Compute standard deviations for each feature from build split.
    
    Args:
        dataset: 'bot' or 'ton'
    
    Returns:
        Dict mapping feature name to its standard deviation
    """
    splits = load_splits(dataset=dataset)
    build_df = splits['build']
    
    # Numeric features
    numeric_features = [
        'IPV4_SRC_ADDR', 'L4_SRC_PORT', 'IPV4_DST_ADDR', 'L4_DST_PORT',
        'PROTOCOL', 'L7_PROTO', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS',
        'OUT_PKTS', 'TCP_FLAGS', 'FLOW_DURATION_MILLISECONDS',
        'MIN_IP_PKT_LEN', 'MAX_IP_PKT_LEN'
    ]
    
    feature_stds = {}
    for feature in numeric_features:
        if feature in build_df.columns:
            # Compute std, handling NaNs and infs
            values = build_df[feature].replace([np.inf, -np.inf], np.nan).dropna()
            if len(values) > 0:
                feature_stds[feature] = float(values.std())
            else:
                feature_stds[feature] = 1.0
        else:
            feature_stds[feature] = 1.0
    
    return feature_stds


def main():
    parser = argparse.ArgumentParser(
        description="Merge near-duplicate rules in structured library"
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["bot", "ton"],
        help="Dataset to process"
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.10,
        help="Threshold percentage for near-duplicate detection (default: 0.10 = 10%%)"
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("LIBRARY MERGING: NEAR-DUPLICATE REMOVAL")
    print("=" * 80)
    print(f"Dataset: {args.dataset}")
    print(f"Threshold: {args.threshold * 100:.1f}% of feature std")
    print()
    
    # Paths
    root = Path(__file__).parent.parent
    library_path = root / "runs" / f"library_e1s_{args.dataset}"
    output_path = root / "runs" / f"library_struct_merged_{args.dataset}"
    
    # Check library exists
    if not library_path.exists():
        print(f"ERROR: Library not found at {library_path}")
        print(f"Run: python scripts/run_e1s_build.py --dataset {args.dataset}")
        sys.exit(1)
    
    # Load library
    print(f"Loading library from {library_path}...")
    library = StructuredExperienceLibrary.load(str(library_path))
    print(f"✓ Library loaded: {library.size()} rules")
    
    # Load rule stats
    stats_path = library_path / "rule_stats.parquet"
    if not stats_path.exists():
        print(f"ERROR: Rule stats not found at {stats_path}")
        sys.exit(1)
    
    rule_stats = pd.read_parquet(stats_path)
    rule_stats = rule_stats.set_index('flow_id')
    print(f"✓ Rule stats loaded: {len(rule_stats)} rules")
    print()
    
    # Compute feature stds
    print("Computing feature standard deviations from build split...")
    feature_stds = compute_feature_stds(args.dataset)
    print(f"✓ Feature stds computed for {len(feature_stds)} features")
    print()
    
    # Get all rules
    all_entries = library.get_all_entries()
    rules = [entry.rule for entry in all_entries]
    rule_ids = [entry.flow_id for entry in all_entries]
    
    print(f"Total rules before merging: {len(rules)}")
    print()
    
    # Merge near-duplicates
    print("Merging near-duplicate rules...")
    merge_result = merge_near_duplicate_rules(
        rules=rules,
        rule_ids=rule_ids,
        rule_stats=rule_stats,
        feature_stds=feature_stds,
        threshold_pct=args.threshold
    )
    
    print("=" * 80)
    print("MERGE RESULTS")
    print("=" * 80)
    print(f"Original rules:    {merge_result['stats']['original_count']}")
    print(f"Kept rules:        {merge_result['stats']['kept_count']}")
    print(f"Removed rules:     {merge_result['stats']['removed_count']}")
    print(f"Merge groups:      {merge_result['stats']['merge_groups']}")
    print(f"Reduction:         {merge_result['stats']['removed_count'] / merge_result['stats']['original_count'] * 100:.1f}%")
    print()
    
    # Create merged library
    print("Creating merged library...")
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Rebuild library with kept rules only
    from src.structured_library import ExperienceEntry
    import joblib
    
    merged_library = StructuredExperienceLibrary()
    
    # Add kept entries
    for kept_id in tqdm(merge_result['kept_ids'], desc="Adding kept rules"):
        # Find original entry
        for entry in all_entries:
            if entry.flow_id == kept_id:
                merged_library.add_entry(entry)
                break
    
    print(f"✓ Merged library created: {merged_library.size()} rules")
    print()
    
    # Save merged library
    print(f"Saving merged library to {output_path}...")
    merged_library.save(str(output_path))
    
    # Copy rule stats for kept rules only
    kept_stats = rule_stats.loc[merge_result['kept_ids']]
    kept_stats.to_parquet(output_path / "rule_stats.parquet")
    
    # Save merge log
    merge_log_path = output_path / "merge_log.jsonl"
    with open(merge_log_path, 'w') as f:
        for entry in merge_result['merge_log']:
            f.write(json.dumps(entry) + '\n')
    
    print(f"✓ Library saved")
    print(f"✓ Merge log saved: {len(merge_result['merge_log'])} merges")
    print()
    
    # Save merge summary
    summary = {
        'dataset': args.dataset,
        'threshold_pct': args.threshold,
        'original_library_path': str(library_path),
        'merged_library_path': str(output_path),
        'stats': merge_result['stats'],
        'merge_count': len(merge_result['merge_log'])
    }
    
    summary_path = output_path / "merge_summary.json"
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=2)
    
    print(f"✓ Summary saved to {summary_path}")
    print()
    
    print("=" * 80)
    print("NEXT STEPS")
    print("=" * 80)
    print("\n1. Run E6 test (E5 on merged library):")
    print(f"   python scripts/run_e6_test.py --dataset {args.dataset}")
    print()


if __name__ == "__main__":
    main()
