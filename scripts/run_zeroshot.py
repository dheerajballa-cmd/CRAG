"""
Run Zero-Shot LLM Baseline (Phase 3)

This script runs zero-shot classification on network flows using an LLM.
It supports:
- Testing on a small validation subset (debug mode)
- Full test set evaluation via Batch API
- Cost tracking and invalid output handling

Usage:
    # Debug mode: test on 200 validation flows
    python scripts/run_zeroshot.py --dataset bot --mode debug --limit 200
    
    # Full test run via Batch API
    python scripts/run_zeroshot.py --dataset bot --mode test
    python scripts/run_zeroshot.py --dataset ton --mode test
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
from src.llm import LLMClient
from src.baselines import compute_metrics, save_metrics


def classify_flow(
    row: pd.Series,
    classes: List[str],
    dataset_name: str,
    llm_client: LLMClient,
    max_retries: int = 1
) -> Tuple[str, str, str, bool]:
    """
    Classify a single flow using zero-shot LLM.
    
    Args:
        row: Flow data as pandas Series
        classes: List of valid class names
        dataset_name: Name of dataset
        llm_client: LLM client instance
        max_retries: Maximum retry attempts for invalid output
    
    Returns:
        Tuple of (predicted_label, reason, evidence, is_valid)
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
                return output.label, output.reason, output.evidence, True
            elif attempt < max_retries:
                # Retry with error message
                retry_prompt = f"{prompt}\n\nYour previous response had an error: {error_msg}\nPlease try again with a valid label."
                prompt = retry_prompt
            else:
                # Out of retries, return invalid
                return output.label, output.reason, output.evidence, False
                
        except Exception as e:
            if attempt < max_retries:
                # Retry on exception
                continue
            else:
                # Out of retries, return error
                return "ERROR", f"Failed to parse: {str(e)}", "", False
    
    # Should not reach here
    return "ERROR", "Unknown error", "", False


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
    print(f"Zero-Shot Debug Mode: {dataset.upper()}")
    print(f"{'=' * 60}\n")
    
    # Load validation split
    splits = load_splits(dataset)
    val_df = splits['val']
    
    # Sample flows
    if limit < len(val_df):
        val_df = val_df.sample(n=limit, random_state=seed)
    
    print(f"Testing on {len(val_df)} validation flows\n")
    
    # Get classes
    config = DataConfig()
    ds_config = config.get_dataset_config(dataset)
    classes = ds_config['classes']
    
    print(f"Classes: {classes}\n")
    
    # Initialize LLM client (using Groq by default)
    llm_client = LLMClient(
        model="qwen/qwen3.8-27b",
        provider="groq"
    )
    
    # Classify flows
    results = []
    invalid_count = 0
    
    for idx, (_, row) in enumerate(tqdm(val_df.iterrows(), total=len(val_df), desc="Classifying")):
        true_label = row['Attack']
        
        pred_label, reason, evidence, is_valid = classify_flow(
            row, classes, dataset, llm_client, max_retries=1
        )
        
        if not is_valid:
            invalid_count += 1
        
        results.append({
            'true': true_label,
            'predicted': pred_label,
            'reason': reason,
            'evidence': evidence,
            'is_valid': is_valid
        })
        
        # Print first few for inspection
        if idx < 5:
            print(f"\n--- Flow {idx + 1} ---")
            print(f"True: {true_label}")
            print(f"Predicted: {pred_label}")
            print(f"Valid: {is_valid}")
            print(f"Reason: {reason[:100]}...")
    
    # Create results DataFrame
    results_df = pd.DataFrame(results)
    
    # Compute metrics (only on valid predictions)
    valid_results = results_df[results_df['is_valid']]
    
    if len(valid_results) > 0:
        y_true = valid_results['true'].to_numpy(dtype=str)
        y_pred = valid_results['predicted'].to_numpy(dtype=str)
        
        metrics = compute_metrics(y_true, y_pred, classes)
        
        print(f"\n{'=' * 60}")
        print(f"Debug Results")
        print(f"{'=' * 60}\n")
        print(f"Total flows: {len(results_df)}")
        print(f"Valid predictions: {len(valid_results)} ({len(valid_results)/len(results_df)*100:.1f}%)")
        print(f"Invalid predictions: {invalid_count} ({invalid_count/len(results_df)*100:.1f}%)")
        print(f"\nMetrics (on valid predictions only):")
        print(f"  Accuracy:  {metrics['accuracy']:.4f}")
        print(f"  F1 (macro): {metrics['f1_macro']:.4f}")
        print(f"  Precision: {metrics['precision_macro']:.4f}")
        print(f"  Recall:    {metrics['recall_macro']:.4f}")
        
        # Show sample of invalid predictions
        if invalid_count > 0:
            print(f"\n⚠️  Invalid Predictions Sample:")
            invalid_samples = results_df[~results_df['is_valid']].head(5)
            for idx, row in invalid_samples.iterrows():
                print(f"  - Predicted: '{row['predicted']}' (not in class list)")
    else:
        print(f"\n⚠️  All predictions were invalid!")
    
    # Print cost summary
    cost_summary = llm_client.get_cost_summary()
    print(f"\n{'=' * 60}")
    print(f"Cost Summary")
    print(f"{'=' * 60}")
    print(f"Total calls: {cost_summary['total_calls']}")
    print(f"Total tokens: {cost_summary['total_tokens']:,}")
    print(f"  Input: {cost_summary['total_input_tokens']:,}")
    print(f"  Output: {cost_summary['total_output_tokens']:,}")
    print(f"Total cost: ${cost_summary['total_cost']:.4f}")
    print(f"Avg tokens/call: {cost_summary['total_tokens'] / max(cost_summary['total_calls'], 1):.1f}")
    
    return results_df, metrics if len(valid_results) > 0 else None


