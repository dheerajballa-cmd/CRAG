"""
Test E3: Hybrid Retrieval with RRF

Phase 6: Tests hybrid retrieval using Reciprocal Rank Fusion
Combines Channel A (numeric) and Channel B (text) using RRF(c=60)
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
import yaml

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data import load_splits
from src.llm import LLMClient
from src.prompts import get_classification_prompt, ClassificationOutput, format_flow_to_json
from src.structured_library import StructuredExperienceLibrary
from src.features import to_vector
from src.retrieval import retrieve_hybrid


def test_e3(
    llm: LLMClient,
    library: StructuredExperienceLibrary,
    test_df: pd.DataFrame,
    scaler: object,
    k: int,
    rrf_c: int,
    dataset: str,
    classes: list,
    verbose: bool = True
) -> dict:
    """
    Test E3: hybrid retrieval with RRF.
    
    Args:
        llm: LLM client
        library: Loaded structured library
        test_df: Test split DataFrame
        scaler: Feature scaler
        k: Number of rules to retrieve
        rrf_c: RRF constant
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
    retrieved_rule_ids = []
    rrf_scores_list = []
    
    iterator = tqdm(test_df.iterrows(), total=len(test_df), desc="Testing E3") \
               if verbose else test_df.iterrows()
    
    for idx, row in iterator:
        true_label = row['Attack']
        flow_dict = row.to_dict()
        
        # Convert to numeric vector and text
        numeric_vec = to_vector(flow_dict, scaler)
        flow_json = format_flow_to_json(flow_dict)
        
        # Retrieve with hybrid RRF
        results = retrieve_hybrid(
            library=library,
            numeric_vec=numeric_vec,
            flow_json=flow_json,
            k=k,
            c=rrf_c
        )
        
        # Format retrieved rules as context
        context_rules = []
        rule_ids = []
        rrf_scores = []
        for i, result in enumerate(results, 1):
            entry = result['entry']
            rrf_score = result['rrf_score']
            
            rule_ids.append(entry.flow_id)
            rrf_scores.append(rrf_score)
            
            rule_text = entry.rule.to_text()
            context_rules.append(f"Rule {i} (RRF={rrf_score:.4f}): {rule_text}")
        
        retrieved_context = "\n".join(context_rules) if context_rules else None
        
        # Classify with retrieved rules
        prompt = get_classification_prompt(
            flow_json=flow_json,
            classes=classes,
            retrieved_rule=retrieved_context,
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
        retrieved_rule_ids.append(rule_ids)
        rrf_scores_list.append(rrf_scores)
    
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
        'retrieved_rule_ids': retrieved_rule_ids,
        'rrf_scores': rrf_scores_list,
        'accuracy': accuracy,
        'macro_f1': macro_f1,
        'per_class': {
            cls: {'precision': p, 'recall': r, 'f1': f1}
            for cls, p, r, f1 in zip(classes, per_class_prec, per_class_rec, per_class_f1)
        },
        'cost': cost_data
    }


