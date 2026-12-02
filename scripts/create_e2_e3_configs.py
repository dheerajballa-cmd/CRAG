"""
Create E2 and E3 configuration files based on retrieval metrics.

This script reads the retrieval metrics computed on validation and
creates frozen config files for E2 (numeric retrieval) and E3 (hybrid retrieval).

Must be run AFTER compute_retrieval_metrics.py.
"""

import argparse
import json
from pathlib import Path
import yaml
import sys


def load_retrieval_metrics(dataset: str) -> dict:
    """Load retrieval metrics from JSON file."""
    root = Path(__file__).parent.parent
    metrics_path = root / "runs" / f"retrieval_metrics_{dataset}.json"
    
    if not metrics_path.exists():
        print(f"ERROR: Retrieval metrics not found at {metrics_path}")
        print("Run scripts/compute_retrieval_metrics.py first")
        sys.exit(1)
    
    with open(metrics_path) as f:
        return json.load(f)


def create_e2_config(dataset: str, k: int, metrics: dict) -> dict:
    """
    Create E2 configuration (numeric retrieval, channel A only).
    """
    # Get channel A metrics for chosen k
    k_str = str(k)
    channel_a_metrics = metrics["channel_a"][k_str]
    
    config = {
        "name": "E2 (Numeric Retrieval)",
        "description": "Channel A only: FAISS IndexFlatL2 retrieval over numeric vectors",
        "retrieval": {
            "mode": "channel_a",
            "k": k,
            "k_tuning": {
                "validation_flows": "all",  # Computed on full validation set
                "values_tested": [3, 5, 10],
                "selection_criterion": "hit_rate + 0.5 * precision",
                "metrics_at_k": {
                    "precision": channel_a_metrics["precision"],
                    "hit_rate": channel_a_metrics["hit_rate"],
                    "mrr": channel_a_metrics["mrr"]
                }
            }
        },
        "library": {
            "path": f"runs/library_e1s_{dataset}",
            "type": "structured",
            "index_numeric": "index_numeric.faiss",
            "distance_metric": "L2"
        },
        "classification": {
            "prompt_type": "structured_classification",
            "context_source": "numeric_retrieval",
            "max_retries": 1
        },
        "frozen": True,
        "frozen_date": "2024-11-27"
    }
    
    return config


def create_e3_config(dataset: str, k: int, metrics: dict) -> dict:
    """
    Create E3 configuration (hybrid retrieval with RRF).
    """
    # Get hybrid metrics for chosen k
    k_str = str(k)
    hybrid_metrics = metrics["hybrid"][k_str]
    channel_a_metrics = metrics["channel_a"][k_str]
    channel_b_metrics = metrics["channel_b"][k_str]
    
    config = {
        "name": "E3 (Hybrid Retrieval with RRF)",
        "description": "Reciprocal Rank Fusion of channel A (numeric) and channel B (text)",
        "retrieval": {
            "mode": "hybrid",
            "k": k,
            "rrf_c": 60,
            "k_tuning": {
                "validation_flows": "all",  # Computed on full validation set
                "values_tested": [3, 5, 10],
                "selection_criterion": "hit_rate + 0.5 * precision",
                "metrics_at_k": {
                    "precision": hybrid_metrics["precision"],
                    "hit_rate": hybrid_metrics["hit_rate"],
                    "mrr": hybrid_metrics["mrr"]
                }
            },
            "component_metrics": {
                "channel_a": {
                    "precision": channel_a_metrics["precision"],
                    "hit_rate": channel_a_metrics["hit_rate"],
                    "mrr": channel_a_metrics["mrr"]
                },
                "channel_b": {
                    "precision": channel_b_metrics["precision"],
                    "hit_rate": channel_b_metrics["hit_rate"],
                    "mrr": channel_b_metrics["mrr"]
                }
            }
        },
        "library": {
            "path": f"runs/library_e1s_{dataset}",
            "type": "structured",
            "index_numeric": "index_numeric.faiss",
            "index_text": "index_text.faiss",
            "embedding_model": "all-MiniLM-L6-v2",
            "embedding_dim": 384
        },
        "classification": {
            "prompt_type": "structured_classification",
            "context_source": "hybrid_retrieval",
            "max_retries": 1
        },
        "frozen": True,
        "frozen_date": "2024-11-27"
    }
    
    return config


