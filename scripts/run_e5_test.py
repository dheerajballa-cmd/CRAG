"""
Test E5: Full CRAG (Phase 7, Task 7.7)

E5 = Complete CRAG with grader + exemplar correction
- Retrieve hybrid top-k
- Grade rules with (hi, lo) thresholds
- Build adaptive context per verdict:
  - Correct: filtered rules only
  - Ambiguous: filtered rules + exemplars + agreement
  - Incorrect: exemplars + agreement only
- Classify with adaptive context

This tests H3: CRAG beats hybrid retrieval (E5 > E3).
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
from src.grader import grade, build_context_for_verdict
from src.features import to_vector
from src.retrieval import retrieve_hybrid


def test_e5(
    llm: LLMClient,
    library: StructuredExperienceLibrary,
    test_df: pd.DataFrame,
    scaler,
    rule_stats: pd.DataFrame,
    hi: float,
    lo: float,
    k: int,
    dataset: str,
    classes: list,
    verbose: bool = True
) -> dict:
    """
    Test E5: full CRAG with exemplar correction.
    """
    from tqdm import tqdm
    
    predictions = []
    true_labels = []
    reasons = []
    verdicts = []
    kept_rule_ids_list = []
    sat_scores_list = []
    prec_scores_list = []
    neighbour_agreements_list = []
    
    iterator = tqdm(test_df.iterrows(), total=len(test_df), desc="Testing E5") \
               if verbose else test_df.iterrows()
    
    for _, row in iterator:
        true_label = row['Attack']
        flow_dict = row.to_dict()
        
        # Convert to numeric vector and text
        numeric_vec = to_vector(flow_dict, scaler)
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
            # No rules: zero-shot
            prompt = get_classification_prompt(
                flow_json=flow_json,
                classes=classes,
                retrieved_rule=None,
                dataset_name=dataset
            )
            verdict = "Incorrect"
            kept_rule_ids = []
            sat_scores = []
            prec_scores = []
            neighbour_agreement = None
        else:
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
            kept_rule_ids = [r['rule_id'] for r in grader_result.kept_rules]
            sat_scores = [r['sat'] for r in grader_result.kept_rules]
            prec_scores = [r['precision'] for r in grader_result.kept_rules]
            
            # Build adaptive context per verdict (E5 - full CRAG)
            context, metadata = build_context_for_verdict(
                verdict=verdict,
                kept_rules=grader_result.kept_rules,
                flow=flow_dict,
                exemplar_pool_index=library.exemplar_index,
                exemplar_labels=library.exemplar_labels,
                scaler=scaler
            )
            
            neighbour_agreement = metadata.get('neighbour_agreement')
            
            prompt = get_classification_prompt(
                flow_json=flow_json,
                classes=classes,
                retrieved_rule=context,
                dataset_name=dataset
            )
        
        # Classify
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
        verdicts.append(verdict)
        kept_rule_ids_list.append(kept_rule_ids)
        sat_scores_list.append(sat_scores)
        prec_scores_list.append(prec_scores)
        neighbour_agreements_list.append(neighbour_agreement)
    
    # Compute metrics
    accuracy = accuracy_score(true_labels, predictions)
    macro_f1 = f1_score(true_labels, predictions, labels=classes, average='macro', zero_division=0.0)
    
    per_class_prec, per_class_rec, per_class_f1, _ = precision_recall_fscore_support(
        true_labels, predictions, labels=classes, average=None, zero_division=0.0
    )
    
    # Get cost
    cost_data = llm.get_cost_summary()
    
    # Verdict breakdown
    verdict_counts = {
        'Correct': verdicts.count('Correct'),
        'Ambiguous': verdicts.count('Ambiguous'),
        'Incorrect': verdicts.count('Incorrect')
    }
    
    # Accuracy per verdict
    correct_by_verdict = {v: [] for v in ['Correct', 'Ambiguous', 'Incorrect']}
    for pred, true, verdict in zip(predictions, true_labels, verdicts):
        correct_by_verdict[verdict].append(pred == true)
    
    accuracy_by_verdict = {}
    for verdict, corrects in correct_by_verdict.items():
        if corrects:
            accuracy_by_verdict[verdict] = sum(corrects) / len(corrects)
        else:
            accuracy_by_verdict[verdict] = None
    
    return {
        'predictions': predictions,
        'true_labels': true_labels,
        'reasons': reasons,
        'verdicts': verdicts,
        'kept_rule_ids': kept_rule_ids_list,
        'sat_scores': sat_scores_list,
        'prec_scores': prec_scores_list,
        'neighbour_agreements': neighbour_agreements_list,
        'accuracy': accuracy,
        'macro_f1': macro_f1,
        'per_class': {
            cls: {'precision': p, 'recall': r, 'f1': f1}
            for cls, p, r, f1 in zip(classes, per_class_prec, per_class_rec, per_class_f1)
        },
        'verdict_counts': verdict_counts,
        'accuracy_by_verdict': accuracy_by_verdict,
        'cost': cost_data
    }


def main():
    parser = argparse.ArgumentParser(description="Test E5: full CRAG")
    parser.add_argument("--dataset", type=str, required=True, choices=["bot", "ton"],
                       help="Dataset")
    parser.add_argument("--limit", type=int, default=None,
                       help="Limit number of test flows")
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("E5 TEST: FULL CRAG (GRADER + EXEMPLAR CORRECTION)")
    print("=" * 80)
    print(f"Dataset: {args.dataset}")
    print(f"Test limit: {args.limit if args.limit else 'None (full test set)'}")
    print()
    
    # Load E5 config
    config_path = Path(f"configs/e5_{args.dataset}.yaml")
    if not config_path.exists():
        print(f"ERROR: E5 config not found at {config_path}")
        print(f"Run: python scripts/confirm_grader_thresholds.py --dataset {args.dataset}")
        sys.exit(1)
    
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    
    hi = config['grader']['hi']
    lo = config['grader']['lo']
    k = config['retrieval']['k']
    library_path = Path(config['library']['path'])
    
    print(f"Loaded config: hi={hi}, lo={lo}, k={k}")
    print()
    
    # Load splits
    splits = load_splits(dataset=args.dataset)
    test_df = splits['test']
    
    if args.limit:
        test_df = test_df.head(args.limit)
    
    print(f"Test flows: {len(test_df)}")
    print()
    
    # Get classes
    if args.dataset == "bot":
        classes = ["Benign", "DDoS", "DoS", "Reconnaissance"]
    else:
        classes = ["Benign", "scanning", "ddos", "Backdoor", "dos",
                  "injection", "password", "xss", "mitm"]
    
    # Load library
    library = StructuredExperienceLibrary.load(str(library_path))
    print(f"✓ Library loaded: {library.size()} rules")
    print(f"✓ Exemplar pool: {library.exemplar_index.ntotal if library.exemplar_index else 0} flows")
    
    # Load rule stats
    rule_stats = pd.read_parquet(library_path / "rule_stats.parquet")
    rule_stats = rule_stats.set_index('flow_id')
    
    # Load scaler
    scaler_path = Path(f"data/processed/scaler_{args.dataset}.joblib")
    scaler = joblib.load(scaler_path)
    print("✓ Scaler loaded")
    print()
    
    # Initialize LLM
    llm = LLMClient(model="qwen/qwen-2.5-72b-instruct", provider="groq")
    
    # Test E5
    print(f"\nTesting E5 (hi={hi}, lo={lo}, k={k})...")
    print("-" * 80)
    
    start_time = datetime.now()
    results = test_e5(
        llm=llm,
        library=library,
        test_df=test_df,
        scaler=scaler,
        rule_stats=rule_stats,
        hi=hi,
        lo=lo,
        k=k,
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
    print("E5 TEST RESULTS")
    print("=" * 80)
    print(f"Accuracy: {results['accuracy']*100:.1f}%")
    print(f"Macro F1: {results['macro_f1']*100:.1f}%")
    print()
    print("Per-class metrics:")
    for cls in classes:
        metrics = results['per_class'][cls]
        print(f"  {cls:20s}: P={metrics['precision']*100:5.1f}%  R={metrics['recall']*100:5.1f}%  F1={metrics['f1']*100:5.1f}%")
    print()
    
    # Verdict distribution
    print("Verdict distribution:")
    total = len(test_df)
    for verdict, count in results['verdict_counts'].items():
        pct = count / total * 100
        acc = results['accuracy_by_verdict'].get(verdict)
        acc_str = f"{acc*100:.1f}%" if acc is not None else "N/A"
        print(f"  {verdict:15s}: {count:4d} ({pct:5.1f}%)  Acc={acc_str}")
    print()
    
    # Cost
    print("Cost:")
    print(f"  Total calls: {results['cost']['total_calls']}")
    print(f"  Total tokens: {results['cost']['total_tokens']:,}")
    print(f"  Total cost: ${results['cost']['total_cost']:.2f}")
    print()
    
    # Save results
    output_dir = Path(f"runs/e5_{args.dataset}")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Saving results to {output_dir}...")
    
    # Save predictions
    predictions_df = pd.DataFrame({
        'true_label': results['true_labels'],
        'predicted_label': results['predictions'],
        'correct': [t == p for t, p in zip(results['true_labels'], results['predictions'])],
        'reason': results['reasons'],
        'verdict': results['verdicts'],
        'kept_rule_ids': [','.join(ids) for ids in results['kept_rule_ids']],
        'sat_scores': [','.join(f'{s:.3f}' for s in scores) for scores in results['sat_scores']],
        'prec_scores': [','.join(f'{p:.3f}' for p in scores) for scores in results['prec_scores']],
        'neighbour_agreement': [
            f"{a['agreement']:.3f}" if a else "" 
            for a in results['neighbour_agreements']
        ]
    })
    predictions_df.to_csv(output_dir / "predictions.csv", index=False)
    print(f"✓ Predictions: {output_dir / 'predictions.csv'}")
    
    # Save metrics
    metrics = {
        'accuracy': results['accuracy'],
        'macro_f1': results['macro_f1'],
        'per_class': results['per_class'],
        'verdict_counts': results['verdict_counts'],
        'accuracy_by_verdict': results['accuracy_by_verdict'],
        'grader': {'hi': hi, 'lo': lo},
        'retrieval': {'k': k, 'mode': 'hybrid'}
    }
    with open(output_dir / "metrics.json", 'w') as f:
        json.dump(metrics, f, indent=2)
    print(f"✓ Metrics: {output_dir / 'metrics.json'}")
    
    # Save cost
    with open(output_dir / "cost.json", 'w') as f:
        json.dump(results['cost'], f, indent=2)
    print(f"✓ Cost: {output_dir / 'cost.json'}")
    
    # Save verdict breakdown
    verdict_breakdown = pd.DataFrame({
        'verdict': list(results['verdict_counts'].keys()),
        'count': list(results['verdict_counts'].values()),
        'percentage': [c/total*100 for c in results['verdict_counts'].values()],
        'accuracy': [results['accuracy_by_verdict'].get(v) for v in results['verdict_counts'].keys()]
    })
    verdict_breakdown.to_csv(output_dir / "verdict_breakdown.csv", index=False)
    print(f"✓ Verdict breakdown: {output_dir / 'verdict_breakdown.csv'}")
    
    print()
    print("=" * 80)
    print("✓ E5 TEST COMPLETE!")
    print("=" * 80)
    print(f"Results: {output_dir}")
    print(f"  Accuracy: {results['accuracy']*100:.1f}%")
    print(f"  Macro F1: {results['macro_f1']*100:.1f}%")
    print(f"  Cost: ${results['cost']['total_cost']:.2f}")
    print()
    print("Next steps:")
    print(f"  1. Verify Phase 7: python scripts/verify_stage_7.py --dataset both")
    print(f"  2. Compare E5 vs E4 vs E3")
    print()


if __name__ == "__main__":
    main()