def main():
    parser = argparse.ArgumentParser(description="Test E3: hybrid retrieval with RRF")
    parser.add_argument("--dataset", type=str, required=True, choices=["bot", "ton"],
                       help="Dataset: bot or ton")
    parser.add_argument("--limit", type=int, default=None,
                       help="Limit number of test flows (for testing)")
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("E3 TEST: HYBRID RETRIEVAL WITH RRF")
    print("=" * 80)
    print(f"Dataset: {args.dataset}")
    print(f"Test limit: {args.limit if args.limit else 'None (full test set)'}")
    print()
    
    # Load E3 config
    config_path = Path(f"configs/e3_{args.dataset}.yaml")
    if not config_path.exists():
        print(f"ERROR: Config not found at {config_path}")
        print(f"Run: python scripts/create_e2_e3_configs.py --dataset {args.dataset}")
        sys.exit(1)
    
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    
    k = config['retrieval']['k']
    rrf_c = config['retrieval']['rrf_c']
    library_path = Path(config['library']['path'])
    
    print(f"Loaded config: k={k}, RRF c={rrf_c}")
    print(f"Library path: {library_path}")
    print()
    
    # Verify library exists
    if not library_path.exists():
        print(f"ERROR: Library not found at {library_path}")
        print(f"Run: python scripts/run_e1s_build.py --dataset {args.dataset}")
        sys.exit(1)
    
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
    
    # Load scaler
    scaler_path = Path(f"data/processed/scaler_{args.dataset}.joblib")
    print(f"Loading scaler from {scaler_path}...")
    scaler = joblib.load(scaler_path)
    print("✓ Scaler loaded")
    print()
    
    # Load library
    print(f"Loading structured library from {library_path}...")
    library = StructuredExperienceLibrary.load(str(library_path))
    print(f"✓ Library loaded: {library.size()} rules")
    print(f"✓ Numeric index: {library.index_numeric.ntotal} vectors")
    print(f"✓ Text index: {library.index_text.ntotal} vectors")
    print()
    
    # Initialize LLM
    print("Initializing LLM...")
    llm = LLMClient(model="qwen/qwen-2.5-72b-instruct", provider="groq")
    
    # Test E3
    print(f"\nTesting E3 (k={k}, RRF c={rrf_c})...")
    print("-" * 80)
    
    start_time = datetime.now()
    results = test_e3(
        llm=llm,
        library=library,
        test_df=test_df,
        scaler=scaler,
        k=k,
        rrf_c=rrf_c,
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
    print("E3 TEST RESULTS")
    print("=" * 80)
    print(f"Accuracy: {results['accuracy']*100:.1f}%")
    print(f"Macro F1: {results['macro_f1']*100:.1f}%")
    print()
    print("Per-class metrics:")
    for cls in classes:
        metrics = results['per_class'][cls]
        print(f"  {cls:20s}: P={metrics['precision']*100:5.1f}%  R={metrics['recall']*100:5.1f}%  F1={metrics['f1']*100:5.1f}%")
    print()
    
    # Cost
    print("Cost:")
    print(f"  Total calls: {results['cost']['total_calls']}")
    print(f"  Total tokens: {results['cost']['total_tokens']:,}")
    print(f"  Total cost: ${results['cost']['total_cost']:.2f}")
    print()
    
    # Save results
    output_dir = Path(f"runs/e3_{args.dataset}")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Saving results to {output_dir}...")
    
    # Save predictions with RRF scores
    predictions_df = pd.DataFrame({
        'true_label': results['true_labels'],
        'predicted_label': results['predictions'],
        'correct': [t == p for t, p in zip(results['true_labels'], results['predictions'])],
        'reason': results['reasons'],
        'retrieved_rule_ids': [','.join(ids) for ids in results['retrieved_rule_ids']],
        'rrf_scores': [','.join(f'{s:.4f}' for s in scores) for scores in results['rrf_scores']]
    })
    predictions_df.to_csv(output_dir / "predictions.csv", index=False)
    print(f"✓ Predictions: {output_dir / 'predictions.csv'}")
    
    # Save metrics
    metrics = {
        'accuracy': results['accuracy'],
        'macro_f1': results['macro_f1'],
        'per_class': results['per_class'],
        'retrieval': {
            'k': k,
            'mode': 'hybrid',
            'rrf_c': rrf_c
        }
    }
    with open(output_dir / "metrics.json", 'w') as f:
        json.dump(metrics, f, indent=2)
    print(f"✓ Metrics: {output_dir / 'metrics.json'}")
    
    # Save cost
    with open(output_dir / "cost.json", 'w') as f:
        json.dump(results['cost'], f, indent=2)
    print(f"✓ Cost: {output_dir / 'cost.json'}")
    
    # Save config hash for verification
    import hashlib
    config_hash = hashlib.sha256(str(config).encode()).hexdigest()[:8]
    with open(output_dir / "config_hash.txt", 'w') as f:
        f.write(config_hash)
    print(f"✓ Config hash: {config_hash}")
    
    print()
    print("=" * 80)
    print("✓ E3 TEST COMPLETE!")
    print("=" * 80)
    print(f"Results: {output_dir}")
    print(f"  Accuracy: {results['accuracy']*100:.1f}%")
    print(f"  Macro F1: {results['macro_f1']*100:.1f}%")
    print(f"  Cost: ${results['cost']['total_cost']:.2f}")
    print()
    print("Next steps:")
    print(f"  1. Compare E3 vs E2: runs/e2_{args.dataset}/metrics.json")
    print(f"  2. Build Phase 6b verification script")
    print(f"  3. Document H2 hypothesis test results")
    print()


if __name__ == "__main__":
    main()
