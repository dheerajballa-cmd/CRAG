"""
Confirm Grader Thresholds with LLM (Phase 7, Task 7.5)

Takes top (hi, lo) pairs from grid search and runs with LLM
on validation set to confirm classification accuracy.

Freezes the winner in configs/e5_{dataset}.yaml
"""

import argparse
import sys
from pathlib import Path
import pandas as pd
import numpy as np
import json
from datetime import datetime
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
from sklearn.metrics import accuracy_score, f1_score


def test_threshold_pair(
    llm: LLMClient,
    library: StructuredExperienceLibrary,
    val_df: pd.DataFrame,
    scaler,
    rule_stats: pd.DataFrame,
    hi: float,
    lo: float,
    classes: List[str],
    dataset: str,
    k: int = 5,
    limit: int = 300
) -> Dict:
    """
    Test one (hi, lo) pair with LLM classification.
    """
    from tqdm import tqdm
    
    predictions = []
    true_labels = []
    verdicts = []
    
    # Limit to first N flows
    test_df = val_df.head(limit)
    
    for _, row in tqdm(test_df.iterrows(), total=len(test_df), desc=f"Testing hi={hi}, lo={lo}"):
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
            # No rules: predict using zero-shot
            prompt = get_classification_prompt(
                flow_json=flow_json,
                classes=classes,
                retrieved_rule=None,
                dataset_name=dataset
            )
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
            verdicts.append(verdict)
            
            # Build context (E5 style - full CRAG)
            context, metadata = build_context_for_verdict(
                verdict=verdict,
                kept_rules=grader_result.kept_rules,
                flow=flow_dict,
                exemplar_pool_index=library.exemplar_index,
                exemplar_labels=library.exemplar_labels,
                scaler=scaler
            )
            
            # Classify
            prompt = get_classification_prompt(
                flow_json=flow_json,
                classes=classes,
                retrieved_rule=context,
                dataset_name=dataset
            )
        
        response = llm.call(
            messages=[{"role": "user", "content": prompt}],
            response_format=ClassificationOutput
        )
        
        output = ClassificationOutput.model_validate_json(response)
        predictions.append(output.label)
        true_labels.append(true_label)
    
    # Compute metrics
    accuracy = accuracy_score(true_labels, predictions)
    macro_f1 = f1_score(true_labels, predictions, labels=classes, average='macro', zero_division=0.0)
    
    # Verdict distribution
    if verdicts:
        verdict_counts = {
            'Correct': verdicts.count('Correct'),
            'Ambiguous': verdicts.count('Ambiguous'),
            'Incorrect': verdicts.count('Incorrect')
        }
    else:
        verdict_counts = {}
    
    return {
        'hi': hi,
        'lo': lo,
        'accuracy': accuracy,
        'macro_f1': macro_f1,
        'verdict_counts': verdict_counts,
        'num_flows': len(test_df)
    }


