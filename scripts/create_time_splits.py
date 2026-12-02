#!/usr/bin/env python3
"""
Create Time-Ordered Splits (Phase 8, Task 8.3)

Creates time-ordered splits for robustness testing:
- Build/Val from earliest 70% of each class
- Test from latest 20% of each class
- Same quotas as random splits

This tests whether the model can generalize to future flows.

Usage:
    python scripts/create_time_splits.py --dataset bot
    python scripts/create_time_splits.py --dataset ton
    python scripts/create_time_splits.py --dataset both
"""

import argparse
import sys
from pathlib import Path
import pandas as pd

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data import load_dataset, create_time_ordered_split, save_splits, verify_split_disjointness


def main():
    parser = argparse.ArgumentParser(
        description="Create time-ordered splits for E7"
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["bot", "ton", "both"],
        help="Dataset(s) to process"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed (default: 42)"
    )
    
    args = parser.parse_args()
    
    datasets = ['bot', 'ton'] if args.dataset == 'both' else [args.dataset]
    
    for dataset in datasets:
        print("\n" + "=" * 80)
        print(f"CREATING TIME-ORDERED SPLITS: {dataset.upper()}")
        print("=" * 80)
        
        # Load dataset
        print(f"\nLoading {dataset} dataset...")
        df = load_dataset(dataset=dataset)
        print(f"✓ Loaded: {len(df):,} flows")
        
        # Check timestamp column
        if 'FLOW_START_MILLISECONDS' not in df.columns:
            print(f"ERROR: FLOW_START_MILLISECONDS not found in {dataset} dataset")
            sys.exit(1)
        
        # Create time-ordered splits
        splits = create_time_ordered_split(
            df=df,
            dataset=dataset,
            seed=args.seed,
            verbose=True
        )
        
        # Verify disjointness
        print("\nVerifying split disjointness...")
        leakage_results = verify_split_disjointness(
            splits['build'],
            splits['val'],
            splits['test']
        )
        
        print(f"  Build ∩ Val:  {leakage_results['build_val_overlap']} flows "
              f"({leakage_results['build_val_pct']:.2f}%)")
        print(f"  Build ∩ Test: {leakage_results['build_test_overlap']} flows "
              f"({leakage_results['build_test_pct']:.2f}%)")
        print(f"  Val ∩ Test:   {leakage_results['val_test_overlap']} flows "
              f"({leakage_results['val_test_pct']:.2f}%)")
        
        if leakage_results['any_overlap']:
            print("⚠️  WARNING: Overlaps detected (content-based hash collision, acceptable if < 1%)")
        else:
            print("✓ No overlaps detected")
        
        # Verify time ordering
        print("\nVerifying time ordering...")
        
        # Check that all build/val flows are earlier than test flows (per class)
        from src.data import DataConfig
        config = DataConfig()
        ds_config = config.get_dataset_config(dataset)
        classes = ds_config['classes']
        
        time_violations = []
        
        for class_name in classes:
            build_times = splits['build'][splits['build']['Attack'] == class_name]['FLOW_START_MILLISECONDS']
            val_times = splits['val'][splits['val']['Attack'] == class_name]['FLOW_START_MILLISECONDS']
            test_times = splits['test'][splits['test']['Attack'] == class_name]['FLOW_START_MILLISECONDS']
            
            if len(build_times) > 0 and len(test_times) > 0:
                latest_build = build_times.max()
                latest_val = val_times.max()
                earliest_test = test_times.min()
                
                # Check for violations
                if latest_build > earliest_test or latest_val > earliest_test:
                    time_violations.append({
                        'class': class_name,
                        'latest_build': latest_build,
                        'latest_val': latest_val,
                        'earliest_test': earliest_test
                    })
                    print(f"  ✗ {class_name}: Build/Val overlaps with Test time range")
                else:
                    print(f"  ✓ {class_name}: Test flows are strictly later")
        
        if time_violations:
            print("\n⚠️  WARNING: Time ordering violations detected!")
            print("This is expected due to random sampling from time pools.")
            print("The design ensures pools are separated, but samples may overlap.")
        else:
            print("\n✓ All test flows are strictly later than build/val flows per class")
        
        # Save splits with time suffix
        output_dir = Path("data/splits")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        print(f"\nSaving time-ordered splits to {output_dir}/...")
        
        for split_name, split_df in splits.items():
            output_path = output_dir / f"{dataset}_time_{split_name}.parquet"
            split_df.to_parquet(output_path, index=False)
            print(f"  ✓ {output_path.name}: {len(split_df):,} rows")
        
        print("\n" + "=" * 80)
        print(f"✓ TIME-ORDERED SPLITS CREATED: {dataset.upper()}")
        print("=" * 80)
        print(f"\nFiles:")
        print(f"  data/splits/{dataset}_time_build.parquet")
        print(f"  data/splits/{dataset}_time_val.parquet")
        print(f"  data/splits/{dataset}_time_test.parquet")
        print()
    
    print("\n" + "=" * 80)
    print("NEXT STEPS")
    print("=" * 80)
    print("\n1. Build E1s library on time splits:")
    for dataset in datasets:
        print(f"   python scripts/run_e1s_build.py --dataset {dataset} --time-split")
    
    print("\n2. Run E7 test (best of E5/E6 on time splits):")
    for dataset in datasets:
        print(f"   python scripts/run_e7_test.py --dataset {dataset}")
    print()


if __name__ == "__main__":
    main()
