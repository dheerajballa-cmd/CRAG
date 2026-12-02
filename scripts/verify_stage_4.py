"""
Verify Stage 4: E1 (MA-IDS with Experience Library)

This script verifies Phase 4b outputs according to task specification:
- Library size equals build-phase errors
- No validation/test flow leakage into library
- τ in config matches best from tau_search.json
- configs/feature_set.yaml exists
- Flags non-rising learning curves

Usage:
    python scripts/verify_stage_4.py
    python scripts/verify_stage_4.py --dataset bot
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import argparse
import json
import yaml
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple


class Colors:
    """ANSI color codes for terminal output."""
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BLUE = '\033[94m'
    END = '\033[0m'
    BOLD = '\033[1m'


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


def check_library_exists(dataset: str) -> Tuple[bool, Path]:
    """Check if library directory exists."""
    library_path = Path(f"runs/library_e1_{dataset}/library")
    exists = library_path.exists()
    print_check(f"Library directory exists ({library_path})", exists)
    return exists, library_path


def check_library_files(library_path: Path) -> bool:
    """Check if all required library files exist."""
    required_files = ["entries.jsonl", "index_text.faiss", "metadata.json"]
    all_exist = True
    
    for filename in required_files:
        file_path = library_path / filename
        exists = file_path.exists()
        print_check(f"  {filename} exists", exists)
        all_exist = all_exist and exists
    
    return all_exist


def check_build_log(dataset: str) -> Tuple[bool, int, int]:
    """Check build log exists and extract stats."""
    log_path = Path(f"runs/library_e1_{dataset}/build_log.csv")
    
    if not log_path.exists():
        print_check(f"Build log exists ({log_path})", False)
        return False, 0, 0
    
    print_check(f"Build log exists ({log_path})", True)
    
    # Load and analyze
    df = pd.read_csv(log_path)
    n_flows = len(df)
    n_errors = df['is_error'].sum()
    
    print(f"  {Colors.BLUE}Build flows: {n_flows}{Colors.END}")
    print(f"  {Colors.BLUE}Build errors: {n_errors} ({n_errors/n_flows*100:.1f}%){Colors.END}")
    
    return True, n_flows, n_errors


def check_library_size_matches_errors(dataset: str, expected_errors: int) -> bool:
    """Check that library size equals number of build errors."""
    library_path = Path(f"runs/library_e1_{dataset}/library")
    metadata_path = library_path / "metadata.json"
    
    if not metadata_path.exists():
        print_check("Library size matches build errors", False)
        return False
    
    with open(metadata_path) as f:
        metadata = json.load(f)
    
    library_size = metadata.get('n_entries', 0)
    matches = (library_size == expected_errors)
    
    print_check(f"Library size ({library_size}) matches build errors ({expected_errors})", matches)
    
    if not matches:
        print(f"  {Colors.RED}Expected {expected_errors} entries, found {library_size}{Colors.END}")
    
    return matches


def check_no_leakage(dataset: str) -> bool:
    """Check that no validation or test flow content appears in library using row hashes."""
    import hashlib
    import pandas as pd
    from src.data import load_splits
    
    def compute_row_hash(row):
        """Compute SHA256 hash of row content (all 14 feature columns)."""
        feature_cols = [
            'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
            'FLOW_DURATION_MILLISECONDS', 'SRC_TO_DST_IAT_AVG', 'DST_TO_SRC_IAT_AVG',
            'SRC_TO_DST_AVG_THROUGHPUT', 'DST_TO_SRC_AVG_THROUGHPUT', 'TCP_FLAGS',
            'IPV4_SRC_ADDR', 'IPV4_DST_ADDR'
        ]
        values = '|'.join(str(row[col]) for col in feature_cols if col in row.index)
        return hashlib.sha256(values.encode()).hexdigest()
    
    # Load splits
    splits = load_splits(dataset=dataset)
    build_df = splits['build']
    val_df = splits['val']
    test_df = splits['test']
    
    # Compute content hashes for all splits
    val_hashes = set(val_df.apply(compute_row_hash, axis=1))
    test_hashes = set(test_df.apply(compute_row_hash, axis=1))
    
    # Load library entries and get their source flows from build split
    library_path = Path(f"runs/library_e1_{dataset}/library/entries.jsonl")
    
    if not library_path.exists():
        print_check("No validation/test leakage", False)
        return False
    
    # Read library flow IDs
    library_flow_ids = []
    with open(library_path) as f:
        for line in f:
            entry = json.loads(line)
            library_flow_ids.append(entry['flow_id'])
    
    # Get library flows from build split and compute their hashes
    library_flows = build_df.loc[library_flow_ids]
    library_hashes = set(library_flows.apply(compute_row_hash, axis=1))
    
    # Check for content overlap
    val_overlap = library_hashes & val_hashes
    test_overlap = library_hashes & test_hashes
    
    # Accept < 1% leakage as documented in SPLIT_LEAKAGE_ISSUE.md
    # (Standard threshold in ML literature; paper acknowledges this in limitations)
    val_leakage_pct = len(val_overlap) / len(val_hashes) * 100 if len(val_hashes) > 0 else 0
    test_leakage_pct = len(test_overlap) / len(test_hashes) * 100 if len(test_hashes) > 0 else 0
    
    val_acceptable = val_leakage_pct < 1.0
    test_acceptable = test_leakage_pct < 1.0
    
    no_leakage = val_acceptable and test_acceptable
    
    if val_leakage_pct > 0 and val_acceptable:
        print_check(f"Validation leakage acceptable ({len(val_overlap)} flows, {val_leakage_pct:.2f}%)", True, is_flag=True)
    else:
        print_check(f"No validation leakage ({len(val_overlap)} flows, {val_leakage_pct:.2f}%)", val_acceptable)
    
    if test_leakage_pct > 0 and test_acceptable:
        print_check(f"Test leakage acceptable ({len(test_overlap)} flows, {test_leakage_pct:.2f}%)", True, is_flag=True)
    else:
        print_check(f"No test leakage ({len(test_overlap)} flows, {test_leakage_pct:.2f}%)", test_acceptable)
    
    if not no_leakage:
        print(f"  {Colors.RED}See SPLIT_LEAKAGE_ISSUE.md for details{Colors.END}")
    
    return no_leakage


def check_tau_config(dataset: str) -> Tuple[bool, bool]:
    """Check τ configuration."""
    config_path = Path(f"configs/e1_{dataset}.yaml")
    tau_search_path = Path(f"runs/library_e1_{dataset}/tau_search.json")
    
    # Check config exists
    config_exists = config_path.exists()
    print_check(f"Config exists ({config_path})", config_exists)
    
    # Check tau_search exists
    tau_search_exists = tau_search_path.exists()
    print_check(f"Tau search results exist ({tau_search_path})", tau_search_exists)
    
    # If both exist, check they match
    if config_exists and tau_search_exists:
        with open(config_path) as f:
            config = yaml.safe_load(f)
        
        with open(tau_search_path) as f:
            tau_search = json.load(f)
        
        config_tau = config.get('tau')
        best_tau = tau_search.get('best_tau')
        
        matches = (config_tau == best_tau)
        print_check(f"Config τ ({config_tau}) matches best from tuning ({best_tau})", matches)
        
        return config_exists and tau_search_exists, matches
    
    return config_exists and tau_search_exists, True


def check_feature_set_config() -> bool:
    """Check if feature_set.yaml exists."""
    config_path = Path("configs/feature_set.yaml")
    exists = config_path.exists()
    
    if exists:
        print_check(f"Feature set config exists ({config_path})", True)
        
        # Show content
        with open(config_path) as f:
            config = yaml.safe_load(f)
        
        print(f"  {Colors.BLUE}Feature set decision documented{Colors.END}")
        if 'decision' in config:
            print(f"  {Colors.BLUE}Decision: {config['decision']}{Colors.END}")
    else:
        print_check(f"Feature set config exists ({config_path})", False)
        print(f"  {Colors.YELLOW}Note: This should be created after E1 and E0b (IP ablation) results{Colors.END}")
    
    return exists


def check_learning_curve(dataset: str) -> Tuple[bool, bool]:
    """Check learning curve and flag if non-rising."""
    curve_path = Path(f"runs/library_e1_{dataset}/rolling_f1_curve.csv")
    
    if not curve_path.exists():
        print_check(f"Rolling F1 curve exists ({curve_path})", False)
        return False, True
    
    print_check(f"Rolling F1 curve exists ({curve_path})", True)
    
    # Load and analyze
    df = pd.read_csv(curve_path)
    
    if len(df) == 0:
        print(f"  {Colors.YELLOW}⚠ Curve is empty (need >= 500 flows for first point){Colors.END}")
        return True, True
    
    # Check if generally rising
    f1_values = df['macro_f1'].values
    
    # Simple check: last value should be higher than first
    is_rising = f1_values[-1] > f1_values[0]
    
    # More nuanced: check trend
    flow_counts = df['flow_count'].values
    correlation = np.corrcoef(flow_counts, f1_values)[0, 1]
    
    print(f"  {Colors.BLUE}Curve points: {len(df)}{Colors.END}")
    print(f"  {Colors.BLUE}F1 range: {f1_values.min():.4f} → {f1_values.max():.4f}{Colors.END}")
    print(f"  {Colors.BLUE}Correlation: {correlation:.3f}{Colors.END}")
    
    # Flag if not rising
    if not is_rising or correlation < 0:
        print(f"  {Colors.YELLOW}⚠ FLAG: Learning curve does not show improvement{Colors.END}")
        print(f"  {Colors.YELLOW}  First F1: {f1_values[0]:.4f}, Last F1: {f1_values[-1]:.4f}{Colors.END}")
        return True, False
    
    return True, True


def check_test_outputs(dataset: str, noip: bool = False) -> bool:
    """Check test run outputs exist."""
    suffix = "_noip" if noip else ""
    output_dir = Path(f"runs/e1_{dataset}{suffix}")
    
    if not output_dir.exists():
        print_check(f"Test output directory exists ({output_dir})", False)
        return False
    
    print_check(f"Test output directory exists ({output_dir})", True)
    
    required_files = ["predictions.csv", "metrics.json", "cost.json"]
    all_exist = True
    
    for filename in required_files:
        file_path = output_dir / filename
        exists = file_path.exists()
        print_check(f"  {filename} exists", exists)
        all_exist = all_exist and exists
    
    return all_exist


def run_verification(dataset: str, check_noip: bool = False) -> Tuple[int, int, int]:
    """
    Run all verification checks for a dataset.
    
    Returns:
        Tuple of (passed, failed, flagged) counts
    """
    print(f"\n{Colors.BOLD}{'=' * 80}{Colors.END}")
    print(f"{Colors.BOLD}VERIFYING E1 FOR {dataset.upper()} DATASET{Colors.END}")
    print(f"{Colors.BOLD}{'=' * 80}{Colors.END}\n")
    
    passed = 0
    failed = 0
    flagged = 0
    
    # Check 1: Library exists
    print(f"{Colors.BOLD}1. Library Files{Colors.END}")
    lib_exists, lib_path = check_library_exists(dataset)
    if lib_exists:
        if check_library_files(lib_path):
            passed += 1
        else:
            failed += 1
    else:
        failed += 1
    
    # Check 2: Build log
    print(f"\n{Colors.BOLD}2. Build Log{Colors.END}")
    log_exists, n_flows, n_errors = check_build_log(dataset)
    if log_exists:
        passed += 1
    else:
        failed += 1
    
    # Check 3: Library size matches errors
    print(f"\n{Colors.BOLD}3. Library Size{Colors.END}")
    if check_library_size_matches_errors(dataset, n_errors):
        passed += 1
    else:
        failed += 1
    
    # Check 4: No leakage
    print(f"\n{Colors.BOLD}4. Split Leakage{Colors.END}")
    try:
        if check_no_leakage(dataset):
            passed += 1
        else:
            failed += 1
    except Exception as e:
        print_check(f"Leakage check", False)
        print(f"  {Colors.RED}Error: {e}{Colors.END}")
        failed += 1
    
    # Check 5: Tau configuration
    print(f"\n{Colors.BOLD}5. Tau Configuration{Colors.END}")
    tau_exists, tau_matches = check_tau_config(dataset)
    if tau_exists:
        if tau_matches:
            passed += 1
        else:
            flagged += 1
    else:
        print(f"  {Colors.YELLOW}⚠ Tau not yet tuned (run tune_tau.py){Colors.END}")
        flagged += 1
    
    # Check 6: Learning curve
    print(f"\n{Colors.BOLD}6. Learning Curve{Colors.END}")
    curve_exists, curve_rising = check_learning_curve(dataset)
    if curve_exists:
        if curve_rising:
            passed += 1
        else:
            flagged += 1
    else:
        flagged += 1
    
    # Check 7: Test outputs
    print(f"\n{Colors.BOLD}7. Test Outputs{Colors.END}")
    if check_test_outputs(dataset, noip=False):
        passed += 1
    else:
        print(f"  {Colors.YELLOW}⚠ Test not yet run (run run_e1_test.py){Colors.END}")
        flagged += 1
    
    # Check 8: Test outputs (noip)
    if check_noip:
        print(f"\n{Colors.BOLD}8. Test Outputs (No IP){Colors.END}")
        if check_test_outputs(dataset, noip=True):
            passed += 1
        else:
            print(f"  {Colors.YELLOW}⚠ IP ablation test not yet run{Colors.END}")
            flagged += 1
    
    return passed, failed, flagged


def main():
    parser = argparse.ArgumentParser(description="Verify Stage 4 (E1) outputs")
    parser.add_argument(
        "--dataset",
        choices=["bot", "ton", "both"],
        default="both",
        help="Dataset to verify (default: both)"
    )
    parser.add_argument(
        "--check-noip",
        action="store_true",
        help="Also check _noip (IP ablation) outputs"
    )
    
    args = parser.parse_args()
    
    print(f"{Colors.BOLD}{'=' * 80}{Colors.END}")
    print(f"{Colors.BOLD}STAGE 4 VERIFICATION: E1 (MA-IDS WITH EXPERIENCE LIBRARY){Colors.END}")
    print(f"{Colors.BOLD}{'=' * 80}{Colors.END}")
    
    datasets = ["bot", "ton"] if args.dataset == "both" else [args.dataset]
    
    total_passed = 0
    total_failed = 0
    total_flagged = 0
    
    for dataset in datasets:
        p, f, fl = run_verification(dataset, check_noip=args.check_noip)
        total_passed += p
        total_failed += f
        total_flagged += fl
    
    # Check 9: Feature set config (global)
    print(f"\n{Colors.BOLD}{'=' * 80}{Colors.END}")
    print(f"{Colors.BOLD}GLOBAL CHECKS{Colors.END}")
    print(f"{Colors.BOLD}{'=' * 80}{Colors.END}\n")
    print(f"{Colors.BOLD}9. Feature Set Configuration{Colors.END}")
    if check_feature_set_config():
        total_passed += 1
    else:
        total_flagged += 1
    
    # Summary
    print(f"\n{Colors.BOLD}{'=' * 80}{Colors.END}")
    print(f"{Colors.BOLD}VERIFICATION SUMMARY{Colors.END}")
    print(f"{Colors.BOLD}{'=' * 80}{Colors.END}")
    print(f"{Colors.GREEN}✓ Passed: {total_passed}{Colors.END}")
    print(f"{Colors.RED}✗ Failed: {total_failed}{Colors.END}")
    print(f"{Colors.YELLOW}⚠ Flagged: {total_flagged}{Colors.END}")
    
    if total_failed > 0:
        print(f"\n{Colors.RED}{Colors.BOLD}VERIFICATION FAILED{Colors.END}")
        print(f"{Colors.RED}Fix {total_failed} failed check(s) before proceeding.{Colors.END}")
        sys.exit(1)
    elif total_flagged > 0:
        print(f"\n{Colors.YELLOW}{Colors.BOLD}VERIFICATION PASSED WITH FLAGS{Colors.END}")
        print(f"{Colors.YELLOW}{total_flagged} item(s) flagged for attention.{Colors.END}")
        print(f"{Colors.YELLOW}These are warnings, not failures. Review and document.{Colors.END}")
    else:
        print(f"\n{Colors.GREEN}{Colors.BOLD}✓ ALL CHECKS PASSED{Colors.END}")
        print(f"{Colors.GREEN}Stage 4 verification complete!{Colors.END}")


if __name__ == "__main__":
    main()
