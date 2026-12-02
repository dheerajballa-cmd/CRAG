#!/usr/bin/env python3
"""
Compare Confusion Matrices (Phase 9, Task 9.4)

Compares confusion matrices between configurations (typically E1 vs E5)
to identify which confusions CRAG fixed.

Usage:
    python scripts/compare_confusion_matrices.py --config1 e1 --config2 e5 --dataset bot
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.evaluate import compute_confusion_matrix, compare_confusion_matrices, per_class_metrics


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


def plot_confusion_matrices(comparison: dict, dataset: str, output_dir: Path):
    """Plot side-by-side confusion matrices."""
    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    
    # Plot CM1
    sns.heatmap(comparison['cm1'], annot=True, fmt='d', cmap='Blues', ax=axes[0])
    axes[0].set_title(f"{comparison['name1']}")
    axes[0].set_ylabel('True Label')
    axes[0].set_xlabel('Predicted Label')
    
    # Plot CM2
    sns.heatmap(comparison['cm2'], annot=True, fmt='d', cmap='Blues', ax=axes[1])
    axes[1].set_title(f"{comparison['name2']}")
    axes[1].set_ylabel('True Label')
    axes[1].set_xlabel('Predicted Label')
    
    # Plot Difference (CM2 - CM1)
    # Green = improvement (fewer errors), Red = regression (more errors)
    diff = comparison['diff']
    
    # Create custom colormap: negative (improvement) = green, positive (regression) = red
    vmax = max(abs(diff.values.min()), abs(diff.values.max()))
    vmin = -vmax
    
    sns.heatmap(diff, annot=True, fmt='d', cmap='RdYlGn_r', center=0, 
                vmin=vmin, vmax=vmax, ax=axes[2])
    axes[2].set_title(f"Difference ({comparison['name2']} - {comparison['name1']})")
    axes[2].set_ylabel('True Label')
    axes[2].set_xlabel('Predicted Label')
    
    plt.tight_layout()
    
    # Save
    output_path = output_dir / f"confusion_{comparison['name1']}_vs_{comparison['name2']}_{dataset}.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    
    print(f"  ✓ Saved: {output_path.name}")


def main():
    parser = argparse.ArgumentParser(
        description="Compare confusion matrices between configurations"
    )
    parser.add_argument(
        "--config1",
        default="e1",
        help="First configuration (default: e1)"
    )
    parser.add_argument(
        "--config2",
        default="e5",
        help="Second configuration (default: e5)"
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["bot", "ton", "both"],
        help="Dataset(s) to compare"
    )
    
    args = parser.parse_args()
    
    datasets = ['bot', 'ton'] if args.dataset == 'both' else [args.dataset]
    
    root = Path(__file__).parent.parent
    output_dir = root / "runs" / "final"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    for dataset in datasets:
        print("\n" + "=" * 80)
        print(f"CONFUSION MATRIX COMPARISON: {dataset.upper()}")
        print(f"{args.config1} vs {args.config2}")
        print("=" * 80)
        
        # Load predictions
        dir1 = root / "runs" / f"{args.config1}_{dataset}"
        dir2 = root / "runs" / f"{args.config2}_{dataset}"
        
        df1 = load_predictions(dir1)
        df2 = load_predictions(dir2)
        
        if df1 is None:
            print(f"ERROR: {args.config1} not found at {dir1}")
            continue
        
        if df2 is None:
            print(f"ERROR: {args.config2} not found at {dir2}")
            continue
        
        # Handle dropped flows
        if 'dropped' in df1.columns:
            df1 = df1[df1['dropped'] == False].copy()
        if 'dropped' in df2.columns:
            df2 = df2[df2['dropped'] == False].copy()
        
        # Align on flow_id
        merged = df1[['flow_id', 'true_label', 'predicted_label']].merge(
            df2[['flow_id', 'true_label', 'predicted_label']],
            on='flow_id',
            suffixes=('_1', '_2')
        )
        
        y_true = merged['true_label_1'].values
        y_pred1 = merged['predicted_label_1'].values
        y_pred2 = merged['predicted_label_2'].values
        
        print(f"\nAligned flows: {len(y_true)}")
        
        # Compare confusion matrices
        comparison = compare_confusion_matrices(
            y_true, y_pred1, y_pred2,
            name1=args.config1,
            name2=args.config2
        )
        
        # Print improvements
        print(f"\n{len(comparison['improvements'])} Improvements (fewer errors in {args.config2}):")
        for imp in comparison['improvements'][:10]:  # Top 10
            print(f"  {imp['true_class']:15s} → {imp['pred_class']:15s}: "
                  f"{imp['cm1']:3d} → {imp['cm2']:3d} ({imp['delta']:+3d})")
        
        # Print regressions
        print(f"\n{len(comparison['regressions'])} Regressions (more errors in {args.config2}):")
        for reg in comparison['regressions'][:10]:  # Top 10
            print(f"  {reg['true_class']:15s} → {reg['pred_class']:15s}: "
                  f"{reg['cm1']:3d} → {reg['cm2']:3d} ({reg['delta']:+3d})")
        
        # Compute per-class F1
        print(f"\nPer-Class F1 Comparison:")
        
        from src.evaluate import per_class_metrics
        
        metrics1 = per_class_metrics(y_true, y_pred1)
        metrics2 = per_class_metrics(y_true, y_pred2)
        
        merged_metrics = metrics1.merge(
            metrics2,
            on='class',
            suffixes=('_1', '_2')
        )
        
        merged_metrics['f1_delta'] = merged_metrics['f1_2'] - merged_metrics['f1_1']
        
        print()
        print(f"  {'Class':15s} | {args.config1:^8s} | {args.config2:^8s} | Delta")
        print("  " + "-" * 60)
        
        for _, row in merged_metrics.iterrows():
            print(f"  {row['class']:15s} | {row['f1_1']*100:7.1f}% | {row['f1_2']*100:7.1f}% | {row['f1_delta']*100:+6.1f}pp")
        
        # Plot confusion matrices
        print("\nGenerating plots...")
        plot_confusion_matrices(comparison, dataset, output_dir)
        
        print()
    
    print("=" * 80)
    print("CONFUSION MATRIX COMPARISON COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()
