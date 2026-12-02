"""
Run Classical ML Baselines (Phase 2)

Trains and evaluates SVM, Random Forest, Naive Bayes, and AdaBoost
on both datasets with 3 random seeds.

Usage:
    python scripts/run_baselines.py --dataset bot
    python scripts/run_baselines.py --dataset ton
    python scripts/run_baselines.py --dataset both
"""

import sys
from pathlib import Path
import argparse
import numpy as np

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data import load_splits
from src.baselines import (
    extract_vectors, extract_labels,
    train_svm, train_random_forest, train_naive_bayes, train_adaboost,
    compute_metrics, aggregate_metrics,
    plot_confusion_matrix, plot_feature_importance,
    get_feature_names, save_model, save_metrics
)


def run_baseline_experiment(dataset: str, seeds: list = [42, 123, 456]):
    """
    Run all baseline models for a dataset with multiple seeds.
    
    Args:
        dataset: 'bot' or 'ton'
        seeds: List of random seeds for reproducibility
    """
    print(f"\n{'=' * 60}")
    print(f"Running Classical Baselines: {dataset.upper()}")
    print(f"{'=' * 60}\n")
    
    # Load splits
    print(f"Loading splits...")
    splits = load_splits(dataset)
    
    # Extract features and labels
    X_build = extract_vectors(splits['build'], dataset, include_ips=False)
    y_build = extract_labels(splits['build'])
    
    X_val = extract_vectors(splits['val'], dataset, include_ips=False)
    y_val = extract_labels(splits['val'])
    
    X_test = extract_vectors(splits['test'], dataset, include_ips=False)
    y_test = extract_labels(splits['test'])
    
    classes = sorted(np.unique(y_build))
    
    print(f"Build: {len(X_build)} samples, {X_build.shape[1]} features")
    print(f"Val:   {len(X_val)} samples")
    print(f"Test:  {len(X_test)} samples")
    print(f"Classes: {classes}\n")
    
    # Create output directory
    run_dir = Path(f"runs/e0a_{dataset}")
    run_dir.mkdir(parents=True, exist_ok=True)
    models_dir = run_dir / "models"
    models_dir.mkdir(exist_ok=True)
    
    # Train models with multiple seeds
    models = {
        'svm': train_svm,
        'rf': train_random_forest,
        'nb': train_naive_bayes,
        'ada': train_adaboost
    }
    
    all_metrics = {model_name: [] for model_name in models.keys()}
    saved_models = {}
    
    for seed_idx, seed in enumerate(seeds):
        print(f"\n--- Seed {seed_idx + 1}/3: {seed} ---\n")
        
        for model_name, train_fn in models.items():
            print(f"Training {model_name.upper()}...")
            
            # Train model
            if model_name == 'svm':
                model = train_fn(X_build, y_build, X_val, y_val, random_state=seed)
            elif model_name == 'rf':
                model = train_fn(X_build, y_build, X_val, y_val, random_state=seed)
            elif model_name == 'nb':
                model = train_fn(X_build, y_build)
            elif model_name == 'ada':
                model = train_fn(X_build, y_build, random_state=seed)
            
            # Predict on test set
            y_pred = model.predict(X_test)
            
            # Compute metrics
            metrics = compute_metrics(y_test, y_pred, classes)
            all_metrics[model_name].append(metrics)
            
            print(f"  Test F1 (macro): {metrics['f1_macro']:.4f}")
            print(f"  Accuracy: {metrics['accuracy']:.4f}")
            print(f"  Benign FPR: {metrics['benign_fpr']:.4f}")
            print(f"  Attack Miss Rate: {metrics['attack_miss_rate']:.4f}\n")
            
            # Save model from first seed only
            if seed_idx == 0:
                model_path = models_dir / f"{model_name}.joblib"
                save_model(model, model_path)
                saved_models[model_name] = model
    
    # Aggregate metrics across seeds
    print(f"\n{'=' * 60}")
    print(f"Aggregated Results (mean ± std over {len(seeds)} seeds)")
    print(f"{'=' * 60}\n")
    
    aggregated_results = {}
    
    for model_name, metrics_list in all_metrics.items():
        print(f"\n{model_name.upper()}:")
        agg = aggregate_metrics(metrics_list)
        aggregated_results[model_name] = agg
        
        print(f"  Accuracy:       {agg['accuracy_mean']:.4f} ± {agg['accuracy_std']:.4f}")
        print(f"  Precision:      {agg['precision_macro_mean']:.4f} ± {agg['precision_macro_std']:.4f}")
        print(f"  Recall:         {agg['recall_macro_mean']:.4f} ± {agg['recall_macro_std']:.4f}")
        print(f"  F1 (macro):     {agg['f1_macro_mean']:.4f} ± {agg['f1_macro_std']:.4f}")
        print(f"  Benign FPR:     {agg['benign_fpr_mean']:.4f} ± {agg['benign_fpr_std']:.4f}")
        print(f"  Attack Miss:    {agg['attack_miss_rate_mean']:.4f} ± {agg['attack_miss_rate_std']:.4f}")
        
        print(f"  Per-class F1:")
        for cls, scores in agg['per_class_f1'].items():
            print(f"    {cls:20s}: {scores['mean']:.4f} ± {scores['std']:.4f}")
    
    # Save aggregated metrics
    metrics_path = run_dir / "metrics.json"
    save_metrics(aggregated_results, metrics_path)
    
    # Generate confusion matrix for RF (seed 42)
    print(f"\nGenerating visualizations...")
    rf_model = saved_models['rf']
    y_pred_rf = rf_model.predict(X_test)
    
    cm_path = run_dir / "confusion_rf.png"
    plot_confusion_matrix(y_test, y_pred_rf, classes, cm_path,
                         title=f"Random Forest Confusion Matrix ({dataset.upper()})")
    
    # Generate feature importance plot for RF
    feature_names = get_feature_names(include_ips=False)
    importance_path = run_dir / "rf_feature_importance.png"
    top_features = plot_feature_importance(
        rf_model, feature_names, importance_path,
        title=f"Random Forest Feature Importances ({dataset.upper()})",
        top_k=10
    )
    
    print(f"\nTop 10 Features:")
    for idx, (name, importance) in enumerate(top_features, 1):
        print(f"  {idx:2d}. {name:30s} {importance:.4f}")
    
    print(f"\n{'=' * 60}")
    print(f"Baseline experiment complete: {dataset.upper()}")
    print(f"Results saved to: {run_dir}")
    print(f"{'=' * 60}\n")
    
    return aggregated_results


def main():
    parser = argparse.ArgumentParser(
        description="Run classical ML baselines (Phase 2)"
    )
    parser.add_argument(
        '--dataset',
        type=str,
        required=True,
        choices=['bot', 'ton', 'both'],
        help='Dataset to run: bot, ton, or both'
    )
    parser.add_argument(
        '--seeds',
        type=int,
        nargs='+',
        default=[42, 123, 456],
        help='Random seeds for reproducibility (default: 42 123 456)'
    )
    
    args = parser.parse_args()
    
    datasets = ['bot', 'ton'] if args.dataset == 'both' else [args.dataset]
    
    for dataset in datasets:
        run_baseline_experiment(dataset, seeds=args.seeds)
    
    print("\n✓ All baseline experiments complete!")


if __name__ == "__main__":
    main()
