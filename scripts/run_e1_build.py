"""
Run E1 Build: MA-IDS Experience Library Construction

This script implements Phase 4 Tasks #3 and #4:
- Build Experience Library by streaming build flows
- Log rolling 500-flow F1 during build
- Save library, build log, and learning curve

Usage:
    python scripts/run_e1_build.py --dataset bot --tau 0.7
    python scripts/run_e1_build.py --dataset ton --tau 0.7 --limit 100
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import argparse
import yaml
from dotenv import load_dotenv

from src.data import load_splits
from src.library import ExperienceLibrary
from src.llm import LLMClient
from src.pipeline import MAIDSPipeline, save_build_results

# Load environment
load_dotenv()


def main():
    parser = argparse.ArgumentParser(description="Build E1 Experience Library")
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["bot", "ton"],
        help="Dataset: bot (BoT-IoT) or ton (ToN-IoT)"
    )
    parser.add_argument(
        "--tau",
        type=float,
        default=0.7,
        help="Cosine similarity threshold for rule injection (default: 0.7)"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit number of build flows for testing (default: all)"
    )
    parser.add_argument(
        "--rolling-window",
        type=int,
        default=500,
        help="Rolling window size for F1 calculation (default: 500)"
    )
    parser.add_argument(
        "--no-error-analysis",
        action="store_true",
        help="Disable Error Analysis Agent (use generic rules)"
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("E1 BUILD: MA-IDS EXPERIENCE LIBRARY CONSTRUCTION")
    print("=" * 80)
    print(f"Dataset: {args.dataset}")
    print(f"Tau: {args.tau}")
    print(f"Rolling window: {args.rolling_window}")
    print(f"Error Analysis Agent: {'Enabled' if not args.no_error_analysis else 'Disabled'}")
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
    
    # Load splits
    print("\nLoading splits...")
    splits = load_splits(dataset=args.dataset)
    build_df = splits['build']
    
    # Apply limit if specified
    if args.limit:
        print(f"Limiting to {args.limit} flows for testing")
        # Sample from middle of build set to avoid any potential index overlap
        # This ensures we're truly sampling from the build split only
        offset = len(build_df) // 4  # Start from 25% into the split
        build_df = build_df.iloc[offset:offset+args.limit].reset_index(drop=False)
        # Keep original index as 'original_index' for tracking
        build_df.rename(columns={'index': 'original_index'}, inplace=True)
        print(f"  Sampled from offset {offset} to {offset+args.limit}")
    
    print(f"Build split: {len(build_df)} flows")
    print(f"Class distribution:\n{build_df['Attack'].value_counts()}")
    
    # Initialize LLM client
    print("\nInitializing LLM client (Groq qwen/qwen3.8-27b)...")
    llm_client = LLMClient(
        model='qwen/qwen3.8-27b',
        provider='groq',
        temperature=0.0
    )
    
    # Initialize Experience Library
    print("\nInitializing Experience Library...")
    library = ExperienceLibrary()
    print(f"Embedding dimension: {library.embedding_dim}")
    
    # Initialize pipeline
    print("\nInitializing MA-IDS pipeline...")
    pipeline = MAIDSPipeline(
        llm_client=llm_client,
        library=library,
        classes=classes,
        dataset_name=dataset_full,
        tau=args.tau,
        enable_error_analysis=(not args.no_error_analysis),
        rolling_window=args.rolling_window
    )
    
    # Build library
    print("\n" + "=" * 80)
    print("BUILDING LIBRARY")
    print("=" * 80)
    
    stats = pipeline.build_library(
        build_df=build_df,
        label_col='Attack',
        verbose=True
    )
    
    # Print results
    print("\n" + "=" * 80)
    print("BUILD COMPLETE")
    print("=" * 80)
    print(f"Total flows: {stats['n_flows']}")
    print(f"Errors: {stats['n_errors']} ({stats['n_errors']/stats['n_flows']*100:.1f}%)")
    print(f"Library size: {stats['library_size']}")
    print(f"Final accuracy: {stats['final_accuracy']:.4f}")
    print(f"Final macro F1: {stats['final_macro_f1']:.4f}")
    print(f"\nPer-class F1:")
    for cls, f1 in stats['per_class_f1'].items():
        print(f"  {cls}: {f1:.4f}")
    
    print(f"\nRetrieval stats:")
    print(f"  Retrievals: {stats['retrieval_stats']['n_retrievals']}")
    print(f"  Injections: {stats['retrieval_stats']['n_injections']}")
    print(f"  Mean cosine: {stats['retrieval_stats']['mean_cosine']:.4f}")
    
    print(f"\nMean latency: {stats['mean_latency']:.3f}s per flow")
    
    # Save results
    output_dir = Path(f"runs/library_e1_{args.dataset}")
    print(f"\nSaving results to {output_dir}/")
    
    save_build_results(
        output_dir=output_dir,
        library=library,
        build_log=pipeline.build_log,
        stats=stats
    )
    
    print("\n✓ Build complete!")
    print(f"✓ Library saved to {output_dir}/library/")
    print(f"✓ Build log saved to {output_dir}/build_log.csv")
    print(f"✓ Rolling F1 curve saved to {output_dir}/rolling_f1_curve.csv")
    
    # Get cost summary
    cost_summary = llm_client.get_cost_summary()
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
