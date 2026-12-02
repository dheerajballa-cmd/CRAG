#!/usr/bin/env python3
"""
McNemar's Statistical Tests (Phase 9, Task 9.1)

Performs McNemar's test between consecutive ladder steps to determine
if performance differences are statistically significant.

Usage:
    python scripts/run_mcnemar_tests.py --dataset bot
    python scripts/run_mcnemar_tests.py --dataset ton
    python scripts/run_mcnemar_tests.py --dataset both
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import json

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.evaluate import mcnemar_test


def load_predictions(run_dir: Path) -> pd.DataFrame:
    """Load most recent predictions file."""
    if not run_dir.exists():
        return None
    
    pred_files = list(run_dir.glob('predictions_*.parquet')) + list(run_dir.glob('predictions.csv'))
    
    if not pred_files:
        return None
    
    latest_file = max(pred_files, key=lambda p: p.stat().st_mtime)
    
    if latest_file.suffix == '.parquet':
        return pd.read_parquet(latest_file)
    else:
        return pd.read_csv(latest_file)


def align_predictions(df1: pd.DataFrame, df2: pd.DataFrame) -> tuple:
    """
    Align two prediction DataFrames to same test flows.
    
    Returns:
        (y_true, y_pred1, y_pred2) all aligned to same flow IDs
    """
    # Merge on flow_id
    merged = df1.merge(
        df2,
        on='flow_id',
        suffixes=('_1', '_2')
    )
    
    # Extract aligned arrays
    y_true = merged['true_label_1'].values  # Should be same as true_label_2
    y_pred1 = merged['predicted_label_1'].values
    y_pred2 = merged['predicted_label_2'].values
    
    return y_true, y_pred1, y_pred2


def main():
    parser = argparse.ArgumentParser(
        description="Run McNemar's tests between consecutive configurations"
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["bot", "ton", "both"],
        help="Dataset(s) to process"
    )
    
    args = parser.parse_args()
    
    datasets = ['bot', 'ton'] if args.dataset == 'both' else [args.dataset]
    
    root = Path(__file__).parent.parent
    
    # Configuration pairs to test
    pairs = [
        ('e0a_zeroshot', 'e1'),     # Zero-shot vs MA-IDS
        ('e1', 'e1s'),               # Free text vs Structured
        ('e1s', 'e2'),               # Text vs Numeric retrieval
        ('e2', 'e3'),                # Numeric vs Hybrid
        ('e3', 'e4'),                # Hybrid vs Filter only
        ('e4', 'e5'),                # Filter vs Full CRAG
        ('e5', 'e6'),                # Original vs Merged library
        ('e5', 'e7'),                # Random vs Time split (use e7_e5)
    ]
    
    for dataset in datasets:
        print("\n" + "=" * 80)
        print(f"McNEMAR'S TESTS: {dataset.upper()}")
        print("=" * 80)
        
        results = []
        
        for config1, config2 in pairs:
            print(f"\n{config1} vs {config2}...")
            
            # Load predictions
            if config1 == 'e0a_zeroshot':
                dir1 = root / "runs" / f"e0a_zeroshot_{dataset}"
            elif config1 == 'e7':
                dir1 = root / "runs" / f"e7_{dataset}_e5"
            else:
                dir1 = root / "runs" / f"{config1}_{dataset}"
            
            if config2 == 'e0a_zeroshot':
                dir2 = root / "runs" / f"e0a_zeroshot_{dataset}"
            elif config2 == 'e7':
                dir2 = root / "runs" / f"e7_{dataset}_e5"
            else:
                dir2 = root / "runs" / f"{config2}_{dataset}"
            
            df1 = load_predictions(dir1)
            df2 = load_predictions(dir2)
            
            if df1 is None:
                print(f"  ⚠️  {config1} not run, skipping")
                continue
            
            if df2 is None:
                print(f"  ⚠️  {config2} not run, skipping")
                continue
            
            # Handle dropped flows
            if 'dropped' in df1.columns:
                df1 = df1[df1['dropped'] == False].copy()
            if 'dropped' in df2.columns:
                df2 = df2[df2['dropped'] == False].copy()
            
            # Align predictions
            try:
                y_true, y_pred1, y_pred2 = align_predictions(df1, df2)
            except Exception as e:
                print(f"  ✗ Failed to align predictions: {e}")
                continue
            
            # Run McNemar's test
            test_result = mcnemar_test(y_true, y_pred1, y_pred2, continuity=True)
            
            # Print results
            print(f"  Statistic: {test_result['statistic']:.4f}")
            print(f"  P-value:   {test_result['p_value']:.4f}")
            print(f"  Significant: {'YES' if test_result['significant'] else 'NO'} (α=0.05)")
            print(f"  Contingency: 00={test_result['n_00']}, 01={test_result['n_01']}, " +
                  f"10={test_result['n_10']}, 11={test_result['n_11']}")
            
            # Add to results
            results.append({
                'dataset': dataset,
                'config1': config1,
                'config2': config2,
                'statistic': test_result['statistic'],
                'p_value': test_result['p_value'],
                'significant': test_result['significant'],
                'n_00': test_result['n_00'],
                'n_01': test_result['n_01'],
                'n_10': test_result['n_10'],
                'n_11': test_result['n_11'],
                'n_total': len(y_true)
            })
        
        if len(results) == 0:
            print("\n⚠️  No comparisons available for this dataset")
            continue
        
        # Save results
        output_dir = root / "runs" / "final"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        output_path = output_dir / f"mcnemar_{dataset}.csv"
        results_df = pd.DataFrame(results)
        results_df.to_csv(output_path, index=False)
        
        print(f"\n✓ Results saved to {output_path}")
        
        # Summary
        significant_count = results_df['significant'].sum()
        total_count = len(results_df)
        
        print(f"\n{significant_count}/{total_count} comparisons are statistically significant (α=0.05)")
    
    print("\n" + "=" * 80)
    print("MCNEMAR'S TESTS COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()
