#!/usr/bin/env python3
"""
LLM Variance Check (Phase 9, Task 9.2)

Runs the same configuration 3 times on 200 test flows with cache disabled
to measure LLM output variance.

This checks whether results are stable across runs or if there's significant
variance due to LLM non-determinism.

Usage:
    python scripts/run_variance_check.py --config e1 --dataset bot --n-flows 200 --n-runs 3
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import numpy as np
import json
from datetime import datetime
from tqdm import tqdm
import joblib

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data import load_splits
from src.llm import call_llm
from src.prompts import format_flow_to_json
from src.evaluate import bootstrap_ci
from sklearn.metrics import accuracy_score, f1_score


def run_zero_shot_variance(
    dataset: str,
    n_flows: int,
    n_runs: int,
    seed: int
) -> dict:
    """
    Run zero-shot classification multiple times to check variance.
    
    Args:
        dataset: 'bot' or 'ton'
        n_flows: Number of flows to test
        n_runs: Number of runs
        seed: Random seed for flow selection
    
    Returns:
        Dict with results from all runs
    """
    # Load test split
    splits = load_splits(dataset=dataset)
    test_df = splits['test']
    
    # Sample flows
    rng = np.random.RandomState(seed)
    sample_indices = rng.choice(len(test_df), size=n_flows, replace=False)
    test_sample = test_df.iloc[sample_indices].copy()
    
    print(f"Testing on {len(test_sample)} flows from {dataset} dataset")
    print()
    
    # Run multiple times
    all_predictions = {}
    
    for run_id in range(n_runs):
        print(f"Run {run_id + 1}/{n_runs}...")
        
        predictions = []
        
        for idx, row in tqdm(test_sample.iterrows(), total=len(test_sample), desc=f"Run {run_id+1}"):
            true_label = row['Attack']
            flow_dict = row.to_dict()
            flow_json = format_flow_to_json(flow_dict)
            
            # Build prompt
            prompt = f"""You are a network intrusion detection expert. Classify the following network flow.

**Flow to Classify:**
{flow_json}

**Task:** Classify as one of: Benign, DDoS, DoS, Reconnaissance, Theft, Attack