def run_zeroshot_test(dataset: str, limit: int = None):
    """
    Run zero-shot classification on full test set.
    
    Args:
        dataset: 'bot' or 'ton'
        limit: Optional limit on number of flows to test
    """
    print(f"\n{'=' * 60}")
    print(f"Zero-Shot Test Mode: {dataset.upper()}")
    print(f"{'=' * 60}\n")
    
    # Load test split
    splits = load_splits(dataset)
    test_df = splits['test']
    
    # Apply limit if specified
    if limit and limit < len(test_df):
        test_df = test_df.sample(n=limit, random_state=42)
        print(f"Test set (limited): {len(test_df)} flows\n")
    else:
        print(f"Test set: {len(test_df)} flows\n")
    
    # Get classes
    config = DataConfig()
    ds_config = config.get_dataset_config(dataset)
    classes = ds_config['classes']
    
    print(f"Classes: {classes}\n")
    
    # Initialize LLM client (using Groq by default)
    llm_client = LLMClient(
        model="qwen/qwen3.8-27b",
        provider="groq"
    )
    
    # Classify flows
    results = []
    invalid_count = 0
    
    print("Classifying test flows...")
    for idx, (_, row) in enumerate(tqdm(test_df.iterrows(), total=len(test_df))):
        true_label = row['Attack']
        
        pred_label, reason, evidence, is_valid = classify_flow(
            row, classes, dataset, llm_client, max_retries=1
        )
        
        if not is_valid:
            invalid_count += 1
        
        results.append({
            'flow_id': idx,
            'true': true_label,
            'predicted': pred_label,
            'reason': reason,
            'evidence': evidence,
            'is_valid': is_valid
        })
    
    # Create results DataFrame
    results_df = pd.DataFrame(results)
    
    # Save predictions
    run_dir = Path(f"runs/e0a_zeroshot_{dataset}")
    run_dir.mkdir(parents=True, exist_ok=True)
    
    predictions_path = run_dir / "predictions.csv"
    results_df.to_csv(predictions_path, index=False)
    print(f"\nSaved predictions: {predictions_path}")
    
    # Compute metrics (only on valid predictions)
    valid_results = results_df[results_df['is_valid']]
    
    if len(valid_results) > 0:
        y_true = valid_results['true'].to_numpy(dtype=str)
        y_pred = valid_results['predicted'].to_numpy(dtype=str)
        
        metrics = compute_metrics(y_true, y_pred, classes)
        
        # Add metadata
        metrics['total_flows'] = len(results_df)
        metrics['valid_predictions'] = len(valid_results)
        metrics['invalid_predictions'] = invalid_count
        metrics['invalid_rate'] = invalid_count / len(results_df)
        metrics['model'] = llm_client.model
        metrics['run_date'] = datetime.now().isoformat()
        
        # Save metrics
        metrics_path = run_dir / "metrics.json"
        save_metrics(metrics, metrics_path)
        
        print(f"\n{'=' * 60}")
        print(f"Test Results")
        print(f"{'=' * 60}\n")
        print(f"Total flows: {len(results_df)}")
        print(f"Valid predictions: {len(valid_results)} ({len(valid_results)/len(results_df)*100:.1f}%)")
        print(f"Invalid predictions: {invalid_count} ({invalid_count/len(results_df)*100:.1f}%)")
        print(f"\nMetrics (on valid predictions only):")
        print(f"  Accuracy:  {metrics['accuracy']:.4f}")
        print(f"  F1 (macro): {metrics['f1_macro']:.4f}")
        print(f"  Precision: {metrics['precision_macro']:.4f}")
        print(f"  Recall:    {metrics['recall_macro']:.4f}")
        print(f"  Benign FPR: {metrics['benign_fpr']:.4f}")
        print(f"  Attack Miss Rate: {metrics['attack_miss_rate']:.4f}")
    else:
        print(f"\n⚠️  All predictions were invalid!")
        metrics = None
    
    # Save cost information
    cost_summary = llm_client.get_cost_summary()
    cost_path = run_dir / "cost.json"
    with open(cost_path, 'w') as f:
        json.dump(cost_summary, f, indent=2)
    print(f"\nSaved cost summary: {cost_path}")
    
    print(f"\n{'=' * 60}")
    print(f"Cost Summary")
    print(f"{'=' * 60}")
    print(f"Model: {cost_summary.get('model', 'unknown')}")
    print(f"Total calls: {cost_summary['total_calls']}")
    print(f"Total tokens: {cost_summary['total_tokens']:,}")
    print(f"  Input: {cost_summary['total_input_tokens']:,}")
    print(f"  Output: {cost_summary['total_output_tokens']:,}")
    print(f"Total cost: ${cost_summary['total_cost']:.4f}")
    print(f"Avg tokens/call: {cost_summary['total_tokens'] / max(cost_summary['total_calls'], 1):.1f}")
    
    # Save prompt template
    sample_flow = test_df.iloc[0].to_dict()
    flow_json = format_flow_to_json(sample_flow)
    prompt = get_zeroshot_classification_prompt(flow_json, classes, dataset)
    
    prompt_path = run_dir / "prompt_template.txt"
    with open(prompt_path, 'w', encoding='utf-8') as f:
        f.write(prompt)
    print(f"Saved prompt template: {prompt_path}")
    
    print(f"\n{'=' * 60}")
    print(f"Zero-shot evaluation complete: {dataset.upper()}")
    print(f"Results saved to: {run_dir}")
    print(f"{'=' * 60}\n")
    
    return results_df, metrics


