"""
Stage 2 Verification Script

Verifies that Phase 2 (classical baselines) is complete and correct:
1. All models can be loaded and re-score the test split
2. Metrics can be reproduced from saved models
3. Every class appears in confusion matrices
4. Flags (doesn't fail) models with macro F1 < 0.70
5. Flags (doesn't fail) IP octets in RF top-3 importances

This MUST pass before proceeding to Phase 3.
"""

import sys
from pathlib import Path
import json
import numpy as np

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data import load_splits
from src.baselines import (
    extract_vectors, extract_labels, load_model, load_metrics,
    compute_metrics
)


def check_pass(message):
    """Print passing check."""
    print(f"  [PASS] {message}")
    return True


def check_fail(message):
    """Print failing check."""
    print(f"  [FAIL] {message}")
    return False


def check_flag(message):
    """Print flagged check (warning, not failure)."""
    print(f"  [FLAG] {message}")
    return False


def verify_run_exists(dataset):
    """Verify run directory and files exist."""
    print(f"\n[1] Checking run files for {dataset}...")
    
    run_dir = Path(f'runs/e0a_{dataset}')
    
    if not run_dir.exists():
        check_fail(f"Run directory not found: {run_dir}")
        return False
    
    all_exist = True
    
    # Check metrics.json
    metrics_path = run_dir / 'metrics.json'
    if metrics_path.exists():
        check_pass(f"Metrics file: {metrics_path}")
    else:
        check_fail(f"Missing metrics: {metrics_path}")
        all_exist = False
    
    # Check models
    models_dir = run_dir / 'models'
    if not models_dir.exists():
        check_fail(f"Models directory not found: {models_dir}")
        return False
    
    for model_name in ['svm', 'rf', 'nb', 'ada']:
        model_path = models_dir / f'{model_name}.joblib'
        if model_path.exists():
            check_pass(f"Model file: {model_path}")
        else:
            check_fail(f"Missing model: {model_path}")
            all_exist = False
    
    # Check confusion matrix
    cm_path = run_dir / 'confusion_rf.png'
    if cm_path.exists():
        check_pass(f"Confusion matrix: {cm_path}")
    else:
        check_fail(f"Missing confusion matrix: {cm_path}")
        all_exist = False
    
    # Check feature importance
    fi_path = run_dir / 'rf_feature_importance.png'
    if fi_path.exists():
        check_pass(f"Feature importance plot: {fi_path}")
    else:
        check_fail(f"Missing feature importance: {fi_path}")
        all_exist = False
    
    return all_exist


def verify_ip_check_exists(dataset):
    """Verify IP check files exist."""
    print(f"\n[1b] Checking IP check files for {dataset}...")
    
    run_dir = Path(f'runs/e0b_{dataset}')
    
    if not run_dir.exists():
        check_fail(f"IP check directory not found: {run_dir}")
        return False
    
    all_exist = True
    
    # Check results
    results_path = run_dir / 'ip_check_results.json'
    if results_path.exists():
        check_pass(f"IP check results: {results_path}")
    else:
        check_fail(f"Missing IP check results: {results_path}")
        all_exist = False
    
    # Check importance plots
    for suffix in ['without_ip', 'with_ip']:
        plot_path = run_dir / f'rf_importance_{suffix}.png'
        if plot_path.exists():
            check_pass(f"Importance plot: {plot_path}")
        else:
            check_fail(f"Missing importance plot: {plot_path}")
            all_exist = False
    
    return all_exist


def verify_model_reproducibility(dataset):
    """Verify saved models can reproduce metrics."""
    print(f"\n[2] Verifying model reproducibility for {dataset}...")
    
    # Load splits
    try:
        splits = load_splits(dataset)
        X_test = extract_vectors(splits['test'], dataset, include_ips=False)
        y_test = extract_labels(splits['test'])
        classes = sorted(np.unique(y_test))
        
        check_pass(f"Loaded test split: {len(X_test)} samples")
    except Exception as e:
        check_fail(f"Error loading splits: {e}")
        return False
    
    # Load saved metrics
    try:
        metrics_path = Path(f'runs/e0a_{dataset}/metrics.json')
        saved_metrics = load_metrics(metrics_path)
        check_pass(f"Loaded saved metrics")
    except Exception as e:
        check_fail(f"Error loading metrics: {e}")
        return False
    
    # Load and test each model
    models_dir = Path(f'runs/e0a_{dataset}/models')
    all_match = True
    
    for model_name in ['svm', 'rf', 'nb', 'ada']:
        try:
            # Load model
            model_path = models_dir / f'{model_name}.joblib'
            model = load_model(model_path)
            
            # Predict on test set
            y_pred = model.predict(X_test)
            
            # Compute metrics
            recomputed_metrics = compute_metrics(y_test, y_pred, classes)
            
            # Compare F1 scores (allowing small floating point differences)
            saved_f1 = saved_metrics[model_name]['f1_macro_mean']
            recomputed_f1 = recomputed_metrics['f1_macro']
            
            # Allow 0.5% tolerance (saved is mean across seeds, recomputed is seed 42)
            tolerance = 0.005
            if abs(saved_f1 - recomputed_f1) < tolerance:
                check_pass(f"{model_name.upper()}: F1 matches ({saved_f1:.4f} ≈ {recomputed_f1:.4f})")
            else:
                check_fail(f"{model_name.upper()}: F1 mismatch ({saved_f1:.4f} != {recomputed_f1:.4f})")
                all_match = False
                
        except Exception as e:
            check_fail(f"Error testing {model_name}: {e}")
            all_match = False
    
    return all_match


