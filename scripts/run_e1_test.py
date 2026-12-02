"""
Run E1 Test: Test Frozen Experience Library

This script implements Phase 4 Task #6:
- Load frozen library from build phase
- Disable Error Analysis Agent (Phase 2 = frozen library)
- Test on test split
- Save predictions, metrics, and cost

Usage:
    python scripts/run_e1_test.py --dataset bot --library-path runs/library_e1_bot/library
    python scripts/run_e1_test.py --dataset ton --limit 50
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import argparse
import json
import yaml
from dotenv import load_dotenv

from src.data import load_splits
from src.library import ExperienceLibrary
from src.llm import LLMClient
from src.pipeline import MAIDSPipeline, save_test_results

# Load environment
load_dotenv()


def main():
    parser = argparse.ArgumentParser(description="Test E1 frozen library")
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["bot", "ton"],
        help="Dataset: bot (BoT-IoT) or ton (ToN-IoT)"
    )
    parser.add_argument(
        "--library-path",
        type=str,
        default=None,
        help="Path to frozen library (default: runs/library_e1_{dataset}/library)"
    )
    parser.add_argument(
        "--tau",
        type=float,
        default=None,
        help="Tau threshold (default: load from config)"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit number of test flows (default: all)"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help="Output directory (default: runs/e1_{dataset})"
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("E1 TEST: FROZEN LIBRARY EVALUATION")
    print("=" * 80)
    print(f"Dataset: {args.dataset}")
    if args.limit:
        print(f"Flow limit: {args.limit}")
    print("=" * 80)
    
    # Load class list
    with open("configs/classes.yaml") as f:
        config = yaml.safe_load(f)
    
    dataset_full = "BoT-IoT" if args.dataset == "bot" else "ToN-IoT"
    dataset_key = "bot_iot" if args.dataset == "bot" else "ton_iot"
    classes = config[dataset_key]['classes']
    
    print(f"\nClasses ({len(classes)}): {', '.join(classes)}")
    
    # Load τ from config if not specified
    if args.tau is None:
        config_path = Path(f"configs/e1_{args.dataset}.yaml")
        if config_path.exists():
            with open(config_path) as f:
                e1_config = yaml.safe_load(f)
                args.tau = e1_config.get('tau', 0.7)
                print(f"\n✓ Loaded τ from config: {args.tau}")
        else:
            args.tau = 0.7
            print(f"\n⚠ Config not found, using default τ: {args.tau}")
    
    # Load splits
    print("\nLoading splits...")
    splits = load_splits(dataset=args.dataset)
    test_df = splits['test']
    
    # Apply limit if specified
    if args.limit:
        print(f"Limiting to {args.limit} flows for testing")
        test_df = test_df.head(args.limit)
    
    print(f"Test split: {len(test_df)} flows")
    print(f"Class distribution:\n{test_df['Attack'].value_counts()}")
    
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
    
    print(f"\nLoading frozen library from {library_path}...")
    library = ExperienceLibrary()
    library.load(library_path)
    print(f"✓ Loaded {library.size()} entries")
    
    # Initialize LLM client
    print("\nInitializing LLM client (Groq qwen/qwen3.8-27b)...")
    llm_client = LLMClient(
        model='qwen/qwen3.8-27b',
        provider='groq',
        temperature=0.0
    )
    
    # Initialize pipeline
    print(f"\nInitializing MA-IDS pipeline (τ={args.tau})...")
    pipeline = MAIDSPipeline(
        llm_client=llm_client,
        library=library,
        classes=classes,
        dataset_name=dataset_full,
        tau=args.tau,
        enable_error_analysis=False  # DISABLED for testing phase
    )
    
    # Test library
    print("\n" + "=" * 80)
    print("TESTING FROZEN LIBRARY")
    print("=" * 80)
    print("Note: Error Analysis Agent is DISABLED (Phase 2 = frozen library)")
    print("=" * 80)
    
    predictions_df, metrics = pipeline.test_library(
        test_df=test_df,
        label_col='Attack',
        verbose=True
    )
    
    # Print results
    print("\n" + "=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)
    print(f"Total flows: {len(predictions_df)}")
    print(f"Accuracy: {metrics['accuracy']:.4f}")
    print(f"Macro F1: {metrics['macro_f1']:.4f}")
    print(f"\nPer-class F1:")
    for cls, f1 in metrics['per_class_f1'].items():
        print(f"  {cls}: {f1:.4f}")
    
    print(f"\nRetrieval stats:")
    print(f"  Retrievals: {metrics['retrieval_stats']['n_retrievals']}")
    print(f"  Injections: {metrics['retrieval_stats']['n_injections']}")
    if metrics['retrieval_stats']['n_retrievals'] > 0:
        print(f"  Mean cosine: {metrics['retrieval_stats']['mean_cosine']:.4f}")
    
    print(f"\nMean latency: {metrics['mean_latency']:.3f}s per flow")
    
    # Save results
    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = Path(f"runs/e1_{args.dataset}")
    
    print(f"\nSaving results to {output_dir}/")
    save_test_results(
        output_dir=output_dir,
        predictions_df=predictions_df,
        metrics=metrics
    )
    
    # Save cost summary
    cost_summary = llm_client.get_cost_summary()
    cost_json = {
        'total_calls': cost_summary['total_calls'],
        'total_tokens': cost_summary['total_tokens'],
        'input_tokens': cost_summary['total_input_tokens'],
        'output_tokens': cost_summary['total_output_tokens'],
        'total_cost_usd': cost_summary['total_cost'],
        'model': cost_summary['model'],
        'provider': cost_summary['provider']
    }
    
    with open(output_dir / "cost.json", "w") as f:
        json.dump(cost_json, f, indent=2)
    
    print(f"✓ Predictions saved to {output_dir}/predictions.csv")
    print(f"✓ Metrics saved to {output_dir}/metrics.json")
    print(f"✓ Cost saved to {output_dir}/cost.json")
    
    # Get cost summary
    print("\n" + "=" * 80)
    print("COST SUMMARY")
    print("=" * 80)
    print(f"Total calls: {cost_summary['total_calls']}")
    print(f"Total tokens: {cost_summary['total_tokens']:,}")
    print(f"  Input: {cost_summary['total_input_tokens']:,}")
    print(f"  Output: {cost_summary['total_output_tokens']:,}")
    print(f"Total cost: ${cost_summary['total_cost']:.4f}")
    print("=" * 80)


if __name__ == "__main__":
    main()