Output JSON: {{"label": "<class>", "reason": "<explanation>"}}
"""
            
            # Call LLM with run-specific salt to disable cache
            try:
                # Disable cache by adding unique salt to system message
                messages = [
                    {"role": "system", "content": f"Run ID: {run_id}_{idx}_{datetime.now().isoformat()}"},
                    {"role": "user", "content": prompt}
                ]
                
                response = call_llm(
                    messages=messages,
                    model="gpt-6-luna",
                    response_format={"type": "json_object"}
                )
                
                result = json.loads(response)
                predicted_label = result.get('label', 'Benign')
                reason = result.get('reason', '')
                
            except Exception as e:
                predicted_label = 'Benign'
                reason = f"Error: {str(e)}"
            
            predictions.append({
                'flow_id': idx,
                'true_label': true_label,
                'predicted_label': predicted_label,
                'is_correct': (predicted_label == true_label),
                'reason': reason
            })
        
        pred_df = pd.DataFrame(predictions)
        all_predictions[f'run_{run_id}'] = pred_df
        
        # Compute metrics for this run
        y_true = pred_df['true_label'].values
        y_pred = pred_df['predicted_label'].values
        
        accuracy = accuracy_score(y_true, y_pred)
        f1 = f1_score(y_true, y_pred, average='macro', zero_division=0)
        
        print(f"  Accuracy: {accuracy*100:.2f}%")
        print(f"  F1:       {f1*100:.2f}%")
        print()
    
    return all_predictions


def analyze_variance(all_predictions: dict) -> dict:
    """
    Analyze variance across runs.
    
    Args:
        all_predictions: Dict mapping run_id to prediction DataFrame
    
    Returns:
        Dict with variance analysis
    """
    n_runs = len(all_predictions)
    run_ids = sorted(all_predictions.keys())
    
    # Get flow IDs (should be same across runs)
    flow_ids = all_predictions[run_ids[0]]['flow_id'].values
    
    # Compute metrics per run
    run_metrics = []
    
    for run_id in run_ids:
        pred_df = all_predictions[run_id]
        y_true = pred_df['true_label'].values
        y_pred = pred_df['predicted_label'].values
        
        accuracy = accuracy_score(y_true, y_pred)
        f1 = f1_score(y_true, y_pred, average='macro', zero_division=0)
        
        run_metrics.append({
            'run': run_id,
            'accuracy': accuracy,
            'f1': f1
        })
    
    metrics_df = pd.DataFrame(run_metrics)
    
    # Compute variance statistics
    accuracy_mean = metrics_df['accuracy'].mean()
    accuracy_std = metrics_df['accuracy'].std()
    f1_mean = metrics_df['f1'].mean()
    f1_std = metrics_df['f1'].std()
    
    # Compute agreement across runs
    # For each flow, check if all runs gave same prediction
    agreement_per_flow = []
    
    for flow_id in flow_ids:
        predictions_for_flow = []
        
        for run_id in run_ids:
            pred_df = all_predictions[run_id]
            pred = pred_df[pred_df['flow_id'] == flow_id]['predicted_label'].values[0]
            predictions_for_flow.append(pred)
        
        # Check if all predictions agree
        all_agree = len(set(predictions_for_flow)) == 1
        agreement_per_flow.append(all_agree)
    
    agreement_rate = np.mean(agreement_per_flow)
    
    return {
        'n_runs': n_runs,
        'n_flows': len(flow_ids),
        'accuracy_mean': float(accuracy_mean),
        'accuracy_std': float(accuracy_std),
        'f1_mean': float(f1_mean),
        'f1_std': float(f1_std),
        'agreement_rate': float(agreement_rate),
        'disagreement_rate': float(1 - agreement_rate),
        'per_run_metrics': metrics_df.to_dict('records')
    }


def main():
    parser = argparse.ArgumentParser(
        description="Run LLM variance check"
    )
    parser.add_argument(
        "--config",
        default="e0a_zeroshot",
        help="Configuration to test (default: e0a_zeroshot)"
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["bot", "ton"],
        help="Dataset to test"
    )
    parser.add_argument(
        "--n-flows",
        type=int,
        default=200,
        help="Number of flows to test (default: 200)"
    )
    parser.add_argument(
        "--n-runs",
        type=int,
        default=3,
        help="Number of runs (default: 3)"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for flow selection (default: 42)"
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("LLM VARIANCE CHECK")
    print("=" * 80)
    print(f"Configuration: {args.config}")
    print(f"Dataset: {args.dataset}")
    print(f"Flows: {args.n_flows}")
    print(f"Runs: {args.n_runs}")
    print()
    
    # Currently only supports zero-shot
    if args.config != 'e0a_zeroshot':
        print(f"ERROR: Variance check currently only supports e0a_zeroshot")
        print(f"Requested: {args.config}")
        sys.exit(1)
    
    # Run variance check
    all_predictions = run_zero_shot_variance(
        dataset=args.dataset,
        n_flows=args.n_flows,
        n_runs=args.n_runs,
        seed=args.seed
    )
    
    # Analyze variance
    print("=" * 80)
    print("VARIANCE ANALYSIS")
    print("=" * 80)
    
    analysis = analyze_variance(all_predictions)
    
    print(f"\nMetrics across {analysis['n_runs']} runs:")
    print(f"  Accuracy: {analysis['accuracy_mean']*100:.2f}% ± {analysis['accuracy_std']*100:.2f}%")
    print(f"  F1:       {analysis['f1_mean']*100:.2f}% ± {analysis['f1_std']*100:.2f}%")
    print()
    print(f"Agreement rate: {analysis['agreement_rate']*100:.1f}%")
    print(f"  ({analysis['agreement_rate']*analysis['n_flows']:.0f}/{analysis['n_flows']} flows had identical predictions across all runs)")
    print()
    print(f"Disagreement rate: {analysis['disagreement_rate']*100:.1f}%")
    print(f"  ({analysis['disagreement_rate']*analysis['n_flows']:.0f}/{analysis['n_flows']} flows had different predictions across runs)")
    
    # Save results
    root = Path(__file__).parent.parent
    output_dir = root / "runs" / "final"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    output_path = output_dir / f"variance_check_{args.dataset}.json"
    
    output = {
        'config': args.config,
        'dataset': args.dataset,
        'n_flows': args.n_flows,
        'n_runs': args.n_runs,
        'seed': args.seed,
        'timestamp': datetime.now().isoformat(),
        'analysis': analysis
    }
    
    with open(output_path, 'w') as f:
        json.dump(output, f, indent=2)
    
    print()
    print(f"✓ Results saved to {output_path}")
    print("=" * 80)


if __name__ == "__main__":
    main()
