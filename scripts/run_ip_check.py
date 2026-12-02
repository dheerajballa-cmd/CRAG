"""
IP Importance Check (Phase 2 - E0b Part 1)

Trains Random Forest with and without IP address features to check
if IP octets dominate feature importances (data leakage indicator).

This test runs BEFORE the feature set is frozen for E1-E7.

Usage:
    python scripts/run_ip_check.py --dataset bot
    python scripts/run_ip_check.py --dataset ton
    python scripts/run_ip_check.py --dataset both
"""

import sys
from pathlib import Path
import argparse
import numpy as np
import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data import load_splits
from src.features import FeatureConfig, to_vector, load_scaler
from src.baselines import (
    extract_labels, train_random_forest,
    compute_metrics, plot_feature_importance,
    get_feature_names, save_model, save_metrics
)


def extract_vectors_with_ips(df: pd.DataFrame, dataset: str) -> np.ndarray:
    """
    Extract feature vectors INCLUDING IP address octets.
    
    Args:
        df: Split DataFrame
        dataset: 'bot' or 'ton' (for scaler)
    
    Returns:
        Feature matrix with IP octets (n_samples, 40)
    """
    scaler = load_scaler(f'data/processed/scaler_{dataset}.joblib')
    config = FeatureConfig()
    
    vectors = []
    for idx, row in df.iterrows():
        vec = to_vector(row, scaler, config, include_ips=True)
        vectors.append(vec)
    
    return np.vstack(vectors)


