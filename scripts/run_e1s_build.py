"""
Build E1s Structured Library

Phase 5: Structured Rule Induction
- Generates JSON rules with validated conditions
- Stores both text embeddings (Channel B) and numeric vectors (Channel A)
- Computes rule statistics (support, precision)
- Builds exemplar pool for Phase 7 (CRAG)
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import json
from datetime import datetime

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data import load_splits
from src.llm import LLMClient
from src.pipeline import MAIDSPipeline
from src.prompts import format_flow_to_json


def main():
    parser = argparse.ArgumentParser(description="Build E1s structured library")
    parser.add_argument("--dataset", type=str, required=True, choices=["bot", "ton"],
                       help="Dataset: bot or ton")
    parser.add_argument("--tau", type=float, default=0.5,
                       help="Retrieval threshold (default: 0.5)")
    parser.add_argument("--limit", type=int, default=None,
                       help="Limit number of build flows (for testing)")
    parser.add_argument("--max-retries", type=int, default=1,
                       help="Max retries for rule validation (default: 1)")
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("E1s BUILD: STRUCTURED RULE INDUCTION")
    print("=" * 80)
    print(f"Dataset: {args.dataset}")
    print(f"Tau: {args.tau}")
    print(f"Build limit: {args.limit if args.limit else 'None (full dataset)'}")
    print(f"Max retries: {args.max_retries}")
    print()
    
    # Load splits
    print("Loading splits...")
    splits = load_splits(dataset=args.dataset)
    build_df = splits['build']
    
    # Apply limit if specified
    if args.limit:
        print(f"Limiting build to first {args.limit} flows...")
        build_df = build_df.head(args.limit)
        # Store original indices for proper flow IDs
        build_df = build_df.copy()
        build_df['original_index'] = build_df.index
    
    print(f"Build flows: {len(build_df)}")
    print()
    
    # Get class list
    if args.dataset == "bot":
        classes = ["Benign", "DDoS", "DoS", "Reconnaissance"]
    else:  # ton
        classes = ["Benign", "scanning", "ddos", "Backdoor", "dos", 
                  "injection", "password", "xss", "mitm"]
    
    # Initialize LLM
    print("Initializing LLM...")
    llm = LLMClient(model="qwen/qwen-2.5-72b-instruct", provider="groq")
    
    # Initialize structured library
    print("Initializing structured library...")
    from src.structured_library import StructuredExperienceLibrary
    library = StructuredExperienceLibrary(
        embedding_model="all-MiniLM-L6-v2",
        vector_dim=32,  # 32-dim features (no IPs)
        device="cpu"
    )
    
    # Initialize pipeline
    pipeline = MAIDSPipeline(
        llm_client=llm,
        library=library,
        classes=classes,
        dataset_name=args.dataset,
        tau=args.tau,
        rolling_window=500
    )
    
    # Build structured library
    print(f"\nBuilding structured library (tau={args.tau})...")
    print("-" * 80)
    
    start_time = datetime.now()
    stats = pipeline.build_library(
        build_df=build_df,
        verbose=True
    )
    end_time = datetime.now()
    
    duration = (end_time - start_time).total_seconds()
    
    print("-" * 80)
    print(f"\nBuild complete in {duration:.1f}s!")
    print()
    
    # Print statistics
    print("=" * 80)
    print("BUILD STATISTICS")
    print("=" * 80)
    print(f"Flows processed: {stats['n_flows']}")
    print(f"Errors detected: {stats['n_errors']} ({stats['n_errors']/stats['n_flows']*100:.1f}%)")
    print(f"Library size: {stats['library_size']}")
    print(f"Rejected rules: {stats['rejected_count']}")
    print(f"Validation pass rate: {stats['validation_pass_rate']*100:.1f}%")
    print()
    print(f"Final accuracy: {stats['final_accuracy']*100:.1f}%")
    print(f"Final macro F1: {stats['final_macro_f1']*100:.1f}%")
    print()
    print("Per-class F1:")
    for cls, f1 in stats['per_class_f1'].items():
        print(f"  {cls:20s}: {f1*100:.1f}%")
    print()
    print(f"Mean latency: {stats['mean_latency']:.3f}s per flow")
    print()
    print("Retrieval stats:")
    print(f"  Retrievals: {stats['retrieval_stats']['n_retrievals']}/{stats['n_flows']}")
    print(f"  Injections: {stats['retrieval_stats']['n_injections']}/{stats['n_flows']}")
    print(f"  Mean cosine: {stats['retrieval_stats']['mean_cosine']:.4f}")
    print()
    
    # Save library
    output_dir = Path(f"runs/library_e1s_{args.dataset}")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Saving library to {output_dir}...")
    library.save(output_dir / "library")
    print(f"✓ Library saved: {output_dir / 'library'}") 
    # Save build log
    build_log_df = pd.DataFrame(pipeline.build_log)
    build_log_df.to_csv(output_dir / "build_log.csv", index=False)
    print(f"✓ Build log saved: {output_dir / 'build_log.csv'}")
    
    # Save rolling F1 curve
    if stats['rolling_f1_curve']:
        rolling_df = pd.DataFrame(stats['rolling_f1_curve'])
        rolling_df.to_csv(output_dir / "rolling_f1_curve.csv", index=False)
        print(f"✓ Rolling F1 curve saved: {output_dir / 'rolling_f1_curve.csv'}")
    
    # Save config
    config = {
        'dataset': args.dataset,
        'tau': args.tau,
        'build_limit': args.limit,
        'max_retries': args.max_retries,
        'library_size': stats['library_size'],
        'rejected_count': stats['rejected_count'],
        'validation_pass_rate': stats['validation_pass_rate'],
        'build_date': start_time.isoformat(),
        'duration_seconds': duration
    }
    with open(output_dir / "config.json", 'w') as f:
        json.dump(config, f, indent=2)
    print(f"✓ Config saved: {output_dir / 'config.json'}")
    
    # Save statistics
    with open(output_dir / "build_stats.json", 'w') as f:
        json.dump(stats, f, indent=2)
    print(f"✓ Statistics saved: {output_dir / 'build_stats.json'}")
    
    print()
    print("=" * 80)
    print("✓ BUILD COMPLETE!")
    print("=" * 80)
    print(f"Library: {output_dir / 'library'}")
    print(f"  - {stats['library_size']} structured rules")
    print(f"  - {stats['rejected_count']} rejected ({(1-stats['validation_pass_rate'])*100:.1f}%)")
    print(f"  - Dual indexing: text + numeric vectors")
    print(f"  - Exemplar pool: {len(build_df)} flows")
    print()
    print("Next steps:")
    print(f"  1. Run: python scripts/run_e1s_test.py --dataset {args.dataset}")
    print(f"  2. Compare E1s vs E1 (effect of structured rules)")
    print()


if __name__ == "__main__":
    main()
