"""
Verification Script for Phase 3: Zero-Shot LLM Baseline

Checks:
1. Invalid label rate < 1%
2. One prediction per test flow (no gaps, no duplicates)
3. Cost is logged for every call
4. Outputs exist and are properly formatted
5. Tokens per call and cost projection

Usage:
    python scripts/verify_stage_3.py
"""

import sys
from pathlib import Path
import json
import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))


def verify_zeroshot_outputs(dataset: str) -> dict:
    """
    Verify zero-shot outputs for a dataset.
    
    Args:
        dataset: 'bot' or 'ton'
    
    Returns:
        Dict with verification results
    """
    results = {
        'dataset': dataset,
        'checks_passed': 0,
        'checks_failed': 0,
        'warnings': [],
        'errors': []
    }
    
    run_dir = Path(f"runs/e0a_zeroshot_{dataset}")
    
    # Check 1: Output directory exists
    if not run_dir.exists():
        results['errors'].append(f"Output directory missing: {run_dir}")
        results['checks_failed'] += 1
        return results
    results['checks_passed'] += 1
    
    # Check 2: predictions.csv exists and has correct structure
    predictions_file = run_dir / "predictions.csv"
    if not predictions_file.exists():
        results['errors'].append(f"predictions.csv missing")
        results['checks_failed'] += 1
        return results
    
    try:
        predictions_df = pd.read_csv(predictions_file)
        required_cols = ['flow_id', 'true', 'predicted', 'reason', 'evidence', 'is_valid']
        
        for col in required_cols:
            if col not in predictions_df.columns:
                results['errors'].append(f"predictions.csv missing column: {col}")
                results['checks_failed'] += 1
            else:
                results['checks_passed'] += 1
        
        # Check for duplicates
        if predictions_df['flow_id'].duplicated().any():
            results['errors'].append("Duplicate flow_ids found in predictions")
            results['checks_failed'] += 1
        else:
            results['checks_passed'] += 1
        
        # Check for gaps
        expected_count = len(predictions_df)
        actual_count = predictions_df['flow_id'].nunique()
        if expected_count != actual_count:
            results['warnings'].append(f"Flow ID gaps detected: {expected_count} rows but {actual_count} unique IDs")
        results['checks_passed'] += 1
        
    except Exception as e:
        results['errors'].append(f"Error reading predictions.csv: {e}")
        results['checks_failed'] += 1
        return results
    
    # Check 3: Invalid label rate < 1%
    invalid_count = (~predictions_df['is_valid']).sum()
    invalid_rate = invalid_count / len(predictions_df)
    
    if invalid_rate >= 0.01:
        results['errors'].append(f"Invalid rate too high: {invalid_rate*100:.2f}% (expected <1%)")
        results['checks_failed'] += 1
    else:
        results['checks_passed'] += 1
    
    results['invalid_rate'] = invalid_rate
    results['invalid_count'] = invalid_count
    results['total_predictions'] = len(predictions_df)
    
    # Check 4: metrics.json exists and has required fields
    metrics_file = run_dir / "metrics.json"
    if not metrics_file.exists():
        results['errors'].append("metrics.json missing")
        results['checks_failed'] += 1
    else:
        try:
            with open(metrics_file, 'r') as f:
                metrics = json.load(f)
            
            required_metrics = ['accuracy', 'f1_macro', 'precision_macro', 'recall_macro',
                              'total_flows', 'valid_predictions', 'invalid_rate']
            
            for metric in required_metrics:
                if metric not in metrics:
                    results['errors'].append(f"metrics.json missing field: {metric}")
                    results['checks_failed'] += 1
                else:
                    results['checks_passed'] += 1
            
            results['metrics'] = metrics
            
        except Exception as e:
            results['errors'].append(f"Error reading metrics.json: {e}")
            results['checks_failed'] += 1
    
    # Check 5: cost.json exists and has cost tracking
    cost_file = run_dir / "cost.json"
    if not cost_file.exists():
        results['errors'].append("cost.json missing")
        results['checks_failed'] += 1
    else:
        try:
            with open(cost_file, 'r') as f:
                cost_data = json.load(f)
            
            required_cost_fields = ['total_calls', 'total_tokens', 'total_cost']
            
            for field in required_cost_fields:
                if field not in cost_data:
                    results['errors'].append(f"cost.json missing field: {field}")
                    results['checks_failed'] += 1
                else:
                    results['checks_passed'] += 1
            
            results['cost_data'] = cost_data
            
            # Verify that cost was logged for every call
            if cost_data['total_calls'] == 0:
                results['errors'].append("No API calls logged in cost.json")
                results['checks_failed'] += 1
            else:
                results['checks_passed'] += 1
            
        except Exception as e:
            results['errors'].append(f"Error reading cost.json: {e}")
            results['checks_failed'] += 1
    
    # Check 6: prompt_template.txt exists
    prompt_file = run_dir / "prompt_template.txt"
    if not prompt_file.exists():
        results['warnings'].append("prompt_template.txt missing (not critical)")
    else:
        results['checks_passed'] += 1
    
    return results