def run_ip_importance_check(dataset: str, seed: int = 42):
    """
    Compare Random Forest with and without IP features.
    
    Args:
        dataset: 'bot' or 'ton'
        seed: Random seed
    """
    print(f"\n{'=' * 60}")
    print(f"IP Importance Check: {dataset.upper()}")
    print(f"{'=' * 60}\n")
    
    # Load splits
    print(f"Loading splits...")
    splits = load_splits(dataset)
    
    # Extract features WITHOUT IPs (32-dim)
    print(f"Extracting features WITHOUT IPs (32-dim)...")
    from src.baselines import extract_vectors
    X_build_no_ip = extract_vectors(splits['build'], dataset, include_ips=False)
    X_val_no_ip = extract_vectors(splits['val'], dataset, include_ips=False)
    X_test_no_ip = extract_vectors(splits['test'], dataset, include_ips=False)
    
    # Extract features WITH IPs (40-dim)
    print(f"Extracting features WITH IPs (40-dim)...")
    X_build_with_ip = extract_vectors_with_ips(splits['build'], dataset)
    X_val_with_ip = extract_vectors_with_ips(splits['val'], dataset)
    X_test_with_ip = extract_vectors_with_ips(splits['test'], dataset)
    
    # Extract labels
    y_build = extract_labels(splits['build'])
    y_val = extract_labels(splits['val'])
    y_test = extract_labels(splits['test'])
    
    classes = sorted(np.unique(y_build))
    
    print(f"\nBuild: {len(X_build_no_ip)} samples")
    print(f"Features WITHOUT IPs: {X_build_no_ip.shape[1]} dims")
    print(f"Features WITH IPs:    {X_build_with_ip.shape[1]} dims")
    print(f"Classes: {classes}\n")
    
    # Create output directory
    run_dir = Path(f"runs/e0b_{dataset}")
    run_dir.mkdir(parents=True, exist_ok=True)
    
    # Train Random Forest WITHOUT IPs
    print(f"{'=' * 60}")
    print(f"Training Random Forest WITHOUT IP features...")
    print(f"{'=' * 60}\n")
    
    rf_no_ip = train_random_forest(
        X_build_no_ip, y_build, X_val_no_ip, y_val,
        random_state=seed, n_estimators=300
    )
    
    y_pred_no_ip = rf_no_ip.predict(X_test_no_ip)
    metrics_no_ip = compute_metrics(y_test, y_pred_no_ip, classes)
    
    print(f"\nResults WITHOUT IPs:")
    print(f"  Accuracy:    {metrics_no_ip['accuracy']:.4f}")
    print(f"  F1 (macro):  {metrics_no_ip['f1_macro']:.4f}")
    print(f"  Benign FPR:  {metrics_no_ip['benign_fpr']:.4f}")
    
    # Feature importances WITHOUT IPs
    feature_names_no_ip = get_feature_names(include_ips=False)
    importance_path_no_ip = run_dir / "rf_importance_without_ip.png"
    top_features_no_ip = plot_feature_importance(
        rf_no_ip, feature_names_no_ip, importance_path_no_ip,
        title=f"RF Feature Importances WITHOUT IPs ({dataset.upper()})",
        top_k=10
    )
    
    print(f"\nTop 10 Features WITHOUT IPs:")
    for idx, (name, importance) in enumerate(top_features_no_ip, 1):
        print(f"  {idx:2d}. {name:30s} {importance:.4f}")
    
    # Train Random Forest WITH IPs
    print(f"\n{'=' * 60}")
    print(f"Training Random Forest WITH IP features...")
    print(f"{'=' * 60}\n")
    
    rf_with_ip = train_random_forest(
        X_build_with_ip, y_build, X_val_with_ip, y_val,
        random_state=seed, n_estimators=300
    )
    
    y_pred_with_ip = rf_with_ip.predict(X_test_with_ip)
    metrics_with_ip = compute_metrics(y_test, y_pred_with_ip, classes)
    
    print(f"\nResults WITH IPs:")
    print(f"  Accuracy:    {metrics_with_ip['accuracy']:.4f}")
    print(f"  F1 (macro):  {metrics_with_ip['f1_macro']:.4f}")
    print(f"  Benign FPR:  {metrics_with_ip['benign_fpr']:.4f}")
    
    # Feature importances WITH IPs
    feature_names_with_ip = get_feature_names(include_ips=True)
    importance_path_with_ip = run_dir / "rf_importance_with_ip.png"
    top_features_with_ip = plot_feature_importance(
        rf_with_ip, feature_names_with_ip, importance_path_with_ip,
        title=f"RF Feature Importances WITH IPs ({dataset.upper()})",
        top_k=10
    )
    
    print(f"\nTop 10 Features WITH IPs:")
    for idx, (name, importance) in enumerate(top_features_with_ip, 1):
        print(f"  {idx:2d}. {name:30s} {importance:.4f}")
    
    # Analysis: Check if IPs are in top-3
    print(f"\n{'=' * 60}")
    print(f"IP Leakage Analysis")
    print(f"{'=' * 60}\n")
    
    top_3_names = [name for name, _ in top_features_with_ip[:3]]
    ip_in_top_3 = any('IP_OCT' in name for name in top_3_names)
    
    print(f"Top 3 features WITH IPs: {', '.join(top_3_names)}")
    
    if ip_in_top_3:
        print(f"\n⚠ WARNING: IP octets appear in top-3 feature importances!")
        print(f"  This suggests potential IP-based leakage.")
        print(f"  Recommendation: Use features WITHOUT IPs for E1-E7.")
    else:
        print(f"\n✓ IP octets NOT in top-3 feature importances.")
        print(f"  Feature set appears robust.")
    
    # F1 comparison
    f1_diff = metrics_with_ip['f1_macro'] - metrics_no_ip['f1_macro']
    f1_pct_change = (f1_diff / metrics_no_ip['f1_macro']) * 100
    
    print(f"\nF1 Score Comparison:")
    print(f"  WITHOUT IPs: {metrics_no_ip['f1_macro']:.4f}")
    print(f"  WITH IPs:    {metrics_with_ip['f1_macro']:.4f}")
    print(f"  Difference:  {f1_diff:+.4f} ({f1_pct_change:+.2f}%)")
    
    if f1_pct_change > 5:
        print(f"\n⚠ WARNING: F1 improves by >5% with IPs - possible leakage!")
    else:
        print(f"\n✓ F1 change is minimal - feature set is acceptable.")
    
    # Save results
    results = {
        'without_ips': {
            'metrics': metrics_no_ip,
            'top_10_features': [
                {'name': name, 'importance': float(imp)}
                for name, imp in top_features_no_ip
            ]
        },
        'with_ips': {
            'metrics': metrics_with_ip,
            'top_10_features': [
                {'name': name, 'importance': float(imp)}
                for name, imp in top_features_with_ip
            ]
        },
        'analysis': {
            'ip_in_top_3': ip_in_top_3,
            'top_3_features': top_3_names,
            'f1_difference': float(f1_diff),
            'f1_pct_change': float(f1_pct_change)
        },
        'recommendation': 'exclude_ips' if ip_in_top_3 or f1_pct_change > 5 else 'ips_ok'
    }
    
    results_path = run_dir / "ip_check_results.json"
    save_metrics(results, results_path)
    
    # Save models
    save_model(rf_no_ip, run_dir / "rf_without_ip.joblib")
    save_model(rf_with_ip, run_dir / "rf_with_ip.joblib")
    
    print(f"\n{'=' * 60}")
    print(f"IP check complete: {dataset.upper()}")
    print(f"Results saved to: {run_dir}")
    print(f"{'=' * 60}\n")
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Run IP importance check (E0b part 1)"
    )
    parser.add_argument(
        '--dataset',
        type=str,
        required=True,
        choices=['bot', 'ton', 'both'],
        help='Dataset to run: bot, ton, or both'
    )
    parser.add_argument(
        '--seed',
        type=int,
        default=42,
        help='Random seed (default: 42)'
    )
    
    args = parser.parse_args()
    
    datasets = ['bot', 'ton'] if args.dataset == 'both' else [args.dataset]
    
    all_results = {}
    for dataset in datasets:
        results = run_ip_importance_check(dataset, seed=args.seed)
        all_results[dataset] = results
    
    # Summary
    print(f"\n{'=' * 60}")
    print(f"IP CHECK SUMMARY")
    print(f"{'=' * 60}\n")
    
    for dataset, results in all_results.items():
        print(f"{dataset.upper()}:")
        print(f"  IP in top-3: {results['analysis']['ip_in_top_3']}")
        print(f"  F1 change:   {results['analysis']['f1_pct_change']:+.2f}%")
        print(f"  Recommendation: {results['recommendation'].upper()}")
        print()
    
    print("✓ IP importance check complete!")


if __name__ == "__main__":
    main()