def main():
    parser = argparse.ArgumentParser(
        description="Confirm grader thresholds with LLM"
    )
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["bot", "ton"],
        help="Dataset"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=300,
        help="Number of validation flows to test (default: 300)"
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=2,
        help="Test top N candidates from grid search (default: 2)"
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("GRADER THRESHOLD CONFIRMATION WITH LLM")
    print("=" * 80)
    print(f"Dataset: {args.dataset}")
    print(f"Testing: {args.limit} validation flows")
    print(f"Candidates: Top {args.top_n} from grid search")
    print()
    
    # Paths
    root = Path(__file__).parent.parent
    library_path = root / "runs" / f"library_e1s_{args.dataset}"
    scaler_path = root / "data" / "processed" / f"scaler_{args.dataset}.joblib"
    tuning_path = root / "runs" / f"grader_tuning_{args.dataset}.json"
    
    # Load tuning results
    if not tuning_path.exists():
        print(f"ERROR: Tuning results not found at {tuning_path}")
        print(f"Run: python scripts/tune_grader_thresholds.py --dataset {args.dataset}")
        sys.exit(1)
    
    with open(tuning_path, 'r') as f:
        tuning_results = json.load(f)
    
    candidates = tuning_results['top_3'][:args.top_n]
    k = tuning_results.get('k', 5)
    
    print(f"Grid search results loaded")
    print(f"Testing top {len(candidates)} candidates:")
    for i, c in enumerate(candidates, 1):
        print(f"  {i}. hi={c['hi']}, lo={c['lo']} (grid acc={c['accuracy']*100:.1f}%)")
    print()
    
    # Load library
    library = StructuredExperienceLibrary.load(str(library_path))
    print(f"✓ Library loaded: {library.size()} rules")
    
    # Load rule stats
    rule_stats = pd.read_parquet(library_path / "rule_stats.parquet")
    rule_stats = rule_stats.set_index('flow_id')
    
    # Load splits
    splits = load_splits(dataset=args.dataset)
    val_df = splits['val']
    
    # Load scaler
    scaler = joblib.load(scaler_path)
    
    # Get classes
    if args.dataset == "bot":
        classes = ["Benign", "DDoS", "DoS", "Reconnaissance"]
    else:
        classes = ["Benign", "scanning", "ddos", "Backdoor", "dos",
                  "injection", "password", "xss", "mitm"]
    
    # Initialize LLM
    llm = LLMClient(model="qwen/qwen-2.5-72b-instruct", provider="groq")
    print("✓ LLM initialized")
    print()
    
    # Test each candidate
    print("Testing candidates with LLM...")
    print("=" * 80)
    
    test_results = []
    
    for candidate in candidates:
        print(f"\nTesting hi={candidate['hi']}, lo={candidate['lo']}...")
        result = test_threshold_pair(
            llm=llm,
            library=library,
            val_df=val_df,
            scaler=scaler,
            rule_stats=rule_stats,
            hi=candidate['hi'],
            lo=candidate['lo'],
            classes=classes,
            dataset=args.dataset,
            k=k,
            limit=args.limit
        )
        test_results.append(result)
        
        print(f"  Accuracy: {result['accuracy']*100:.2f}%")
        print(f"  Macro F1: {result['macro_f1']*100:.2f}%")
        print(f"  Verdicts: {result['verdict_counts']}")
    
    print("=" * 80)
    print()
    
    # Select best
    best = max(test_results, key=lambda x: x['macro_f1'])
    
    print("=" * 80)
    print("BEST THRESHOLD PAIR")
    print("=" * 80)
    print(f"hi = {best['hi']}")
    print(f"lo = {best['lo']}")
    print(f"Accuracy: {best['accuracy']*100:.2f}%")
    print(f"Macro F1: {best['macro_f1']*100:.2f}%")
    print(f"Verdict distribution: {best['verdict_counts']}")
    print()
    
    # Create E5 config
    config = {
        'name': 'E5 (Full CRAG)',
        'description': 'Corrective RAG with grader and exemplar correction',
        'retrieval': {
            'mode': 'hybrid',
            'k': k,
            'rrf_c': 60
        },
        'grader': {
            'hi': best['hi'],
            'lo': best['lo'],
            'support_threshold': 5,
            'tuning': {
                'validation_flows': args.limit,
                'grid_search_accuracy': [c['accuracy'] for c in candidates],
                'llm_confirmation_f1': [r['macro_f1'] for r in test_results],
                'selection_criterion': 'macro_f1'
            }
        },
        'context': {
            'correct_max_rules': 3,
            'ambiguous_max_exemplars': 5,
            'incorrect_max_exemplars': 5
        },
        'library': {
            'path': f'runs/library_e1s_{args.dataset}',
            'type': 'structured'
        },
        'frozen': True,
        'frozen_date': datetime.now().strftime('%Y-%m-%d')
    }
    
    config_path = root / "configs" / f"e5_{args.dataset}.yaml"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(config_path, 'w') as f:
        yaml.dump(config, f, default_flow_style=False, sort_keys=False)
    
    print(f"✓ Config saved to {config_path}")
    print()
    
    # Save confirmation results
    confirmation_output = {
        'dataset': args.dataset,
        'candidates_tested': test_results,
        'best': best,
        'frozen_config': config
    }
    
    output_path = root / "runs" / f"grader_confirmation_{args.dataset}.json"
    with open(output_path, 'w') as f:
        json.dump(confirmation_output, f, indent=2)
    
    print(f"✓ Confirmation results saved to {output_path}")
    print()
    
    print("=" * 80)
    print("NEXT STEPS")
    print("=" * 80)
    print("\n1. Run E4 test (filter only):")
    print(f"   python scripts/run_e4_test.py --dataset {args.dataset} --limit 50")
    print("\n2. Run E5 test (full CRAG):")
    print(f"   python scripts/run_e5_test.py --dataset {args.dataset} --limit 50")
    print()


if __name__ == "__main__":
    main()
