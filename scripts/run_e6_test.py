#!/usr/bin/env python3
"""
E6 Test: CRAG on Merged Library (Phase 8, Task 8.2)

Runs E5 (Full CRAG) on the merged library to measure the effect of
near-duplicate removal on performance.

Reports:
- Library size reduction
- F1 change vs E5

Usage:
    python scripts/run_e6_test.py --dataset bot --limit 50
    python scripts/run_e6_test.py --dataset ton
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import numpy as np
import json
from datetime import datetime
from tqdm import tqdm
import joblib
import yaml

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data import load_splits
from src.structured_library import StructuredExperienceLibrary
from src.grader import grade, compute_neighbour_agreement, build_context_for_verdict
from src.retrieval import retrieve_hybrid
from src.features import to_vector
from src.prompts import format_flow_to_json
from src.llm import call_llm
from sklearn.metrics import accuracy_score, precision_recall_fscore_support


def test_e6(
    dataset: str,
    limit: int = None,
    hi: float = 0.8,
    lo: float = 0.5,
    k: int = 5
):
    """
    Run E6 test: Full CRAG on merged library.
    
    Args:
        dataset: 'bot' or 'ton'
        limit: Optional limit on test flows
        hi: High threshold for grading
        lo: Low threshold for grading
        k: Number of rules to retrieve
    """
    root = Path(__file__).parent.parent
    
    # Paths
    merged_library_path = root / "runs" / f"library_struct_merged_{dataset}"
    scaler_path = root / "data" / "processed" / f"scaler_{dataset}.joblib"
    output_dir = root / "runs" / f"e6_{dataset}"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Check merged library exists
    if not merged_library_path.exists():
        print(f"ERROR: Merged library not found at {merged_library_path}")
        print(f"Run: python scripts/merge_library.py --dataset {dataset}")
        sys.exit(1)
    
    # Load merged library
    print(f"Loading merged library from {merged_library_path}...")
    library = StructuredExperienceLibrary.load(str(merged_library_path))
    print(f"✓ Merged library: {library.size()} rules")
    
    # Load rule stats
    stats_path = merged_library_path / "rule_stats.parquet"
    rule_stats = pd.read_parquet(stats_path)
    rule_stats = rule_stats.set_index('flow_id')
    
    # Load exemplar pool
    exemplar_pool = library.exemplar_pool
    exemplar_labels = library.exemplar_labels
    print(f"✓ Exemplar pool: {len(exemplar_labels)} flows")
    
    # Load test split
    splits = load_splits(dataset=dataset)
    test_df = splits['test']
    
    if limit:
        test_df = test_df.head(limit)
    
    print(f"✓ Test flows: {len(test_df)}")
    
    # Load scaler
    scaler = joblib.load(scaler_path)
    
    # Run E6 (same as E5, but on merged library)
    predictions = []
    
    for idx, row in tqdm(test_df.iterrows(), total=len(test_df), desc="E6 test"):
        true_label = row['Attack']
        flow_dict = row.to_dict()
        
        # Convert to vector and text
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
            # No rules retrieved - predict Benign by default
            predictions.append({
                'flow_id': idx,
                'true_label': true_label,
                'predicted_label': 'Benign',
                'is_correct': (true_label == 'Benign'),
                'verdict': 'Incorrect',
                'num_retrieved': 0,
                'agreement_score': 0.0,
                'num_neighbours': 0
            })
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
        
        # Compute neighbour agreement
        agreement_score, num_neighbours = compute_neighbour_agreement(
            flow_vec=numeric_vec,
            exemplar_pool=exemplar_pool,
            exemplar_labels=exemplar_labels,
            k=10
        )
        
        # Build context based on verdict
        if verdict == "Incorrect":
            # Drop flow (same as E4)
            predictions.append({
                'flow_id': idx,
                'true_label': true_label,
                'predicted_label': None,
                'is_correct': None,
                'verdict': verdict,
                'num_retrieved': len(results),
                'num_kept': len(grader_result.kept_rules),
                'agreement_score': agreement_score,
                'num_neighbours': num_neighbours,
                'dropped': True
            })
            continue
        
        # Build verdict-specific context
        context = build_context_for_verdict(
            grader_result=grader_result,
            flow_vec=numeric_vec,
            exemplar_pool=exemplar_pool,
            exemplar_labels=exemplar_labels
        )
        
        # Build LLM prompt
        prompt = f"""You are a network intrusion detection expert. Classify the following network flow.

