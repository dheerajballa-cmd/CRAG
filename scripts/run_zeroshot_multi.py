"""
Run Zero-Shot LLM Baseline with Multi-Provider Support (Phase 3)

This script uses BOTH Gemini (free) and Groq (paid) APIs to minimize costs.

Usage:
    # Debug mode: test on validation flows
    python scripts/run_zeroshot_multi.py --dataset bot --mode debug --limit 50
    
    # Full test run
    python scripts/run_zeroshot_multi.py --dataset bot --mode test
    python scripts/run_zeroshot_multi.py --dataset ton --mode test
    
    # Both datasets
    python scripts/run_zeroshot_multi.py --dataset both --mode test
"""

import sys
from pathlib import Path
import argparse
import json
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, List, Tuple
from tqdm import tqdm

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data import load_splits, DataConfig
from src.prompts import (
    get_zeroshot_classification_prompt,
    format_flow_to_json,
    ClassificationOutput,
    validate_classification_output
)
from src.llm_multi import MultiProviderClient
from src.baselines import compute_metrics, save_metrics


def classify_flow(
    row: pd.Series,
    classes: List[str],
    dataset_name: str,
    llm_client: MultiProviderClient,
    max_retries: int = 1
) -> Tuple[str, str, str, bool, str]:
    """
    Classify a single flow using zero-shot LLM with multi-provider support.
    
    Args:
        row: Flow data as pandas Series
        classes: List of valid class names
        dataset_name: Name of dataset
        llm_client: MultiProvider LLM client instance
        max_retries: Maximum retry attempts for invalid output
    
    Returns:
        Tuple of (predicted_label, reason, evidence, is_valid, provider)
    """
    # Format flow as JSON
    flow_json = format_flow_to_json(row.to_dict())
    
    # Generate prompt
    prompt = get_zeroshot_classification_prompt(flow_json, classes, dataset_name)
    
    # Try classification with retries
    for attempt in range(max_retries + 1):
        try:
            # Call LLM with JSON mode
            response = llm_client.chat(
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                temperature=0.0  # Deterministic
            )
            
            # Parse output (chat returns dict with 'content' key)
            output_dict = json.loads(response["content"])
            output = ClassificationOutput(**output_dict)
            
            # Validate class label
            is_valid, error_msg = validate_classification_output(output, classes)
            
            if is_valid:
                return output.label, output.reason, output.evidence, True, response.get("provider", "unknown")
            elif attempt < max_retries:
                # Retry with error message
                retry_prompt = f"{prompt}\n\nYour previous response had an error: {error_msg}\nPlease try again with a valid label."
                prompt = retry_prompt
            else:
                # Out of retries, return invalid
                return output.label, output.reason, output.evidence, False, response.get("provider", "unknown")
                
        except Exception as e:
            if attempt < max_retries:
                # Retry on exception
                continue
            else:
                # Out of retries, return error
                return "ERROR", f"Failed to parse: {str(e)}", "", False, "error"
    
    # Should not reach here
    return "ERROR", "Unknown error", "", False, "error"


