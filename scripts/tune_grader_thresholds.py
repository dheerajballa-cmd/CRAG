"""
Tune Grader Thresholds (Phase 7, Task 7.4)

Grid search over (hi, lo) thresholds to maximize verdict accuracy.
This runs WITHOUT LLM to quickly evaluate many combinations.

Verdict accuracy = correctness of verdict assignment:
- Correct verdict: Kept rules predict true class, all agree
- Incorrect verdict: No kept rule predicts true class  
- Ambiguous verdict: Otherwise

Output: Best (hi, lo) pairs for LLM confirmation in Task 7.5
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import numpy as np
import json
from tqdm import tqdm
import joblib
from typing import Dict, List, Tuple

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data import load_splits
from src.structured_library import StructuredExperienceLibrary
from src.grader import grade
from src.features import to_vector
from src.retrieval import retrieve_hybrid


def evaluate_thresholds(
    library: StructuredExperienceLibrary,
    val_df: pd.DataFrame,
    scaler,
    rule_stats: pd.DataFrame,
    hi: float,
    lo: float,
    k: int = 5
) -> Dict:
    """
    Evaluate (hi, lo) thresholds on validation set.
    
    Returns verdict accuracy: share of flows where verdict correctly
    identifies whether kept rules predict the true class.
    """
    correct_verdicts = 0
    verdict_counts = {"Correct": 0, "Ambiguous": 0, "Incorrect": 0}
    
    for _, row in val_df.iterrows():
        true_label = row['Attack']
        flow_dict = row.to_dict()
        
        # Convert to numeric vector and text
        numeric_vec = to_vector(flow_dict, scaler)
        from src.prompts import format_flow_to_json
        flow_json = format_flow_to_json(flow_dict)
        
        # Retrieve hybrid top-k
        results = retrieve_hybrid(
            library=library,
            numeric_vec=numeric_vec,
            flow_json=flow_json,
            k=k,
            c=60
        )
        
        if not results:
            # No rules retrieved
            verdict_counts["Incorrect"] += 1
            correct_verdicts += 1  # Correctly identified as having no good rules
            continue
        
        # Extract rules and IDs
        rules = [r['entry'].rule for r in results]
        rule_ids = [r['entry'].flow_id for r in results]
        
        # Build rule stats dict
        stats_dict = {}
        for rule_id in rule_ids:
            if rule_id in rule_stats.index:
                stats_dict[rule_id] = {
                    'support': int(rule_stats.loc[rule_id, 'support']),
                    'precision': float(rule_stats.loc[rule_id, 'precision'])
                }
            else:
                stats_dict[rule_id] = {'support': 0, 'precision': 0.5}
        
        # Grade rules
        grader_result = grade(
            rules=rules,
            flow=flow_dict,
            rule_ids=rule_ids,
            rule_stats=stats_dict,
            hi=hi,
            lo=lo
        )
        
        verdict = grader_result.verdict
        verdict_counts[verdict] += 1
        
        # Check if verdict is correct
        if verdict == "Correct":
            # All kept rules should predict true label
            predictions = [r['predicts'] for r in grader_result.kept_rules]
            if predictions and all(p == true_label for p in predictions):
                correct_verdicts += 1
        elif verdict == "Incorrect":
            # No kept rule should predict true label
            predictions = [r['predicts'] for r in grader_result.kept_rules]
            if not predictions or not any(p == true_label for p in predictions):
                correct_verdicts += 1
        else:  # Ambiguous
            # Kept rules disagree or partial satisfaction
            # Count as correct if at least one predicts true label
            predictions = [r['predicts'] for r in grader_result.kept_rules]
            if predictions and any(p == true_label for p in predictions):
                correct_verdicts += 1
    
    accuracy = correct_verdicts / len(val_df)
    
    return {
        'hi': hi,
        'lo': lo,
        'accuracy': accuracy,
        'correct_verdicts': correct_verdicts,
        'total_flows': len(val_df),
        'verdict_counts': verdict_counts
    }


def grid_search(
    library: StructuredExperienceLibrary,
    val_df: pd.DataFrame,
    scaler,
    rule_stats: pd.DataFrame,
    hi_values: List[float],
    lo_values: List[float],
    k: int = 5
) -> List[Dict]:
    """
    Grid search over all (hi, lo) combinations.
    """
    results = []
    
    total_combinations = len(hi_values) * len(lo_values)
    
    with tqdm(total=total_combinations, desc="Grid search") as pbar:
        for hi in hi_values:
            for lo in lo_values:
                result = evaluate_thresholds(
                    library=library,
                    val_df=val_df,
                    scaler=scaler,
                    rule_stats=rule_stats,
                    hi=hi,
                    lo=lo,
                    k=k
                )
                results.append(result)
                pbar.update(1)
                pbar.set_postfix({'hi': hi, 'lo': lo, 'acc': f"{result['accuracy']:.3f}"})
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Tune grader thresholds via grid search"
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["bot", "ton"],
        help="Dataset to tune on"
    )
    parser.add_argument(
        "--k",
        type=int,
        default=5,
        help="Number of rules to retrieve (default: 5)"
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("GRADER THRESHOLD TUNING")
    print("=" * 80)
    print(f"Dataset: {args.dataset}")
    print(f"Retrieval k: {args.k}")
    print()
    
    # Paths
    root = Path(__file__).parent.parent
    library_path = root / "runs" / f"library_e1s_{args.dataset}"
    scaler_path = root / "data" / "processed" / f"scaler_{args.dataset}.joblib"
    
    # Check library exists
    if not library_path.exists():
        print(f"ERROR: Library not found at {library_path}")
        print(f"Run: python scripts/run_e1s_build.py --dataset {args.dataset}")
        sys.exit(1)
    
    # Load library
    print(f"Loading library from {library_path}...")
    library = StructuredExperienceLibrary.load(str(library_path))
    print(f"✓ Library loaded: {library.size()} rules")
    
    # Load rule stats
    stats_path = library_path / "rule_stats.parquet"
    if not stats_path.exists():
        print(f"ERROR: Rule stats not found at {stats_path}")
        sys.exit(1)
    
    rule_stats = pd.read_parquet(stats_path)
    rule_stats = rule_stats.set_index('flow_id')
    print(f"✓ Rule stats loaded: {len(rule_stats)} rules")
    print()
    
    # Load splits
    print("Loading validation split...")
    splits = load_splits(dataset=args.dataset)
    val_df = splits['val']
    print(f"✓ Validation flows: {len(val_df)}")
    print()
    
    # Load scaler
    scaler = joblib.load(scaler_path)
    print(f"✓ Scaler loaded")
    print()
    
    # Define grid
    hi_values = [0.6, 0.7, 0.8, 0.9]
    lo_values = [0.3, 0.5, 0.7]
    
    print(f"Grid: hi ∈ {hi_values}, lo ∈ {lo_values}")
    print(f"Total combinations: {len(hi_values) * len(lo_values)}")
    print()
    
    # Run grid search
    print("Running grid search...")
    print("-" * 80)
    results = grid_search(
        library=library,
        val_df=val_df,
        scaler=scaler,
        rule_stats=rule_stats,
        hi_values=hi_values,
        lo_values=lo_values,
        k=args.k
    )
    print("-" * 80)
    print()
    
    # Sort by accuracy
    results_sorted = sorted(results, key=lambda x: x['accuracy'], reverse=True)
    
    # Print top 5
    print("=" * 80)
    print("TOP 5 THRESHOLD COMBINATIONS")
    print("=" * 80)
    for i, r in enumerate(results_sorted[:5], 1):
        print(f"\n{i}. hi={r['hi']}, lo={r['lo']}")
        print(f"   Accuracy: {r['accuracy']*100:.2f}%")
        print(f"   Verdict counts: {r['verdict_counts']}")
    print()
    
    # Save results
    output_path = root / "runs" / f"grader_tuning_{args.dataset}.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    output = {
        'dataset': args.dataset,
        'k': args.k,
        'hi_values': hi_values,
        'lo_values': lo_values,
        'results': results_sorted,
        'best': results_sorted[0],
        'top_3': results_sorted[:3]
    }
    
    with open(output_path, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"✓ Results saved to {output_path}")
    print()
    
    print("=" * 80)
    print("NEXT STEPS")
    print("=" * 80)
    print("\n1. Review top 3 combinations above")
    print("\n2. Run LLM confirmation:")
    print(f"   python scripts/confirm_grader_thresholds.py --dataset {args.dataset}")
    print()


if __name__ == "__main__":
    main()