**Retrieved Rules and Context:**
{context}

**Flow to Classify:**
{flow_json}

**Task:** Classify as one of: {', '.join(['Benign', 'DDoS', 'DoS', 'Reconnaissance', 'Theft', 'Attack'])}

Output JSON: {{"label": "<class>", "reason": "<explanation>"}}
"""
        
        # Call LLM
        try:
            response = call_llm(
                messages=[{"role": "user", "content": prompt}],
                model="gpt-6-luna",
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response)
            predicted_label = result.get('label', 'Benign')
            reason = result.get('reason', '')
            
        except Exception as e:
            predicted_label = 'Benign'
            reason = f"Error: {str(e)}"
        
        predictions.append({
            'flow_id': idx,
            'true_label': true_label,
            'predicted_label': predicted_label,
            'is_correct': (predicted_label == true_label),
            'verdict': verdict,
            'num_retrieved': len(results),
            'num_kept': len(grader_result.kept_rules),
            'agreement_score': agreement_score,
            'num_neighbours': num_neighbours,
            'reason': reason,
            'dropped': False
        })
    
    # Save predictions
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    pred_df = pd.DataFrame(predictions)
    pred_path = output_dir / f"predictions_{timestamp}.parquet"
    pred_df.to_parquet(pred_path)
    
    # Compute metrics (excluding dropped flows)
    evaluated = pred_df[pred_df['dropped'] == False].copy()
    
    if len(evaluated) == 0:
        print("ERROR: All flows were dropped!")
        sys.exit(1)
    
    y_true = evaluated['true_label'].values
    y_pred = evaluated['predicted_label'].values
    
    accuracy = accuracy_score(y_true, y_pred)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average='macro', zero_division=0
    )
    
    # Compute verdict distribution
    verdict_counts = pred_df['verdict'].value_counts().to_dict()
    dropped_count = pred_df['dropped'].sum()
    
    metrics = {
        'dataset': dataset,
        'experiment': 'E6',
        'library_path': str(merged_library_path),
        'library_size': library.size(),
        'test_size': len(test_df),
        'evaluated_size': len(evaluated),
        'dropped_count': int(dropped_count),
        'accuracy': float(accuracy),
        'precision': float(precision),
        'recall': float(recall),
        'f1': float(f1),
        'verdict_distribution': verdict_counts,
        'grader_thresholds': {'hi': hi, 'lo': lo},
        'retrieval_k': k,
        'timestamp': timestamp
    }
    
    metrics_path = output_dir / f"metrics_{timestamp}.json"
    with open(metrics_path, 'w') as f:
        json.dump(metrics, f, indent=2)
    
    print("\n" + "=" * 80)
    print("E6 RESULTS (CRAG on Merged Library)")
    print("=" * 80)
    print(f"Library size:  {library.size()} rules")
    print(f"Test flows:    {len(test_df)}")
    print(f"Evaluated:     {len(evaluated)} ({len(evaluated)/len(test_df)*100:.1f}%)")
    print(f"Dropped:       {dropped_count} ({dropped_count/len(test_df)*100:.1f}%)")
    print()
    print(f"Accuracy:      {accuracy*100:.2f}%")
    print(f"Precision:     {precision*100:.2f}%")
    print(f"Recall:        {recall*100:.2f}%")
    print(f"F1:            {f1*100:.2f}%")
    print()
    print("Verdict distribution:")
    for verdict, count in sorted(verdict_counts.items()):
        print(f"  {verdict:12s}: {count:4d} ({count/len(test_df)*100:.1f}%)")
    print()
    print(f"Results saved:")
    print(f"  {pred_path}")
    print(f"  {metrics_path}")
    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(
        description="Run E6 test (CRAG on merged library)"
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["bot", "ton"],
        help="Dataset to test"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit number of test flows (for debugging)"
    )
    parser.add_argument(
        "--hi",
        type=float,
        default=0.8,
        help="High threshold for grading (default: 0.8)"
    )
    parser.add_argument(
        "--lo",
        type=float,
        default=0.5,
        help="Low threshold for grading (default: 0.5)"
    )
    parser.add_argument(
        "--k",
        type=int,
        default=5,
        help="Number of rules to retrieve (default: 5)"
    )
    
    args = parser.parse_args()
    
    test_e6(
        dataset=args.dataset,
        limit=args.limit,
        hi=args.hi,
        lo=args.lo,
        k=args.k
    )


if __name__ == "__main__":
    main()
