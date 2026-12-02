"""
Compute retrieval metrics on validation set for channel A, B, and hybrid.

This script evaluates retrieval quality BEFORE any LLM calls to choose
the optimal k parameter. Metrics computed:
- Precision@5: share of retrieved rules that predict the true class
- Hit@5: 1 if any retrieved rule predicts the true class, 0 otherwise
- MRR (Mean Reciprocal Rank): 1/rank of first relevant rule

We test k ∈ {3, 5, 10} for all three retrieval modes.
"""

import argparse
import json
from pathlib import Path
import pandas as pd
import numpy as np
from typing import Dict, List
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from structured_library import StructuredExperienceLibrary
from features import to_vector, to_json
from retrieval import evaluate_retrieval_on_validation


def compute_metrics_for_all_modes(
    dataset: str,
    library_path: Path,
    val_path: Path,
    scaler_path: Path,
    k_values: List[int]
) -> Dict[str, Dict]:
    """
    Compute retrieval metrics for all modes and k values.
    
    Returns:
        Dict mapping mode -> k -> metrics
    """
    print(f"\n{'='*60}")
    print(f"Computing retrieval metrics for {dataset.upper()}")
    print(f"{'='*60}\n")
    
    # Load library
    print(f"Loading library from {library_path}...")
    library = StructuredExperienceLibrary.load(str(library_path))
    print(f"  Loaded {len(library.entries)} rules")
    
    # Load validation data
    print(f"\nLoading validation data from {val_path}...")
    val_df = pd.read_parquet(val_path)
    print(f"  Loaded {len(val_df)} validation flows")
    
    # Load scaler
    import joblib
    scaler = joblib.load(scaler_path)
    print(f"  Loaded scaler from {scaler_path}")
    
    # Compute metrics for each mode
    modes = ["channel_a", "channel_b", "hybrid"]
    results = {}
    
    for mode in modes:
        print(f"\n{'-'*60}")
        print(f"Mode: {mode.upper()}")
        print(f"{'-'*60}")
        
        mode_results = {}
        
        for k in k_values:
            print(f"\n  k={k}:")
            
            metrics = evaluate_retrieval_on_validation(
                library=library,
                val_df=val_df,
                scaler=scaler,
                mode=mode,
                k=k
            )
            
            mode_results[k] = metrics
            
            # Print metrics
            print(f"    Precision@{k}: {metrics['precision']:.4f}")
            print(f"    Hit@{k}:       {metrics['hit_rate']:.4f}")
            print(f"    MRR:          {metrics['mrr']:.4f}")
        
        results[mode] = mode_results
    
    return results


def print_comparison_table(results: Dict[str, Dict], k_values: List[int]):
    """Print a comparison table of all metrics."""
    print(f"\n{'='*60}")
    print("RETRIEVAL METRICS COMPARISON")
    print(f"{'='*60}\n")
    
    for metric_name in ["precision", "hit_rate", "mrr"]:
        metric_label = {
            "precision": "Precision@k",
            "hit_rate": "Hit@k",
            "mrr": "MRR"
        }[metric_name]
        
        print(f"\n{metric_label}:")
        print(f"  {'Mode':<15} ", end="")
        for k in k_values:
            print(f"k={k:<8}", end="")
        print()
        print(f"  {'-'*15} " + "-"*10*len(k_values))
        
        for mode in ["channel_b", "channel_a", "hybrid"]:
            mode_label = {
                "channel_b": "Text (B)",
                "channel_a": "Numeric (A)",
                "hybrid": "Hybrid (RRF)"
            }[mode]
            
            print(f"  {mode_label:<15} ", end="")
            for k in k_values:
                val = results[mode][k][metric_name]
                print(f"{val:.4f}   ", end="")
            print()


