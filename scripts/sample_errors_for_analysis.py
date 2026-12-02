#!/usr/bin/env python3
"""
Sample Errors for Manual Analysis (Phase 9, Task 9.6)

Samples 30 errors from E5 predictions for manual categorization.

Error Categories:
1. Wrong verdict (grader assigned wrong verdict)
2. Right verdict but LLM ignored context
3. No relevant rule in library
4. Potential label noise

Usage:
    python scripts/sample_errors_for_analysis.py --dataset bot --output runs/final/error_analysis_bot.csv
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import numpy as np
import json

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))


def load_predictions(dataset: str) -> pd.DataFrame:
    """Load E5 predictions for error analysis."""
    root = Path(__file__).parent.parent
    run_dir = root / "runs" / f"e5_{dataset}"
    
    if not run_dir.exists():
        print(f"ERROR: E5 run directory not found: {run_dir}")
        sys.exit(1)
    
    # Find latest predictions file
    pred_files = list(run_dir.glob('predictions_*.parquet')) + list(run_dir.glob('predictions.csv'))
    
    if not pred_files:
        print(f"ERROR: No predictions found in {run_dir}")
        sys.exit(1)
    
    latest_file = max(pred_files, key=lambda p: p.stat().st_mtime)
    
    if latest_file.suffix == '.parquet':
        return pd.read_parquet(latest_file)
    else:
        return pd.read_csv(latest_file)


def sample_errors(pred_df: pd.DataFrame, n: int = 30, seed: int = 42) -> pd.DataFrame:
    """
    Sample n errors for manual analysis.
    
    Args:
        pred_df: Predictions DataFrame
        n: Number of errors to sample
        seed: Random seed
    
    Returns:
        DataFrame with sampled errors
    """
    # Filter to errors only
    errors = pred_df[pred_df['is_correct'] == False].copy()
    
    if len(errors) == 0:
        print("No errors found!")
        return pd.DataFrame()
    
    # Sample
    if len(errors) <= n:
        print(f"Warning: Only {len(errors)} errors available (requested {n})")
        sampled = errors
    else:
        sampled = errors.sample(n=n, random_state=seed)
    
    return sampled


def prepare_for_analysis(sampled_errors: pd.DataFrame) -> pd.DataFrame:
    """
    Prepare sampled errors for manual analysis.
    
    Adds empty columns for manual categorization.
    """
    # Select relevant columns
    analysis_df = sampled_errors[[
        'flow_id', 'true_label', 'predicted_label', 'verdict'
    ]].copy()
    
    # Add optional columns if they exist
    if 'num_retrieved' in sampled_errors.columns:
        analysis_df['num_retrieved'] = sampled_errors['num_retrieved']
    if 'num_kept' in sampled_errors.columns:
        analysis_df['num_kept'] = sampled_errors['num_kept']
    if 'agreement_score' in sampled_errors.columns:
        analysis_df['agreement_score'] = sampled_errors['agreement_score']
    if 'reason' in sampled_errors.columns:
        analysis_df['llm_reason'] = sampled_errors['reason']
    
    # Add empty columns for manual categorization
    analysis_df['error_category'] = ''
    analysis_df['error_subcategory'] = ''
    analysis_df['notes'] = ''
    
    return analysis_df


def main():
    parser = argparse.ArgumentParser(
        description="Sample errors from E5 for manual analysis"
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["bot", "ton"],
        help="Dataset to analyze"
    )
    parser.add_argument(
        "--n",
        type=int,
        default=30,
        help="Number of errors to sample (default: 30)"
    )
    parser.add_argument(
        "--output",
        help="Output path for error analysis CSV (default: runs/final/error_analysis_{dataset}.csv)"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed (default: 42)"
    )
    
    args = parser.parse_args()
    
    if args.output is None:
        output_path = Path(f"runs/final/error_analysis_{args.dataset}.csv")
    else:
        output_path = Path(args.output)
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    print("=" * 80)
    print("SAMPLING ERRORS FOR MANUAL ANALYSIS")
    print("=" * 80)
    print(f"Dataset: {args.dataset}")
    print(f"Sample size: {args.n}")
    print()
    
    # Load predictions
    print("Loading E5 predictions...")
    pred_df = load_predictions(args.dataset)
    print(f"✓ Loaded {len(pred_df)} predictions")
    
    # Count errors
    total_errors = (pred_df['is_correct'] == False).sum()
    print(f"✓ Total errors: {total_errors} ({total_errors/len(pred_df)*100:.1f}%)")
    print()
    
    # Sample errors
    print(f"Sampling {args.n} errors...")
    sampled = sample_errors(pred_df, n=args.n, seed=args.seed)
    
    if len(sampled) == 0:
        print("No errors to sample!")
        sys.exit(1)
    
    print(f"✓ Sampled {len(sampled)} errors")
    print()
    
    # Prepare for analysis
    analysis_df = prepare_for_analysis(sampled)
    
    # Save
    analysis_df.to_csv(output_path, index=False)
    
    print("=" * 80)
    print("MANUAL ANALYSIS INSTRUCTIONS")
    print("=" * 80)
    print(f"\n1. Open: {output_path}")
    print("\n2. For each error, fill in:")
    print("   - error_category: One of:")
    print("     * wrong_verdict       (grader assigned wrong verdict)")
    print("     * ignored_context     (right verdict but LLM ignored rules/exemplars)")
    print("     * no_relevant_rule    (no good rule in library)")
    print("     * label_noise         (true label may be wrong)")
    print("     * other               (describe in notes)")
    print()
    print("   - error_subcategory: More specific details")
    print("   - notes: Any observations")
    print()
    print("3. After categorizing all errors, the file is ready for reporting")
    print()
    print(f"✓ Error sample saved to: {output_path}")
    print("=" * 80)
    
    # Print summary of sampled errors
    print("\nSAMPLED ERROR SUMMARY:")
    print("-" * 80)
    print(f"{'True Label':<20} {'Predicted':<20} {'Count':<10}")
    print("-" * 80)
    
    error_summary = analysis_df.groupby(['true_label', 'predicted_label']).size().reset_index(name='count')
    
    for _, row in error_summary.iterrows():
        print(f"{row['true_label']:<20} {row['predicted_label']:<20} {row['count']:<10}")
    
    print("-" * 80)
    print()


if __name__ == "__main__":
    main()
