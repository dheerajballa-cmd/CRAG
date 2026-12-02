"""
Tune τ (Tau) on Validation Data - Phase 4 Task #5

Grid search over τ ∈ {0.5, 0.6, 0.7, 0.8, 0.9} to find the best
cosine similarity threshold for rule injection.

Usage:
    python scripts/tune_tau.py --dataset bot --limit 300
    python scripts/tune_tau.py --dataset ton --limit 300
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import argparse
import json
import yaml
from dotenv import load_dotenv
import pandas as pd

from src.data import load_splits
from src.library import ExperienceLibrary
from src.llm import LLMClient
from src.pipeline import MAIDSPipeline

# Load environment
load_dotenv()


def run_validation_with_tau(
    pipeline: MAIDSPipeline,
    val_df: pd.DataFrame,
    tau: float,
    verbose: bool = False
) -> dict:
    """
    Run validation with a specific τ value.
    
    Args:
        pipeline: Configured MA-IDS pipeline
        val_df: Validation DataFrame
        tau: Cosine similarity threshold
        verbose: Show progress bar
    
    Returns:
        Dict with accuracy, macro_f1, and retrieval stats
    """
    # Temporarily set tau
    original_tau = pipeline.tau
    pipeline.tau = tau
    
    # Run test (validation split, but using test method)
    predictions_df, metrics = pipeline.test_library(
        test_df=val_df,
        label_col='Attack',
        verbose=verbose
    )
    
    # Restore original tau
    pipeline.tau = original_tau
    
    return {
        'tau': tau,
        'accuracy': metrics['accuracy'],
        'macro_f1': metrics['macro_f1'],
        'per_class_f1': metrics['per_class_f1'],
        'retrieval_stats': metrics['retrieval_stats'],
        'n_flows': len(predictions_df)
    }


def main():
    parser = argparse.ArgumentParser(description="Tune τ on validation data")
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["bot", "ton"],
        help="Dataset: bot (BoT-IoT) or ton (ToN-IoT)"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=300,
        help="Number of validation flows to use (default: 300)"
    )
    parser.add_argument(
        "--tau-values",
        nargs="+",
        type=float,
        default=[0.5, 0.6, 0.7, 0.8, 0.9],
        help="τ values to try (default: 0.5 0.6 0.7 0.8 0.9)"
    )
    parser.add_argument(
        "--library-path",
        type=str,
        default=None,
        help="Path to pre-built library (default: runs/library_e1_{dataset}/library)"
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("τ (TAU) TUNING ON VALIDATION DATA")
    print("=" * 80)
    print(f"Dataset: {args.dataset}")
    print(f"Validation flows: {args.limit}")
    print(f"τ values: {args.tau_values}")
    print("=" * 80)
    
    # Load class list
    with open("configs/classes.yaml") as f:
        config = yaml.safe_load(f)
    
    dataset_full = "BoT-IoT" if args.dataset == "bot" else "ToN-IoT"
    dataset_key = "bot_iot" if args.dataset == "bot" else "ton_iot"
    classes = config[dataset_key]['classes']
    
    print(f"\nClasses ({len(classes)}): {', '.join(classes)}")
    
    # Load splits
    print("\nLoading splits...")
    splits = load_splits(dataset=args.dataset)
    val_df = splits['val']
    
    # Limit validation flows
    if args.limit and args.limit < len(val_df):
        print(f"Limiting to {args.limit} validation flows")
        val_df = val_df.head(args.limit)
    
    print(f"Validation split: {len(val_df)} flows")
    
    # Load library
    if args.library_path:
        library_path = Path(args.library_path)
    else:
        library_path = Path(f"runs/library_e1_{args.dataset}/library")
    
    if not library_path.exists():
        print(f"\n✗ Error: Library not found at {library_path}")
        print("Please run E1 build first:")
        print(f"  python scripts/run_e1_build.py --dataset {args.dataset}")
        return
    
    print(f"\nLoading library from {library_path}...")
    library = ExperienceLibrary()
    library.load(library_path)
    print(f"✓ Loaded {library.size()} entries")
    
    # Initialize LLM client
    print("\nInitializing LLM client...")
    llm_client = LLMClient(
        model='qwen/qwen3.8-27b',
        provider='groq',
        temperature=0.0
    )
    
    # Initialize pipeline with dummy τ (will be overridden)
    pipeline = MAIDSPipeline(
        llm_client=llm_client,
        library=library,
        classes=classes,
        dataset_name=dataset_full,
        tau=0.7,  # Will be overridden
        enable_error_analysis=False  # Disabled for validation
    )
    
    # Grid search over τ values
    print("\n" + "=" * 80)
    print("GRID SEARCH")
    print("=" * 80)
    
    results = []
    for tau in sorted(args.tau_values):
        print(f"\nTesting τ = {tau}...")
        
        result = run_validation_with_tau(
            pipeline=pipeline,
            val_df=val_df,
            tau=tau,
            verbose=True
        )
        
        results.append(result)
        
        print(f"  Accuracy: {result['accuracy']:.4f}")
        print(f"  Macro F1: {result['macro_f1']:.4f}")
        print(f"  Injections: {result['retrieval_stats']['n_injections']}/{result['n_flows']}")
    
    # Find best τ
    print("\n" + "=" * 80)
    print("TUNING RESULTS")
    print("=" * 80)
    
    # Sort by macro F1
    results_sorted = sorted(results, key=lambda x: x['macro_f1'], reverse=True)
    best_result = results_sorted[0]
    
    print("\nAll results (sorted by macro F1):")
    print(f"{'τ':>6}  {'Accuracy':>10}  {'Macro F1':>10}  {'Injections':>12}")
    print("-" * 50)
    for r in results_sorted:
        marker = " ⭐" if r == best_result else ""
        print(f"{r['tau']:>6.1f}  {r['accuracy']:>10.4f}  {r['macro_f1']:>10.4f}  "
              f"{r['retrieval_stats']['n_injections']:>5}/{r['n_flows']:<5}{marker}")
    
    print(f"\n✓ Best τ: {best_result['tau']}")
    print(f"  Accuracy: {best_result['accuracy']:.4f}")
    print(f"  Macro F1: {best_result['macro_f1']:.4f}")
    
    # Save results
    output_dir = Path(f"runs/library_e1_{args.dataset}")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    tau_search_path = output_dir / "tau_search.json"
    with open(tau_search_path, "w") as f:
        json.dump({
            'dataset': dataset_full,
            'validation_flows': len(val_df),
            'tau_values_tested': args.tau_values,
            'results': results,
            'best_tau': best_result['tau'],
            'best_macro_f1': best_result['macro_f1']
        }, f, indent=2)
    
    print(f"\n✓ Results saved to {tau_search_path}")
    
    # Create/update config file
    config_path = Path("configs/e1.yaml")
    config_path.parent.mkdir(parents=True, exist_ok=True)
    
    e1_config = {
        'name': 'E1 (MA-IDS with Experience Library)',
        'description': 'Free-text error correction rules with channel B retrieval',
        'tau': best_result['tau'],
        'tau_tuning': {
            'validation_flows': len(val_df),
            'values_tested': args.tau_values,
            'best_macro_f1': best_result['macro_f1']
        },
        'library': {
            'path': str(library_path),
            'size': library.size(),
            'embedding_model': 'all-MiniLM-L6-v2',
            'embedding_dim': library.embedding_dim
        }
    }
    
    # Save for this dataset
    dataset_config_path = Path(f"configs/e1_{args.dataset}.yaml")
    with open(dataset_config_path, "w") as f:
        yaml.dump(e1_config, f, default_flow_style=False, sort_keys=False)
    
    print(f"✓ Config saved to {dataset_config_path}")
    
    # Get cost summary
    cost_summary = llm_client.get_cost_summary()
    print("\n" + "=" * 80)
    print("COST SUMMARY")
    print("=" * 80)
    print(f"Total calls: {cost_summary['total_calls']}")
    print(f"Total tokens: {cost_summary['total_tokens']:,}")
    print(f"Total cost: ${cost_summary['total_cost']:.4f}")
    print("=" * 80)


if __name__ == "__main__":
    main()
