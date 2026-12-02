"""
Test E1s Structured Library

Phase 5: Tests the frozen structured library on test split
Uses Channel B only (text embeddings) for retrieval, like E1
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import numpy as np
import json
from datetime import datetime
from sklearn.metrics import accuracy_score, f1_score, precision_recall_fscore_support
import joblib

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data import load_splits
from src.llm import LLMClient
from src.prompts import get_classification_prompt, ClassificationOutput, format_flow_to_json
from src.structured_library import StructuredExperienceLibrary
from src.features import to_vector


def test_library(
    llm: LLMClient,
    library: StructuredExperienceLibrary,
    test_df: pd.DataFrame,
    tau: float,
    dataset: str,
    classes: list,
    verbose: bool = True
) -> dict:
    """
    Test frozen structured library on test split.
    
    Args:
        llm: LLM client
        library: Loaded structured library
        test_df: Test split DataFrame
        tau: Retrieval threshold
        dataset: Dataset name
        classes: List of class labels
        verbose: Show progress
    
    Returns:
        Dict with predictions, metrics, and cost
    """
    from tqdm import tqdm
    
    predictions = []
    true_labels = []
    reasons = []
    retrieved_rules = []
    cosine_sims = []
    
    iterator = tqdm(test_df.iterrows(), total=len(test_df), desc="Testing") \
               if verbose else test_df.iterrows()
    
    for idx, row in iterator:
        true_label = row['Attack']
        flow_dict = row.to_dict()
        
        # Retrieve top-1 (Channel B: text embedding)
        flow_json = format_flow_to_json(flow_dict)
        results = library.search_text(flow_json, k=1)
        
        retrieved_rule = None
        cosine_sim = None
        
        if results:
            entry = results[0]['entry']
            cosine_sim = results[0]['score']
            
            # Format structured rule as text
            retrieved_rule = entry.rule.to_text()
        
        # Classify with or without rule injection
        inject_rule = (retrieved_rule is not None and cosine_sim and cosine_sim >= tau)
        
        prompt = get_classification_prompt(
            flow_json=flow_json,
            classes=classes,
            retrieved_rule=retrieved_rule if inject_rule else None,
            dataset_name=dataset
        )
        
        response = llm.call(
            messages=[{"role": "user", "content": prompt}],
            response_format=ClassificationOutput
        )
        
        output = ClassificationOutput.model_validate_json(response)
        predicted_label = output.label
        reason = output.reason
        
        # Store results
        predictions.append(predicted_label)
        true_labels.append(true_label)
        reasons.append(reason)
        retrieved_rules.append(retrieved_rule if retrieved_rule else "")
        cosine_sims.append(cosine_sim if cosine_sim else 0.0)
    
    # Compute metrics
    accuracy = accuracy_score(true_labels, predictions)
    macro_f1 = f1_score(true_labels, predictions, labels=classes, average='macro', zero_division=0.0)
    
    per_class_prec, per_class_rec, per_class_f1, _ = precision_recall_fscore_support(
        true_labels, predictions, labels=classes, average=None, zero_division=0.0
    )
    
    # Get cost
    cost_data = llm.get_cost_summary()
    
    return {
        'predictions': predictions,
        'true_labels': true_labels,
        'reasons': reasons,
        'retrieved_rules': retrieved_rules,
        'cosine_sims': cosine_sims,
        'accuracy': accuracy,
        'macro_f1': macro_f1,
        'per_class': {
            cls: {'precision': p, 'recall': r, 'f1': f1}
            for cls, p, r, f1 in zip(classes, per_class_prec, per_class_rec, per_class_f1)
        },
        'cost': cost_data
    }


def main():
    parser = argparse.ArgumentParser(description="Test E1s structured library")
    parser.add_argument("--dataset", type=str, required=True, choices=["bot", "ton"],
                       help="Dataset: bot or ton")
    parser.add_argument("--limit", type=int, default=None,
                       help="Limit number of test flows (for testing)")
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("E1s TEST: STRUCTURED LIBRARY EVALUATION")
    print("=" * 80)
    print(f"Dataset: {args.dataset}")
    print(f"Test limit: {args.limit if args.limit else 'None (full test set)'}")
    print()
    
    # Load library config
    library_dir = Path(f"runs/library_struct_{args.dataset}")
    if not library_dir.exists():
        print(f"ERROR: Library not found at {library_dir}")
        print(f"Run: python scripts/run_e1s_build.py --dataset {args.dataset}")
        sys.exit(1)
    
    with open(library_dir / "config.json", 'r') as f:
        config = json.load(f)
    
    tau = config['tau']
    print(f"Loaded config: τ={tau}, library_size={config['library_size']}")
    print()
    
    # Load splits
    print("Loading splits...")
    splits = load_splits(dataset=args.dataset)
    test_df = splits['test']
    build_df = splits['build']
    
    # Apply limit if specified
    if args.limit:
        print(f"Limiting test to first {args.limit} flows...")
        test_df = test_df.head(args.limit)
    
    print(f"Test flows: {len(test_df)}")
    print()
    
    # Get class list
    if args.dataset == "bot":
        classes = ["Benign", "DDoS", "DoS", "Reconnaissance"]
    else:  # ton
        classes = ["Benign", "scanning", "ddos", "Backdoor", "dos", 
                  "injection", "password", "xss", "mitm"]
    
    # Load library
    print(f"Loading structured library from {library_dir / 'library'}...")
    library = StructuredExperienceLibrary.load(
        library_dir / "library",
        build_df=build_df
    )
    print(f"✓ Library loaded: {library.size()} rules")
    print(f"✓ Exemplar pool: {library.exemplar_index.ntotal if library.exemplar_index else 0} flows")
    print()
    
    # Initialize LLM
    print("Initializing LLM...")
    llm = LLMClient(model="qwen/qwen-2.5-72b-instruct", provider="groq")
    
    # Test library
    print(f"\nTesting library (τ={tau})...")
    print("-" * 80)
    
    start_time = datetime.now()
    results = test_library(
        llm=llm,
        library=library,
        test_df=test_df,
        tau=tau,
        dataset=args.dataset,
        classes=classes,
        verbose=True
    )
    end_time = datetime.now()
    
    duration = (end_time - start_time).total_seconds()
    
    print("-" * 80)
    print(f"\nTest complete in {duration:.1f}s!")
    print()
    
    # Print results
    print("=" * 80)
    print("TEST RESULTS")
    print("=" * 80)
    print(f"Accuracy: {results['accuracy']*100:.1f}%")
    print(f"Macro F1: {results['macro_f1']*100:.1f}%")
    print()
    print("Per-class metrics:")
    for cls in classes:
        metrics = results['per_class'][cls]
        print(f"  {cls:20s}: P={metrics['precision']*100:5.1f}%  R={metrics['recall']*100:5.1f}%  F1={metrics['f1']*100:5.1f}%")
    print()
    
    # Retrieval stats
    n_retrieved = sum(1 for r in results['retrieved_rules'] if r)
    mean_cosine = np.mean([s for s in results['cosine_sims'] if s > 0]) if any(s > 0 for s in results['cosine_sims']) else 0.0
    print("Retrieval stats:")
    print(f"  Rules retrieved: {n_retrieved}/{len(test_df)} ({n_retrieved/len(test_df)*100:.1f}%)")
    print(f"  Mean cosine similarity: {mean_cosine:.4f}")
    print()
    
    # Cost
    print("Cost:")
    print(f"  Total calls: {results['cost']['total_calls']}")
    print(f"  Total tokens: {results['cost']['total_tokens']:,}")
    print(f"  Total cost: ${results['cost']['total_cost']:.2f}")
    print()
    
    # Save results
    output_dir = Path(f"runs/e1s_{args.dataset}")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Saving results to {output_dir}...")
    
    # Save predictions
    predictions_df = pd.DataFrame({
        'true_label': results['true_labels'],
        'predicted_label': results['predictions'],
        'correct': [t == p for t, p in zip(results['true_labels'], results['predictions'])],
        'reason': results['reasons'],
        'retrieved_rule': results['retrieved_rules'],
        'cosine_sim': results['cosine_sims']
    })
    predictions_df.to_csv(output_dir / "predictions.csv", index=False)
    print(f"✓ Predictions: {output_dir / 'predictions.csv'}")
    
    # Save metrics
    metrics = {
        'accuracy': results['accuracy'],
        'macro_f1': results['macro_f1'],
        'per_class': results['per_class'],
        'retrieval_stats': {
            'n_retrieved': n_retrieved,
            'retrieval_rate': n_retrieved / len(test_df),
            'mean_cosine': mean_cosine
        }
    }
    with open(output_dir / "metrics.json", 'w') as f:
        json.dump(metrics, f, indent=2)
    print(f"✓ Metrics: {output_dir / 'metrics.json'}")
    
    # Save cost
    with open(output_dir / "cost.json", 'w') as f:
        json.dump(results['cost'], f, indent=2)
    print(f"✓ Cost: {output_dir / 'cost.json'}")
    
    print()
    print("=" * 80)
    print("✓ TEST COMPLETE!")
    print("=" * 80)
    print(f"Results: {output_dir}")
    print(f"  Accuracy: {results['accuracy']*100:.1f}%")
    print(f"  Macro F1: {results['macro_f1']*100:.1f}%")
    print(f"  Cost: ${results['cost']['total_cost']:.2f}")
    print()
    print("Next steps:")
    print(f"  1. Compare with E1: runs/e1_{args.dataset}/metrics.json")
    print(f"  2. Analyze rule quality: runs/library_struct_{args.dataset}/library/")
    print(f"  3. Check rejected rules: runs/library_struct_{args.dataset}/library/rejected_rules.jsonl")
    print()


if __name__ == "__main__":
    main()
