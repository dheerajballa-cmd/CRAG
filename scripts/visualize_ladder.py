#!/usr/bin/env python3
"""
Visualize Ablation Ladder (Phase 9, Task 9.3)

Creates visualization of macro F1 with confidence intervals across
all configurations (E0a-E7) for both datasets.

Usage:
    python scripts/visualize_ladder.py --input runs/final/results_table.csv
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

def main():
    parser = argparse.ArgumentParser(
        description="Visualize ablation ladder with confidence intervals"
    )
    parser.add_argument(
        "--input",
        default="runs/final/results_table.csv",
        help="Path to results table CSV"
    )
    parser.add_argument(
        "--output",
        default="runs/final/ladder_macro_f1.png",
        help="Output path for plot"
    )
    
    args = parser.parse_args()
    
    root = Path(__file__).parent.parent
    input_path = root / args.input
    output_path = root / args.output
    
    if not input_path.exists():
        print(f"ERROR: Results table not found at {input_path}")
        print("Run: python scripts/build_results_table.py first")
        sys.exit(1)
    
    # Load results
    df = pd.read_csv(input_path)
    
    # Configuration order
    config_order = [
        'e0a_zeroshot',
        'e1',
        'e1s',
        'e2',
        'e3',
        'e4',
        'e5',
        'e6',
        'e7'
    ]
    
    # Filter to configurations present
    df = df[df['configuration'].isin(config_order)]
    
    # Create plot
    fig, ax = plt.subplots(figsize=(12, 6))
    
    datasets = df['dataset'].unique()
    colors = {'bot': '#1f77b4', 'ton': '#ff7f0e'}
    markers = {'bot': 'o', 'ton': 's'}
    
    for dataset in datasets:
        dataset_df = df[df['dataset'] == dataset]
        
        # Sort by configuration order
        dataset_df['config_order'] = dataset_df['configuration'].map(
            {c: i for i, c in enumerate(config_order)}
        )
        dataset_df = dataset_df.sort_values('config_order')
        
        x = np.arange(len(dataset_df))
        y = dataset_df['f1'].values * 100
        ci_low = dataset_df['f1_ci_low'].values * 100
        ci_high = dataset_df['f1_ci_high'].values * 100
        
        # Plot line with error bars
        ax.errorbar(
            x, y,
            yerr=[y - ci_low, ci_high - y],
            label=dataset.upper(),
            marker=markers[dataset],
            markersize=8,
            capsize=5,
            capthick=2,
            linewidth=2,
            color=colors[dataset]
        )
    
    # Customize plot
    ax.set_xticks(range(len(config_order)))
    ax.set_xticklabels(config_order, rotation=45, ha='right')
    ax.set_ylabel('Macro F1 Score (%)', fontsize=12)
    ax.set_xlabel('Configuration', fontsize=12)
    ax.set_title('Ablation Ladder: Macro F1 with 95% Confidence Intervals', fontsize=14, fontweight='bold')
    ax.legend(fontsize=11, loc='best')
    ax.grid(True, alpha=0.3, linestyle='--')
    ax.set_ylim([0, 100])
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    
    print(f"✓ Ladder visualization saved to: {output_path}")


if __name__ == "__main__":
    main()