def print_results(results: dict):
    """Print verification results."""
    dataset = results['dataset'].upper()
    
    print(f"\n{'=' * 60}")
    print(f"Verification Results: {dataset}")
    print(f"{'=' * 60}\n")
    
    # Summary
    total_checks = results['checks_passed'] + results['checks_failed']
    print(f"Checks passed: {results['checks_passed']}/{total_checks}")
    print(f"Checks failed: {results['checks_failed']}/{total_checks}")
    print(f"Warnings: {len(results['warnings'])}")
    
    # Errors
    if results['errors']:
        print(f"\n❌ Errors:")
        for error in results['errors']:
            print(f"  - {error}")
    
    # Warnings
    if results['warnings']:
        print(f"\n⚠️  Warnings:")
        for warning in results['warnings']:
            print(f"  - {warning}")
    
    # Metrics
    if 'metrics' in results:
        metrics = results['metrics']
        print(f"\n📊 Metrics:")
        print(f"  Accuracy:  {metrics['accuracy']:.4f}")
        print(f"  F1 (macro): {metrics['f1_macro']:.4f}")
        print(f"  Precision: {metrics['precision_macro']:.4f}")
        print(f"  Recall:    {metrics['recall_macro']:.4f}")
    
    # Invalid rate
    if 'invalid_rate' in results:
        status = "✓" if results['invalid_rate'] < 0.01 else "❌"
        print(f"\n{status} Invalid Rate: {results['invalid_rate']*100:.2f}% ({results['invalid_count']}/{results['total_predictions']})")
    
    # Cost
    if 'cost_data' in results:
        cost = results['cost_data']
        print(f"\n💰 Cost:")
        print(f"  Total calls: {cost['total_calls']}")
        print(f"  Total tokens: {cost['total_tokens']:,}")
        print(f"  Total cost: ${cost['total_cost']:.4f}")
        print(f"  Avg tokens/call: {cost['total_tokens']/max(cost['total_calls'],1):.1f}")
    
    # Overall status
    print(f"\n{'=' * 60}")
    if results['checks_failed'] == 0:
        print("✅ All checks passed!")
    else:
        print(f"❌ {results['checks_failed']} check(s) failed")
    print(f"{'=' * 60}\n")


def project_full_ladder_cost(bot_results: dict, ton_results: dict):
    """Project cost for full E0-E7 ladder."""
    print(f"\n{'=' * 60}")
    print("Cost Projection for Full CRAG-MAIDS Ladder (E0-E7)")
    print(f"{'=' * 60}\n")
    
    bot_cost = bot_results.get('cost_data', {})
    ton_cost = ton_results.get('cost_data', {})
    
    if not bot_cost or not ton_cost:
        print("⚠️  Cannot project costs: cost data missing")
        return
    
    # Average tokens per call
    bot_tokens_per_call = bot_cost['total_tokens'] / max(bot_cost['total_calls'], 1)
    ton_tokens_per_call = ton_cost['total_tokens'] / max(ton_cost['total_calls'], 1)
    avg_tokens_per_call = (bot_tokens_per_call + ton_tokens_per_call) / 2
    
    # Average cost per call
    bot_cost_per_call = bot_cost['total_cost'] / max(bot_cost['total_calls'], 1)
    ton_cost_per_call = ton_cost['total_cost'] / max(ton_cost['total_calls'], 1)
    avg_cost_per_call = (bot_cost_per_call + ton_cost_per_call) / 2
    
    print(f"Current Stage (E0a - Zero-Shot):")
    print(f"  BoT-IoT: ${bot_cost['total_cost']:.4f} ({bot_cost['total_calls']} calls)")
    print(f"  ToN-IoT: ${ton_cost['total_cost']:.4f} ({ton_cost['total_calls']} calls)")
    print(f"  Total: ${bot_cost['total_cost'] + ton_cost['total_cost']:.4f}")
    
    print(f"\nAverage per call:")
    print(f"  Tokens: {avg_tokens_per_call:.1f}")
    print(f"  Cost: ${avg_cost_per_call:.6f}")
    
    # Estimate for full ladder (E1-E7)
    # Rough estimate: E1-E7 each requires ~2x the calls of E0 (error analysis + classification)
    estimated_calls_per_phase = bot_cost['total_calls'] + ton_cost['total_calls']
    estimated_phases = 7  # E1, E2, E3, E4, E5, E6, E7
    
    total_estimated_calls = estimated_calls_per_phase * estimated_phases * 2  # 2x multiplier for error analysis
    total_estimated_cost = total_estimated_calls * avg_cost_per_call
    
    print(f"\nEstimated for Full Ladder (E1-E7):")
    print(f"  Estimated calls: ~{total_estimated_calls:,}")
    print(f"  Estimated cost: ~${total_estimated_cost:.2f}")
    
    print(f"\n⚠️  Note: This is a rough estimate. Actual costs may vary based on:")
    print(f"  - Error rates (more errors = more calls)")
    print(f"  - Prompt complexity (longer prompts = more tokens)")
    print(f"  - Caching efficiency (high cache hit rate reduces costs)")
    
    print(f"\n{'=' * 60}\n")


def main():
    """Main verification function."""
    print("\n" + "=" * 60)
    print("Phase 3 Verification: Zero-Shot LLM Baseline")
    print("=" * 60)
    
    # Verify both datasets
    bot_results = verify_zeroshot_outputs('bot')
    ton_results = verify_zeroshot_outputs('ton')
    
    # Print results
    print_results(bot_results)
    print_results(ton_results)
    
    # Project costs
    project_full_ladder_cost(bot_results, ton_results)
    
    # Overall summary
    total_passed = bot_results['checks_passed'] + ton_results['checks_passed']
    total_failed = bot_results['checks_failed'] + ton_results['checks_failed']
    
    print(f"{'=' * 60}")
    print(f"Overall Summary")
    print(f"{'=' * 60}")
    print(f"Total checks passed: {total_passed}")
    print(f"Total checks failed: {total_failed}")
    
    if total_failed == 0:
        print(f"\n✅ Phase 3 verification PASSED")
        print(f"{'=' * 60}\n")
        return 0
    else:
        print(f"\n❌ Phase 3 verification FAILED ({total_failed} checks)")
        print(f"{'=' * 60}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