def run_zeroshot_debug(
    dataset: str,
    limit: int = 200,
    seed: int = 42
):
    """
    Run zero-shot classification on validation set for debugging.
    
    Args:
        dataset: 'bot' or 'ton'
        limit: Number of flows to test
        seed: Random seed for sampling
    """
    print(f"\n{'=' * 60}")
    print(f"Zero-Shot Debug Mode (Multi-Provider): {dataset.upper()}")
    print(f"{'=' * 60}\n")
    
    # Load validation split
    splits = load_splits(dataset)
    val_df = splits['val']
    
    # Sample flows
    if limit < len(val_df):
        val_df = val_df.sample(n=limit, random_state=seed)
    
    # Get class list
    classes = sorted(val_df['Attack'].unique())
    print(f"Testing on {len(val_df)} validation flows")
    print(f"Classes: {classes}\n")
    
    # Initialize multi-provider LLM client
    llm_client = MultiProviderClient(prefer_gemini=True)
    
    # Classify each flow
    results = []
    for idx, row in tqdm(val_df.iterrows(), total=len(val_df), desc="Classifying"):
        pred_label, reason, evidence, is_valid, provider = classify_flow(
            row, classes, dataset, llm_client
        )
        
        results.append({
            'true': row['Attack'],
            'predicted': pred_label,
            'valid': is_valid,
            'reason': reason[:100] + '...' if len(reason) > 100 else reason,
            'provider': provider
        })
        
        # Print first 5 for inspection
        if len(results) <= 5:
            print(f"\n--- Flow {len(results)} ---")
            print(f"True: {row['Attack']}")
            print(f"Predicted: {pred_label}")
            print(f"Valid: {is_valid}")
            print(f"Provider: {provider}")
            print(f"Reason: {reason[:100]}...")
    
    # Create results DataFrame
    results_df = pd.DataFrame(results)
    
    # Compute metrics on valid predictions only
    valid_df = results_df[results_df['valid']]
    
    if len(valid_df) > 0:
        y_true = valid_df['true'].values
        y_pred = valid_df['predicted'].values
        
        metrics = compute_metrics(y_true, y_pred, classes)
    else:
        metrics = {'accuracy': 0.0, 'f1_macro': 0.0, 'precision_macro': 0.0, 'recall_macro': 0.0}
    
    # Print results
    print(f"\n{'=' * 60}")
    print("Debug Results")
    print(f"{'=' * 60}")
    print(f"Total flows: {len(results_df)}")
    print(f"Valid predictions: {len(valid_df)} ({len(valid_df)/len(results_df)*100:.1f}%)")
    print(f"Invalid predictions: {len(results_df) - len(valid_df)} ({(len(results_df)-len(valid_df))/len(results_df)*100:.1f}%)")
    print(f"Metrics (on valid predictions only):")
    print(f"  Accuracy:  {metrics['accuracy']:.4f}")
    print(f"  F1 (macro): {metrics['f1_macro']:.4f}")
    print(f"  Precision: {metrics['precision_macro']:.4f}")
    print(f"  Recall:    {metrics['recall_macro']:.4f}")
    
    # Provider breakdown
    provider_counts = results_df['provider'].value_counts()
    print(f"\nProvider Usage:")
    for provider, count in provider_counts.items():
        print(f"  {provider}: {count} ({count/len(results_df)*100:.1f}%)")
    
    # Print invalid sample
    invalid_df = results_df[~results_df['valid']]
    if len(invalid_df) > 0:
        print(f"\n⚠️  Invalid Predictions Sample:")
        for _, row in invalid_df.head(3).iterrows():
            print(f"  - Predicted: '{row['predicted']}' (not in class list)")
    else:
        print(f"\n✓ All predictions were valid!")
    
    # Print multi-provider stats
    llm_client.print_stats()
    
    print(f"\n✓ Zero-shot classification complete!")