def save_results(results: Dict[str, Dict], output_path: Path):
    """Save results to JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\n✓ Results saved to {output_path}")


def analyze_and_recommend(results: Dict[str, Dict], k_values: List[int]) -> Dict[str, int]:
    """
    Analyze results and recommend k values for E2 and E3.
    
    Returns:
        Dict with recommendations for 'e2' (channel A) and 'e3' (hybrid)
    """
    print(f"\n{'='*60}")
    print("RECOMMENDATIONS")
    print(f"{'='*60}\n")
    
    recommendations = {}
    
    # E2: Channel A only
    print("E2 (Numeric retrieval, Channel A):")
    best_k_a = None
    best_score_a = -1
    
    for k in k_values:
        # Prioritize hit rate, then precision
        score = results["channel_a"][k]["hit_rate"] + 0.5 * results["channel_a"][k]["precision"]
        print(f"  k={k}: Hit@{k}={results['channel_a'][k]['hit_rate']:.4f}, "
              f"Precision@{k}={results['channel_a'][k]['precision']:.4f}, "
              f"Score={score:.4f}")
        
        if score > best_score_a:
            best_score_a = score
            best_k_a = k
    
    recommendations['e2'] = best_k_a
    print(f"  → Recommended k for E2: {best_k_a}")
    
    # E3: Hybrid
    print("\nE3 (Hybrid retrieval with RRF):")
    best_k_hybrid = None
    best_score_hybrid = -1
    
    for k in k_values:
        # Prioritize hit rate, then precision
        score = results["hybrid"][k]["hit_rate"] + 0.5 * results["hybrid"][k]["precision"]
        print(f"  k={k}: Hit@{k}={results['hybrid'][k]['hit_rate']:.4f}, "
              f"Precision@{k}={results['hybrid'][k]['precision']:.4f}, "
              f"Score={score:.4f}")
        
        if score > best_score_hybrid:
            best_score_hybrid = score
            best_k_hybrid = k
    
    recommendations['e3'] = best_k_hybrid
    print(f"  → Recommended k for E3: {best_k_hybrid}")
    
    # Hypothesis check
    print("\n" + "-"*60)
    print("H1 Check (Numeric should beat Text):")
    for k in k_values:
        a_prec = results["channel_a"][k]["precision"]
        b_prec = results["channel_b"][k]["precision"]
        diff = a_prec - b_prec
        status = "✓" if diff > 0 else "⚠"
        print(f"  k={k}: Channel A Prec={a_prec:.4f}, Channel B Prec={b_prec:.4f}, "
              f"Δ={diff:+.4f} {status}")
    
    return recommendations


def main():
    parser = argparse.ArgumentParser(
        description="Compute retrieval metrics on validation set"
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["bot", "ton"],
        help="Dataset to evaluate"
    )
    parser.add_argument(
        "--k-values",
        nargs="+",
        type=int,
        default=[3, 5, 10],
        help="k values to test (default: 3 5 10)"
    )
    
    args = parser.parse_args()
    
    # Paths
    root = Path(__file__).parent.parent
    library_path = root / "runs" / f"library_e1s_{args.dataset}"
    val_path = root / "data" / "splits" / f"{args.dataset}_val.parquet"
    scaler_path = root / "data" / "processed" / f"scaler_{args.dataset}.joblib"
    output_path = root / "runs" / f"retrieval_metrics_{args.dataset}.json"
    
    # Check paths exist
    if not library_path.exists():
        print(f"ERROR: Library not found at {library_path}")
        print("Run scripts/run_e1s_build.py first to build the structured library")
        sys.exit(1)
    
    if not val_path.exists():
        print(f"ERROR: Validation data not found at {val_path}")
        sys.exit(1)
    
    if not scaler_path.exists():
        print(f"ERROR: Scaler not found at {scaler_path}")
        sys.exit(1)
    
    # Compute metrics
    results = compute_metrics_for_all_modes(
        dataset=args.dataset,
        library_path=library_path,
        val_path=val_path,
        scaler_path=scaler_path,
        k_values=args.k_values
    )
    
    # Print comparison
    print_comparison_table(results, args.k_values)
    
    # Analyze and recommend
    recommendations = analyze_and_recommend(results, args.k_values)
    
    # Add recommendations to results
    results["recommendations"] = recommendations
    
    # Save results
    save_results(results, output_path)
    
    print(f"\n{'='*60}")
    print("NEXT STEPS")
    print(f"{'='*60}")
    print("\n1. Review the recommendations above")
    print("2. Create configs/e2.yaml and configs/e3.yaml with chosen k values")
    print("3. Proceed to Phase 6 Task #5: Run E2 and E3 on test set")
    print()


if __name__ == "__main__":
    main()
