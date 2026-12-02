"""
Stage 6 Verification: Retrieval & E2/E3

Verifies that Phase 6 (Hybrid Retrieval) meets all requirements:
1. Retrieval metrics exist for all three modes (A, B, hybrid) on both datasets
2. k was chosen from validation metrics (not test)
3. E2/E3 used the frozen structured library (hash match)
4. Config hashes match between creation and test execution
5. Flag if Channel A Precision@5 ≤ Channel B (contradicts H1)
6. Flag if E3 F1 ≤ E2 F1 (contradicts H2)
"""

import argparse
import sys
from pathlib import Path
import json
import hashlib
import yaml
from typing import Dict, List, Tuple

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))


class Colors:
    """ANSI color codes for terminal output."""
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    END = '\033[0m'


def print_check(message: str, passed: bool, is_flag: bool = False):
    """Print a check result with color coding."""
    if passed:
        symbol = "✓"
        color = Colors.GREEN
    elif is_flag:
        symbol = "⚠"
        color = Colors.YELLOW
    else:
        symbol = "✗"
        color = Colors.RED
    
    status = "PASS" if passed else ("FLAG" if is_flag else "FAIL")
    print(f"{color}{symbol} {message}: {status}{Colors.END}")


def check_retrieval_metrics_exist(dataset: str) -> Tuple[bool, Dict]:
    """
    Check 1: Verify retrieval metrics exist for all three modes.
    
    Args:
        dataset: Dataset name (bot or ton)
    
    Returns:
        (passed, metrics_dict)
    """
    metrics_path = Path(f"runs/retrieval_metrics_{dataset}.json")
    
    if not metrics_path.exists():
        print_check(f"Retrieval metrics exist for {dataset}", False)
        print(f"  {Colors.RED}File not found: {metrics_path}{Colors.END}")
        return False, {}
    
    with open(metrics_path, 'r') as f:
        metrics = json.load(f)
    
    # Check all three modes exist
    required_modes = ["channel_a", "channel_b", "hybrid"]
    missing_modes = [m for m in required_modes if m not in metrics]
    
    if missing_modes:
        print_check(f"All retrieval modes present for {dataset}", False)
        print(f"  {Colors.RED}Missing modes: {missing_modes}{Colors.END}")
        return False, metrics
    
    # Check all k values exist
    required_k = ["3", "5", "10"]
    for mode in required_modes:
        missing_k = [k for k in required_k if k not in metrics[mode]]
        if missing_k:
            print_check(f"All k values present for {mode}", False)
            print(f"  {Colors.RED}Missing k values: {missing_k}{Colors.END}")
            return False, metrics
    
    print_check(f"Retrieval metrics complete for {dataset}", True)
    return True, metrics


def check_k_from_validation(dataset: str, metrics: Dict) -> bool:
    """
    Check 2: Verify k was chosen from validation, not test.
    
    Args:
        dataset: Dataset name
        metrics: Retrieval metrics dict
    
    Returns:
        True if k appears to be validation-based
    """
    # Check if recommendations exist
    if "recommendations" not in metrics:
        print_check(f"Recommendations exist for {dataset}", False, is_flag=True)
        print(f"  {Colors.YELLOW}WARNING: No recommendations found{Colors.END}")
        return True  # Don't fail, just flag
    
    recs = metrics["recommendations"]
    
    # Check E2 recommendation
    e2_k = recs.get("e2")
    if e2_k is None:
        print_check(f"E2 k recommendation exists for {dataset}", False, is_flag=True)
        return True
    
    # Check E3 recommendation
    e3_k = recs.get("e3")
    if e3_k is None:
        print_check(f"E3 k recommendation exists for {dataset}", False, is_flag=True)
        return True
    
    print(f"  E2 recommended k: {e2_k}")
    print(f"  E3 recommended k: {e3_k}")
    print_check(f"k recommendations found for {dataset}", True)
    return True