def run_zeroshot_test(dataset: str, output_dir: str = None):
    """
    Run zero-shot classification on test set.
    
    Args:
        dataset: 'bot' or 'ton'
        output_dir: Output directory (default: runs/e0a_zeroshot_{dataset}/)
    """
    print(f"\n{'=' * 60}")
    print(f"Zero-Shot Test Mode (Multi-Provider): {dataset.upper()}")
    print(f"{'=' * 60}\n")
    
    # Set output directory
    if output_dir is None:
        output_dir = f"runs/e0a_zeroshot_{dataset}"
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    # Load test split
    splits = load_splits(dataset)
    test_df = splits['test']
    
    # Get class list
    classes = sorted(test_df['Attack'].unique())
    print(f"Testing on {len(test_df)} test flows")
    print(f"Classes: {classes}\n")
    
    # Initialize multi-provider LLM client
    llm_client = MultiProviderClient(prefer_gemini=True)
    
    # Classify each flow
    results = []
    for idx, row in tqdm(test_df.iterrows(), total=len(test_df), desc="Classifying"):
        pred_label, reason, evidence, is_valid, provider = classify_flow(
            row, classes, dataset, llm_client
        )
        
        results.append({
            'flow_id': idx,
            'true': row['Attack'],
            'predicted': pred_label,
            'valid': is_valid,
            'reason': reason,
            'evidence': evidence,
            'provider': provider
        })
    
    # Create results DataFrame
    results_df = pd.DataFrame(results)
    
    # Save predictions
    predictions_file = Path(output_dir) / "predictions.csv"
    results_df.to_csv(predictions_file, index=False)
    print(f"✓ Saved predictions to {predictions_file}")
    
    # Compute metrics on valid predictions only
    valid_df = results_df[results_df['valid']]
    
    if len(valid_df) > 0:
        y_true = valid_df['true'].values
        y_pred = valid_df['predicted'].values
        
        metrics = compute_metrics(y_true, y_pred, classes)
    else:
        metrics = {'accuracy': 0.0, 'f1_macro': 0.0, 'precision_macro': 0.0, 'recall_macro': 0.0}
    
    # Add metadata
    metrics['total_flows'] = len(results_df)
    metrics['valid_predictions'] = len(valid_df)
    metrics['invalid_predictions'] = len(results_df) - len(valid_df)
    metrics['invalid_rate'] = (len(results_df) - len(valid_df)) / len(results_df)
    metrics['dataset'] = dataset
    metrics['model'] = "multi-provider (gemini+groq)"
    metrics['timestamp'] = datetime.now().isoformat()
    
    # Save metrics
    metrics_file = Path(output_dir) / "metrics.json"
    save_metrics(metrics, metrics_file)
    print(f"✓ Saved metrics to {metrics_file}")
    
    # Save provider stats
    stats = llm_client.get_stats()
    stats_file = Path(output_dir) / "provider_stats.json"
    with open(stats_file, 'w') as f:
        json.dump(stats, f, indent=2)
    print(f"✓ Saved provider stats to {stats_file}")
    
    # Print results
    print(f"\n{'=' * 60}")
    print("Test Results")
    print(f"{'=' * 60}")
    print(f"Total flows: {metrics['total_flows']}")
    print(f"Valid predictions: {metrics['valid_predictions']} ({metrics['valid_predictions']/metrics['total_flows']*100:.1f}%)")
    print(f"Invalid rate: {metrics['invalid_rate']*100:.2f}%")
    print(f"\nMetrics (on valid predictions):")
    print(f"  Accuracy:  {metrics['accuracy']:.4f}")
    print(f"  F1 (macro): {metrics['f1_macro']:.4f}")
    print(f"  Precision: {metrics['precision_macro']:.4f}")
    print(f"  Recall:    {metrics['recall_macro']:.4f}")
    
    # Provider breakdown
    provider_counts = results_df['provider'].value_counts()
    print(f"\nProvider Usage:")
    for provider, count in provider_counts.items():
        print(f"  {provider}: {count} ({count/len(results_df)*100:.1f}%)")
    
    # Print multi-provider stats
    llm_client.print_stats()
    
    print(f"\n✓ Zero-shot classification complete!")


def main():
    parser = argparse.ArgumentParser(description="Run zero-shot LLM classification (multi-provider)")
    parser.add_argument(
        "--dataset",
        type=str,
        required=True,
        choices=["bot", "ton", "both"],
        help="Dataset to test on"
    )
    parser.add_argument(
        "--mode",
        type=str,
        required=True,
        choices=["debug", "test"],
        help="Mode: debug (validation) or test (full test set)"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=200,
        help="Number of flows for debug mode (default: 200)"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for sampling (default: 42)"
    )
    
    args = parser.parse_args()
    
    datasets = ["bot", "ton"] if args.dataset == "both" else [args.dataset]
    
    for dataset in datasets:
        if args.mode == "debug":
            run_zeroshot_debug(dataset, limit=args.limit, seed=args.seed)
        else:
            run_zeroshot_test(dataset)
        
        if len(datasets) > 1:
            print("\n" + "="*60 + "\n")


if __name__ == "__main__":
    main()