def verify_confusion_matrix(dataset):
    """Verify every class appears in confusion matrices."""
    print(f"\n[3] Verifying confusion matrix coverage for {dataset}...")
    
    try:
        # Load splits
        splits = load_splits(dataset)
        X_test = extract_vectors(splits['test'], dataset, include_ips=False)
        y_test = extract_labels(splits['test'])
        classes = sorted(np.unique(y_test))
        
        # Load RF model
        model_path = Path(f'runs/e0a_{dataset}/models/rf.joblib')
        rf_model = load_model(model_path)
        
        # Predict
        y_pred = rf_model.predict(X_test)
        
        # Check if all classes appear
        pred_classes = set(y_pred)
        true_classes = set(y_test)
        
        all_present = True
        for cls in classes:
            if cls in true_classes and cls in pred_classes:
                check_pass(f"Class '{cls}' appears in predictions")
            elif cls in true_classes and cls not in pred_classes:
                check_fail(f"Class '{cls}' missing from predictions")
                all_present = False
        
        return all_present
        
    except Exception as e:
        check_fail(f"Error checking confusion matrix: {e}")
        return False


def flag_low_performance(dataset):
    """Flag (don't fail) models with macro F1 < 0.70."""
    print(f"\n[4] Checking for low-performing models ({dataset})...")
    
    try:
        metrics_path = Path(f'runs/e0a_{dataset}/metrics.json')
        metrics = load_metrics(metrics_path)
        
        any_flagged = False
        
        for model_name, model_metrics in metrics.items():
            f1 = model_metrics['f1_macro_mean']
            
            if f1 < 0.70:
                check_flag(f"{model_name.upper()}: F1 = {f1:.4f} < 0.70 (investigate)")
                any_flagged = True
            else:
                check_pass(f"{model_name.upper()}: F1 = {f1:.4f} >= 0.70")
        
        if not any_flagged:
            check_pass("No models flagged for low performance")
        
        return True  # Always return True (flags don't fail)
        
    except Exception as e:
        check_fail(f"Error checking performance: {e}")
        return False


def flag_ip_in_top3(dataset):
    """Flag (don't fail) IP octets in RF top-3 importances."""
    print(f"\n[5] Checking IP importance for {dataset}...")
    
    try:
        results_path = Path(f'runs/e0b_{dataset}/ip_check_results.json')
        
        if not results_path.exists():
            check_fail(f"IP check results not found: {results_path}")
            return False
        
        with open(results_path, 'r') as f:
            ip_results = json.load(f)
        
        # Check if IP in top-3
        ip_in_top3 = ip_results['analysis']['ip_in_top_3']
        top_3_features = ip_results['analysis']['top_3_features']
        f1_pct_change = ip_results['analysis']['f1_pct_change']
        
        if ip_in_top3:
            check_flag(f"IP octets in top-3: {', '.join(top_3_features)}")
            check_flag(f"F1 improvement with IPs: {f1_pct_change:+.2f}%")
            check_flag(f"Recommendation: Use features WITHOUT IPs for E1-E7")
        else:
            check_pass(f"IP octets NOT in top-3 importances")
            check_pass(f"F1 change with IPs: {f1_pct_change:+.2f}%")
        
        return True  # Always return True (flags don't fail)
        
    except Exception as e:
        check_fail(f"Error checking IP importance: {e}")
        return False


def main():
    print("=" * 60)
    print("CRAG-MAIDS Stage 2 Verification")
    print("=" * 60)
    
    datasets = ['bot', 'ton']
    
    all_passed = True
    any_flagged = False
    
    for dataset in datasets:
        print(f"\n{'=' * 60}")
        print(f"Dataset: {dataset.upper()}")
        print(f"{'=' * 60}")
        
        # Check if baseline run exists
        run_dir = Path(f'runs/e0a_{dataset}')
        if not run_dir.exists():
            print(f"\n  [SKIP] {dataset} baselines not yet generated")
            print(f"  Run: python scripts/run_baselines.py --dataset {dataset}")
            continue
        
        # Run all checks
        checks = [
            verify_run_exists(dataset),
            verify_ip_check_exists(dataset),
            verify_model_reproducibility(dataset),
            verify_confusion_matrix(dataset),
            flag_low_performance(dataset),  # This can flag but won't fail
            flag_ip_in_top3(dataset),  # This can flag but won't fail
        ]
        
        if not all(checks):
            all_passed = False
    
    # Final summary
    print(f"\n{'=' * 60}")
    if all_passed:
        print("[PASS] Stage 2 verification complete - all checks passed!")
        print("=" * 60)
        print("\nPhase 2 is ready. Next steps:")
        print("  1. Create runs/BASELINES_REPORT.md")
        print("  2. Record IP importance decision for Phase 4")
        print("  3. Proceed to Phase 3 (zero-shot LLM)")
        return 0
    else:
        print("[FAIL] Stage 2 verification failed - fix issues above")
        print("=" * 60)
        return 1


if __name__ == "__main__":
    sys.exit(main())