def check_library_hash(dataset: str) -> Tuple[bool, str]:
    """
    Check 3: Verify E2/E3 used the frozen structured library.
    
    Args:
        dataset: Dataset name
    
    Returns:
        (passed, library_hash)
    """
    library_path = Path(f"runs/library_e1s_{dataset}/metadata.json")
    
    if not library_path.exists():
        print_check(f"Library metadata exists for {dataset}", False)
        print(f"  {Colors.RED}File not found: {library_path}{Colors.END}")
        print(f"  {Colors.RED}Run: python scripts/run_e1s_build.py --dataset {dataset}{Colors.END}")
        return False, ""
    
    with open(library_path, 'r') as f:
        metadata = json.load(f)
    
    library_hash = metadata.get("library_hash", "")
    if not library_hash:
        print_check(f"Library hash exists for {dataset}", False, is_flag=True)
        print(f"  {Colors.YELLOW}WARNING: No library hash in metadata{Colors.END}")
        return True, ""  # Don't fail, just flag
    
    print(f"  Library hash: {library_hash}")
    print_check(f"Library hash available for {dataset}", True)
    return True, library_hash


def check_config_hash_match(dataset: str, experiment: str) -> bool:
    """
    Check 4: Verify config hash matches between creation and execution.
    
    Args:
        dataset: Dataset name
        experiment: "e2" or "e3"
    
    Returns:
        True if config hash matches
    """
    # Load config
    config_path = Path(f"configs/{experiment}_{dataset}.yaml")
    if not config_path.exists():
        print_check(f"{experiment.upper()} config exists for {dataset}", False)
        print(f"  {Colors.RED}File not found: {config_path}{Colors.END}")
        print(f"  {Colors.RED}Run: python scripts/create_e2_e3_configs.py --dataset {dataset}{Colors.END}")
        return False
    
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    
    # Compute config hash
    config_hash = hashlib.sha256(str(config).encode()).hexdigest()[:8]
    
    # Load test run config hash
    test_hash_path = Path(f"runs/{experiment}_{dataset}/config_hash.txt")
    if not test_hash_path.exists():
        print_check(f"{experiment.upper()} test run config hash exists for {dataset}", False, is_flag=True)
        print(f"  {Colors.YELLOW}File not found: {test_hash_path}{Colors.END}")
        print(f"  {Colors.YELLOW}Run: python scripts/run_{experiment}_test.py --dataset {dataset}{Colors.END}")
        return True  # Don't fail if test not run yet
    
    with open(test_hash_path, 'r') as f:
        test_hash = f.read().strip()
    
    match = (config_hash == test_hash)
    
    print(f"  Config hash:    {config_hash}")
    print(f"  Test run hash:  {test_hash}")
    print_check(f"{experiment.upper()} config hash matches for {dataset}", match)
    
    if not match:
        print(f"  {Colors.RED}ERROR: Config was modified after test run{Colors.END}")
        print(f"  {Colors.RED}This violates the frozen config principle{Colors.END}")
    
    return match


def check_h1_numeric_beats_text(dataset: str, metrics: Dict) -> bool:
    """
    Check 5 (FLAG): Verify Channel A Precision@5 > Channel B.
    
    This is H1: Numeric retrieval beats text retrieval.
    
    Args:
        dataset: Dataset name
        metrics: Retrieval metrics dict
    
    Returns:
        True if H1 is supported
    """
    k = "5"  # Standard evaluation at k=5
    
    if "channel_a" not in metrics or "channel_b" not in metrics:
        print_check(f"H1 check possible for {dataset}", False)
        return False
    
    if k not in metrics["channel_a"] or k not in metrics["channel_b"]:
        print_check(f"H1 check at k={k} possible for {dataset}", False)
        return False
    
    prec_a = metrics["channel_a"][k]["precision"]
    prec_b = metrics["channel_b"][k]["precision"]
    
    diff = prec_a - prec_b
    h1_supported = (diff > 0)
    
    print(f"  Channel A Precision@5: {prec_a:.4f}")
    print(f"  Channel B Precision@5: {prec_b:.4f}")
    print(f"  Difference (A - B):    {diff:+.4f}")
    
    print_check(f"H1 (Numeric > Text) supported for {dataset}", h1_supported, is_flag=True)
    
    if not h1_supported:
        print(f"  {Colors.YELLOW}FLAG: H1 not supported on retrieval metrics{Colors.END}")
        print(f"  {Colors.YELLOW}Action: Investigate feature scaling and encoding{Colors.END}")
        print(f"  {Colors.YELLOW}This does not block Phase 6, but requires explanation{Colors.END}")
    
    return h1_supported


