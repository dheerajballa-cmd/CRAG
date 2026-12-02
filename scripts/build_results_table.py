#!/usr/bin/env python3
"""
Build Full Results Table (Phase 9, Task 9.3)

Collects results from all E0a-E7 runs and builds a comprehensive table
with metrics, confidence intervals, and cost information.

Usage:
    python scripts/build_results_table.py --output runs/final/results_table.csv
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import json
import numpy as np
from typing import Dict, List

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.evaluate import bootstrap_ci, per_class_metrics, benign_fpr, attack_miss_rate


def load_predictions(run_dir: Path) -> pd.DataFrame:
    """Load most recent predictions file from a run directory."""
    if not run_dir.exists():
        return None
    
    # Find latest predictions file
    pred_files = list(run_dir.glob('predictions_*.parquet')) + list(run_dir.glob('predictions.csv'))
    
    if not pred_files:
        return None
    
    latest_file = max(pred_files, key=lambda p: p.stat().st_mtime)
    
    if latest_file.suffix == '.parquet':
        return pd.read_parquet(latest_file)
    else:
        return pd.read_csv(latest_file)


def load_metrics(run_dir: Path) -> Dict:
    """Load most recent metrics file from a run directory."""
    if not run_dir.exists():
        return None
    
    metrics_files = list(run_dir.glob('metrics_*.json')) + list(run_dir.glob('metrics.json'))
    
    if not metrics_files:
        return None
    
    latest_file = max(metrics_files, key=lambda p: p.stat().st_mtime)
    
    with open(latest_file) as f:
        return json.load(f)


def load_cost(run_dir: Path) -> Dict:
    """Load cost information from a run directory."""
    cost_path = run_dir / 'cost.json'
    
    if cost_path.exists():
        with open(cost_path) as f:
            return json.load(f)
    
    return {}


def process_configuration(
    config_name: str,
    dataset: str,
    root: Path
) -> Dict:
    """
    Process a single configuration and extract all metrics.
    
    Args:
        config_name: Configuration name (e0a_zeroshot, e1, e1s, e2, e3, e4, e5, e6, e7)
        dataset: 'bot' or 'ton'
        root: Project root directory
    
    Returns:
        Dict with all metrics, or None if configuration not run
    """
    # Determine run directory
    if config_name == 'e0a_zeroshot':
        run_dir = root / "runs" / f"e0a_zeroshot_{dataset}"
    elif config_name == 'e7':
        # E7 has subdirectories for e5/e6 configs
        run_dir_e5 = root / "runs" / f"e7_{dataset}_e5"
        run_dir_e6 = root / "runs" / f"e7_{dataset}_e6"
        # Try e5 first
        if run_dir_e5.exists():
            run_dir = run_dir_e5
        elif run_dir_e6.exists():
            run_dir = run_dir_e6
        else:
            return None
    else:
        run_dir = root / "runs" / f"{config_name}_{dataset}"
    
    # Load predictions
    pred_df = load_predictions(run_dir)
    
    if pred_df is None:
        return None
    
    # Handle dropped flows (E4, E5, E6, E7 may drop Incorrect verdicts)
    if 'dropped' in pred_df.columns:
        pred_df = pred_df[pred_df['dropped'] == False].copy()
    
    if len(pred_df) == 0:
        return None
    
    # Extract labels
    y_true = pred_df['true_label'].values
    y_pred = pred_df['predicted_label'].values
    
    # Compute bootstrap CI for macro F1
    f1_ci = bootstrap_ci(y_true, y_pred, metric='f1_macro', n_bootstraps=1000)
    
    # Compute other metrics
    from sklearn.metrics import accuracy_score, precision_recall_fscore_support
    
    accuracy = accuracy_score(y_true, y_pred)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average='macro', zero_division=0
    )
    
    # Compute benign FPR and attack miss rate
    fpr = benign_fpr(y_true, y_pred, benign_label='Benign')
    miss_rate = attack_miss_rate(y_true, y_pred, benign_label='Benign')
    
    # Load metrics for additional info
    metrics = load_metrics(run_dir)
    cost = load_cost(run_dir)
    
    # Compute calls per flow and cost
    test_size = len(pred_df)
    total_calls = cost.get('total_calls', 0) if cost else 0
    total_usd = cost.get('total_usd', 0.0) if cost else 0.0
    
    calls_per_flow = total_calls / test_size if test_size > 0 else 0
    usd_per_flow = total_usd / test_size if test_size > 0 else 0.0
    
    return {
        'configuration': config_name,
        'dataset': dataset,
        'test_size': test_size,
        'accuracy': accuracy,
        'precision': precision,
        'recall': recall,
        'f1': f1,
        'f1_ci_low': f1_ci['ci_low'],
        'f1_ci_high': f1_ci['ci_high'],
        'f1_ci_std': f1_ci['std'],
        'benign_fpr': fpr,
        'attack_miss_rate': miss_rate,
        'total_calls': total_calls,
        'calls_per_flow': calls_per_flow,
        'total_usd': total_usd,
        'usd_per_flow': usd_per_flow,
        'run_dir': str(run_dir)
    }


def main():
    parser = argparse.ArgumentParser(
        description="Build comprehensive results table for all configurations"
    )
    parser.add_argument(
        "--output",
        default="runs/final/results_table.csv",
        help="Output path for results table"
    )
    
    args = parser.parse_args()
    
    root = Path(__file__).parent.parent
    output_path = root / args.output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    print("=" * 80)
    print("BUILDING RESULTS TABLE")
    print("=" * 80)
    print()
    
    # Configurations to process
    configurations = [
        'e0a_zeroshot',  # Zero-shot baseline
        'e1',            # MA-IDS (free text)
        'e1s',           # MA-IDS (structured)
        'e2',            # Numeric retrieval
        'e3',            # Hybrid retrieval
        'e4',            # Filter only (drop Incorrect)
        'e5',            # Full CRAG
        'e6',            # CRAG on merged library
        'e7'             # CRAG on time-ordered split
    ]
    
    datasets = ['bot', 'ton']
    
    # Collect results
    results = []
    
    for dataset in datasets:
        print(f"Processing {dataset} dataset...")
        
        for config in configurations:
            print(f"  {config}...", end=' ')
            
            result = process_configuration(config, dataset, root)
            
            if result is None:
                print("NOT RUN")
            else:
                results.append(result)
                print(f"✓ F1={result['f1']*100:.1f}%")
        
        print()
    
    if len(results) == 0:
        print("ERROR: No results found!")
        print("Run at least one configuration before building the results table.")
        sys.exit(1)
    
    # Build DataFrame
    results_df = pd.DataFrame(results)
    
    # Reorder columns
    column_order = [
        'configuration', 'dataset', 'test_size',
        'accuracy', 'precision', 'recall', 'f1',
        'f1_ci_low', 'f1_ci_high', 'f1_ci_std',
        'benign_fpr', 'attack_miss_rate',
        'total_calls', 'calls_per_flow', 'total_usd', 'usd_per_flow',
        'run_dir'
    ]
    
    results_df = results_df[column_order]
    
    # Save
    results_df.to_csv(output_path, index=False)
    
    print("=" * 80)
    print("RESULTS TABLE SUMMARY")
    print("=" * 80)
    print(f"\nTotal configurations: {len(results)}")
    print(f"Datasets: {len(results_df['dataset'].unique())}")
    print(f"\nF1 scores by configuration (macro across datasets):")
    print()
    
    for config in configurations:
        config_results = results_df[results_df['configuration'] == config]
        if len(config_results) > 0:
            avg_f1 = config_results['f1'].mean()
            print(f"  {config:15s}: {avg_f1*100:5.1f}%")
    
    print()
    print(f"Results saved to: {output_path}")
    print("=" * 80)


if __name__ == "__main__":
    main()