def main():
    parser = argparse.ArgumentParser(
        description="Run zero-shot LLM classification (Phase 3)"
    )
    parser.add_argument(
        '--dataset',
        type=str,
        required=True,
        choices=['bot', 'ton', 'both'],
        help='Dataset to run: bot, ton, or both'
    )
    parser.add_argument(
        '--mode',
        type=str,
        default='debug',
        choices=['debug', 'test'],
        help='Mode: debug (validation subset) or test (full test set)'
    )
    parser.add_argument(
        '--limit',
        type=int,
        default=200,
        help='Number of flows for debug mode, or max flows for test mode (default: 200 for debug, all for test)'
    )
    parser.add_argument(
        '--seed',
        type=int,
        default=42,
        help='Random seed for sampling (default: 42)'
    )
    
    args = parser.parse_args()
    
    datasets = ['bot', 'ton'] if args.dataset == 'both' else [args.dataset]
    
    for dataset in datasets:
        if args.mode == 'debug':
            run_zeroshot_debug(dataset, limit=args.limit, seed=args.seed)
        else:
            # For test mode, use limit if specified
            limit = args.limit if args.limit != 200 else None  # 200 is debug default, None means all for test
            run_zeroshot_test(dataset, limit=limit)
    
    print("\n✓ Zero-shot classification complete!")


if __name__ == "__main__":
    main()