def save_config(config: dict, path: Path):
    """Save configuration to YAML file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(path, 'w') as f:
        yaml.dump(config, f, default_flow_style=False, sort_keys=False)
    
    print(f"✓ Created {path}")


def print_summary(dataset: str, e2_k: int, e3_k: int, metrics: dict):
    """Print summary of configuration creation."""
    print(f"\n{'='*60}")
    print(f"CONFIGURATION SUMMARY - {dataset.upper()}")
    print(f"{'='*60}\n")
    
    print(f"E2 (Numeric Retrieval, Channel A):")
    print(f"  k = {e2_k}")
    print(f"  Precision@{e2_k}: {metrics['channel_a'][str(e2_k)]['precision']:.4f}")
    print(f"  Hit@{e2_k}:       {metrics['channel_a'][str(e2_k)]['hit_rate']:.4f}")
    print(f"  MRR:             {metrics['channel_a'][str(e2_k)]['mrr']:.4f}")
    
    print(f"\nE3 (Hybrid Retrieval with RRF):")
    print(f"  k = {e3_k}")
    print(f"  Precision@{e3_k}: {metrics['hybrid'][str(e3_k)]['precision']:.4f}")
    print(f"  Hit@{e3_k}:       {metrics['hybrid'][str(e3_k)]['hit_rate']:.4f}")
    print(f"  MRR:             {metrics['hybrid'][str(e3_k)]['mrr']:.4f}")
    
    # Compare E3 vs E2
    e2_prec = metrics['channel_a'][str(e2_k)]['precision']
    e3_prec = metrics['hybrid'][str(e3_k)]['precision']
    improvement = e3_prec - e2_prec
    
    print(f"\nExpected E3 improvement over E2:")
    print(f"  Δ Precision: {improvement:+.4f} ({improvement/e2_prec*100:+.1f}%)")
    
    if improvement > 0:
        print("  → H2 supported: Hybrid retrieval beats single-channel numeric")
    else:
        print("  ⚠ H2 not supported on retrieval metrics alone")
        print("  → Will verify with LLM classification performance")


def main():
    parser = argparse.ArgumentParser(
        description="Create E2 and E3 configuration files from retrieval metrics"
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["bot", "ton"],
        help="Dataset to create configs for"
    )
    parser.add_argument(
        "--e2-k",
        type=int,
        help="Override recommended k for E2 (default: use recommendation)"
    )
    parser.add_argument(
        "--e3-k",
        type=int,
        help="Override recommended k for E3 (default: use recommendation)"
    )
    
    args = parser.parse_args()
    
    # Load retrieval metrics
    print(f"Loading retrieval metrics for {args.dataset}...")
    metrics = load_retrieval_metrics(args.dataset)
    
    # Get k values
    recommendations = metrics.get("recommendations", {})
    
    if args.e2_k:
        e2_k = args.e2_k
        print(f"Using user-specified k={e2_k} for E2")
    else:
        e2_k = recommendations.get("e2")
        if e2_k is None:
            print("ERROR: No recommendation found for E2 and no --e2-k specified")
            sys.exit(1)
        print(f"Using recommended k={e2_k} for E2")
    
    if args.e3_k:
        e3_k = args.e3_k
        print(f"Using user-specified k={e3_k} for E3")
    else:
        e3_k = recommendations.get("e3")
        if e3_k is None:
            print("ERROR: No recommendation found for E3 and no --e3-k specified")
            sys.exit(1)
        print(f"Using recommended k={e3_k} for E3")
    
    # Create configs
    root = Path(__file__).parent.parent
    
    e2_config = create_e2_config(args.dataset, e2_k, metrics)
    e2_path = root / "configs" / f"e2_{args.dataset}.yaml"
    save_config(e2_config, e2_path)
    
    e3_config = create_e3_config(args.dataset, e3_k, metrics)
    e3_path = root / "configs" / f"e3_{args.dataset}.yaml"
    save_config(e3_config, e3_path)
    
    # Print summary
    print_summary(args.dataset, e2_k, e3_k, metrics)
    
    print(f"\n{'='*60}")
    print("NEXT STEPS")
    print(f"{'='*60}")
    print("\n1. Review the config files:")
    print(f"   - {e2_path}")
    print(f"   - {e3_path}")
    print("\n2. Proceed to Phase 6 Task #5:")
    print(f"   python scripts/run_e2_test.py --dataset {args.dataset} --limit 50")
    print(f"   python scripts/run_e3_test.py --dataset {args.dataset} --limit 50")
    print()


if __name__ == "__main__":
    main()