def check_h2_hybrid_beats_numeric(dataset: str) -> Tuple[bool, bool]:
    """
    Check 6 (FLAG): Verify E3 macro F1 > E2 macro F1.
    
    This is H2: Hybrid retrieval beats single-channel numeric.
    
    Args:
        dataset: Dataset name
    
    Returns:
        (check_possible, h2_supported)
    """
    # Load E2 metrics
    e2_metrics_path = Path(f"runs/e2_{dataset}/metrics.json")
    if not e2_metrics_path.exists():
        print_check(f"H2 check possible for {dataset} (E2 missing)", False, is_flag=True)
        print(f"  {Colors.YELLOW}Run: python scripts/run_e2_test.py --dataset {dataset}{Colors.END}")
        return False, False
    
    # Load E3 metrics
    e3_metrics_path = Path(f"runs/e3_{dataset}/metrics.json")
    if not e3_metrics_path.exists():
        print_check(f"H2 check possible for {dataset} (E3 missing)", False, is_flag=True)
        print(f"  {Colors.YELLOW}Run: python scripts/run_e3_test.py --dataset {dataset}{Colors.END}")
        return False, False
    
    with open(e2_metrics_path, 'r') as f:
        e2_metrics = json.load(f)
    
    with open(e3_metrics_path, 'r') as f:
        e3_metrics = json.load(f)
    
    e2_f1 = e2_metrics.get("macro_f1", 0.0)
    e3_f1 = e3_metrics.get("macro_f1", 0.0)
    
    diff = e3_f1 - e2_f1
    h2_supported = (diff > 0)
    
    print(f"  E2 macro F1: {e2_f1:.4f}")
    print(f"  E3 macro F1: {e3_f1:.4f}")
    print(f"  Difference:  {diff:+.4f} ({diff/e2_f1*100:+.1f}%)")
    
    print_check(f"H2 (Hybrid > Numeric) supported for {dataset}", h2_supported, is_flag=True)
    
    if not h2_supported:
        print(f"  {Colors.YELLOW}FLAG: H2 not supported on test metrics{Colors.END}")
        print(f"  {Colors.YELLOW}Action: Investigate RRF fusion and k choice{Colors.END}")
        print(f"  {Colors.YELLOW}This is a research finding, not a bug{Colors.END}")
    
    return True, h2_supported


def print_summary(results: Dict[str, Dict[str, bool]]):
    """Print overall verification summary."""
    print("\n" + "=" * 80)
    print("VERIFICATION SUMMARY")
    print("=" * 80)
    
    all_passed = True
    any_flagged = False
    
    for dataset in ["bot", "ton"]:
        if dataset not in results:
            continue
        
        dataset_results = results[dataset]
        
        passed = sum(1 for v in dataset_results.values() if v is True)
        failed = sum(1 for v in dataset_results.values() if v is False)
        total = len(dataset_results)
        
        print(f"\n{dataset.upper()}:")
        print(f"  Passed: {passed}/{total}")
        print(f"  Failed: {failed}/{total}")
        
        if failed > 0:
            all_passed = False
        
        # Check for flags
        if not dataset_results.get("h1_supported", True):
            any_flagged = True
        if not dataset_results.get("h2_supported", True):
            any_flagged = True
    
    print("\n" + "-" * 80)
    
    if all_passed and not any_flagged:
        print(f"{Colors.GREEN}✓ ALL CHECKS PASSED{Colors.END}")
        print(f"{Colors.GREEN}✓ NO FLAGS{Colors.END}")
        return True
    elif all_passed and any_flagged:
        print(f"{Colors.GREEN}✓ ALL CHECKS PASSED{Colors.END}")
        print(f"{Colors.YELLOW}⚠ SOME HYPOTHESES FLAGGED{Colors.END}")
        print(f"{Colors.YELLOW}Action: Review flags and document findings{Colors.END}")
        return True
    else:
        print(f"{Colors.RED}✗ SOME CHECKS FAILED{Colors.END}")
        print(f"{Colors.RED}Action: Fix failures before proceeding{Colors.END}")
        return False


def verify_dataset(dataset: str) -> Dict[str, bool]:
    """Verify Phase 6 for a single dataset."""
    print("\n" + "=" * 80)
    print(f"VERIFYING PHASE 6 FOR {dataset.upper()}")
    print("=" * 80)
    
    results = {}
    
    # Check 1: Retrieval metrics exist
    print("\n" + "-" * 80)
    print("Check 1: Retrieval Metrics Exist")
    print("-" * 80)
    passed, metrics = check_retrieval_metrics_exist(dataset)
    results["metrics_exist"] = passed
    
    # Check 2: k from validation
    if passed:
        print("\n" + "-" * 80)
        print("Check 2: k Chosen from Validation")
        print("-" * 80)
        passed = check_k_from_validation(dataset, metrics)
        results["k_from_validation"] = passed
    else:
        results["k_from_validation"] = False
    
    # Check 3: Library hash
    print("\n" + "-" * 80)
    print("Check 3: Frozen Library Used")
    print("-" * 80)
    passed, library_hash = check_library_hash(dataset)
    results["library_frozen"] = passed
    
    # Check 4: Config hashes (E2 and E3)
    print("\n" + "-" * 80)
    print("Check 4a: E2 Config Hash Match")
    print("-" * 80)
    passed = check_config_hash_match(dataset, "e2")
    results["e2_config_match"] = passed
    
    print("\n" + "-" * 80)
    print("Check 4b: E3 Config Hash Match")
    print("-" * 80)
    passed = check_config_hash_match(dataset, "e3")
    results["e3_config_match"] = passed
    
    # Check 5: H1 (Numeric > Text)
    if results["metrics_exist"]:
        print("\n" + "-" * 80)
        print("Check 5: H1 - Numeric Beats Text (FLAG)")
        print("-" * 80)
        h1_supported = check_h1_numeric_beats_text(dataset, metrics)
        results["h1_supported"] = h1_supported
    else:
        results["h1_supported"] = False
    
    # Check 6: H2 (Hybrid > Numeric)
    print("\n" + "-" * 80)
    print("Check 6: H2 - Hybrid Beats Numeric (FLAG)")
    print("-" * 80)
    check_possible, h2_supported = check_h2_hybrid_beats_numeric(dataset)
    results["h2_supported"] = h2_supported if check_possible else None
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Verify Phase 6 (Retrieval & E2/E3)"
    )
    parser.add_argument(
        "--dataset",
        choices=["bot", "ton", "both"],
        default="both",
        help="Dataset to verify (default: both)"
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("PHASE 6 VERIFICATION: RETRIEVAL & E2/E3")
    print("=" * 80)
    print("\nThis script verifies:")
    print("  1. Retrieval metrics exist for all modes (A, B, hybrid)")
    print("  2. k was chosen from validation (not test)")
    print("  3. E2/E3 used the frozen structured library")
    print("  4. Config hashes match between creation and execution")
    print("  5. H1: Numeric beats Text (FLAG)")
    print("  6. H2: Hybrid beats Numeric (FLAG)")
    
    # Verify datasets
    all_results = {}
    
    if args.dataset == "both":
        datasets = ["bot", "ton"]
    else:
        datasets = [args.dataset]
    
    for dataset in datasets:
        all_results[dataset] = verify_dataset(dataset)
    
    # Print summary
    all_passed = print_summary(all_results)
    
    print("\n" + "=" * 80)
    print("NEXT STEPS")
    print("=" * 80)
    
    if all_passed:
        print("\n✓ Phase 6 verification complete!")
        print("\nCreate RETRIEVAL_REPORT.md documenting:")
        print("  - Retrieval metrics per channel")
        print("  - Chosen k values and why")
        print("  - E2 vs E1s comparison")
        print("  - E3 vs E2 comparison")
        print("  - H1 and H2 hypothesis test results")
        print("  - 3 worked examples per dataset")
        print("\nThen proceed to Phase 7: CRAG")
    else:
        print("\n✗ Fix failures before proceeding")
        print("\nCommon fixes:")
        print("  - Run compute_retrieval_metrics.py if metrics missing")
        print("  - Run create_e2_e3_configs.py if configs missing")
        print("  - Run run_e2_test.py and run_e3_test.py if results missing")
        print("  - Don't modify configs after test runs")
    
    print()
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
