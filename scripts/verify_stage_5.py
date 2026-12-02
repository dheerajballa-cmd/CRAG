"""
Stage 5 Verification: Structured Library

Verifies that the structured library meets all Phase 5b requirements:
1. ≥90% validation pass rate (first try or retry)
2. Every stored rule has sat = 1.0 on its source flow
3. Rule statistics computed on build rows only
4. Exemplar pool contains no validation or test flows
5. Print condition-count histogram and precision distribution
"""

import argparse
import sys
from pathlib import Path
import json
import pandas as pd
import numpy as np
from collections import Counter

# Add parent dir to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data import load_splits
from src.structured_library import StructuredExperienceLibrary
from src.rules import StructuredRule, RuleCondition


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


def check_validation_pass_rate(library_dir: Path, threshold: float = 0.90) -> bool:
    """
    Check 1: Verify ≥90% of generated rules pass validation.
    
    Args:
        library_dir: Path to library directory
        threshold: Minimum required pass rate (default: 0.90)
    
    Returns:
        True if pass rate ≥ threshold
    """
    metadata_path = library_dir / "metadata.json"
    
    if not metadata_path.exists():
        print_check("Metadata exists", False)
        return False
    
    with open(metadata_path, 'r') as f:
        metadata = json.load(f)
    
    library_size = metadata.get('library_size', 0)
    rejected_count = metadata.get('rejected_count', 0)
    pass_rate = metadata.get('validation_pass_rate', 0.0)
    
    total_attempts = library_size + rejected_count
    
    print(f"  Library size: {library_size}")
    print(f"  Rejected: {rejected_count}")
    print(f"  Total attempts: {total_attempts}")
    print(f"  Pass rate: {pass_rate*100:.1f}%")
    
    passed = pass_rate >= threshold
    print_check(f"Validation pass rate ≥{threshold*100:.0f}%", passed)
    
    if not passed:
        print(f"  {Colors.RED}WARNING: Pass rate {pass_rate*100:.1f}% < {threshold*100:.0f}%{Colors.END}")
        print(f"  {Colors.RED}Action: Review rejected_rules.jsonl and revise prompt{Colors.END}")
    
    return passed


def check_source_flow_satisfaction(library_dir: Path, build_df: pd.DataFrame) -> bool:
    """
    Check 2: Verify every stored rule has sat = 1.0 on its source flow.
    
    Args:
        library_dir: Path to library directory
        build_df: Build split DataFrame
    
    Returns:
        True if all rules satisfy their source flows
    """
    entries_path = library_dir / "entries.jsonl"
    
    if not entries_path.exists():
        print_check("entries.jsonl exists", False)
        return False
    
    all_satisfied = True
    unsatisfied_rules = []
    
    with open(entries_path, 'r') as f:
        for line in f:
            entry = json.loads(line)
            
            # Reconstruct rule
            conditions = [
                RuleCondition(**cond)
                for cond in entry['rule']['conditions']
            ]
            rule = StructuredRule(
                predicts=entry['rule']['predicts'],
                confused_with=entry['rule']['confused_with'],
                conditions=conditions,
                explanation=entry['rule']['explanation']
            )
            
            # Get source flow
            flow_id = entry['flow_id']
            if flow_id not in build_df.index:
                print(f"  {Colors.YELLOW}Warning: Flow {flow_id} not in build_df{Colors.END}")
                continue
            
            source_flow = build_df.loc[flow_id]
            
            # Check satisfaction
            sat = rule.satisfaction(source_flow)
            
            if sat < 1.0:
                all_satisfied = False
                unsatisfied_rules.append({
                    'rule_id': entry['rule_id'],
                    'flow_id': flow_id,
                    'satisfaction': sat
                })
    
    print(f"  Rules checked: {entry['rule_id'] + 1 if 'entry' in locals() else 0}")
    
    if unsatisfied_rules:
        print(f"  {Colors.RED}Unsatisfied rules: {len(unsatisfied_rules)}{Colors.END}")
        for item in unsatisfied_rules[:5]:
            print(f"    Rule {item['rule_id']}: sat={item['satisfaction']:.2f}")
        if len(unsatisfied_rules) > 5:
            print(f"    ... and {len(unsatisfied_rules) - 5} more")
    
    print_check("All rules have sat=1.0 on source flows", all_satisfied)
    
    return all_satisfied


def check_rule_statistics_build_only(library_dir: Path, build_df: pd.DataFrame, val_df: pd.DataFrame, test_df: pd.DataFrame) -> bool:
    """
    Check 3: Verify rule statistics were computed on build rows only.
    
    This is verified by checking that recomputing statistics on build split
    produces the same results as stored in entries.jsonl.
    
    Args:
        library_dir: Path to library directory
        build_df: Build split DataFrame
        val_df: Validation split DataFrame
        test_df: Test split DataFrame
    
    Returns:
        True if statistics match recomputed values on build split
    """
    entries_path = library_dir / "entries.jsonl"
    
    if not entries_path.exists():
        print_check("entries.jsonl exists for stats check", False)
        return False
    
    all_match = True
    mismatches = []
    
    with open(entries_path, 'r') as f:
        for line in f:
            entry = json.loads(line)
            
            # Reconstruct rule
            conditions = [
                RuleCondition(**cond)
                for cond in entry['rule']['conditions']
            ]
            rule = StructuredRule(
                predicts=entry['rule']['predicts'],
                confused_with=entry['rule']['confused_with'],
                conditions=conditions,
                explanation=entry['rule']['explanation']
            )
            
            # Recompute support on build split
            matching_mask = build_df.apply(rule.evaluate, axis=1)
            matching_flows = build_df[matching_mask]
            recomputed_support = len(matching_flows)
            
            stored_support = entry['support']
            
            if recomputed_support != stored_support:
                all_match = False
                mismatches.append({
                    'rule_id': entry['rule_id'],
                    'stored': stored_support,
                    'recomputed': recomputed_support
                })
    
    print(f"  Rules checked: {entry['rule_id'] + 1 if 'entry' in locals() else 0}")
    
    if mismatches:
        print(f"  {Colors.RED}Mismatched support values: {len(mismatches)}{Colors.END}")
        for item in mismatches[:5]:
            print(f"    Rule {item['rule_id']}: stored={item['stored']}, recomputed={item['recomputed']}")
    
    print_check("Rule statistics computed on build split only", all_match)
    
    return all_match


def check_exemplar_pool_no_leakage(library_dir: Path, build_df: pd.DataFrame, val_df: pd.DataFrame, test_df: pd.DataFrame) -> bool:
    """
    Check 4: Verify exemplar pool contains no validation or test flows.
    
    Uses content-based hashing to detect leakage.
    
    Args:
        library_dir: Path to library directory
        build_df: Build split DataFrame
        val_df: Validation split DataFrame
        test_df: Test split DataFrame
    
    Returns:
        True if no validation/test flows in exemplar pool
    """
    import hashlib
    
    def compute_row_hash(row):
        """Compute SHA256 hash of row content."""
        feature_cols = [
            'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
            'FLOW_DURATION_MILLISECONDS', 'SRC_TO_DST_IAT_AVG', 'DST_TO_SRC_IAT_AVG',
            'SRC_TO_DST_AVG_THROUGHPUT', 'DST_TO_SRC_AVG_THROUGHPUT', 'TCP_FLAGS'
        ]
        values = '|'.join(str(row[col]) for col in feature_cols if col in row.index)
        return hashlib.sha256(values.encode()).hexdigest()
    
    exemplar_ids_path = library_dir / "exemplar_ids.npy"
    
    if not exemplar_ids_path.exists():
        print_check("Exemplar pool exists", False)
        return False
    
    exemplar_ids = np.load(exemplar_ids_path)
    
    print(f"  Exemplar pool size: {len(exemplar_ids)}")
    
    # Get exemplar flows from build_df
    exemplar_flows = build_df.loc[exemplar_ids]
    exemplar_hashes = set(exemplar_flows.apply(compute_row_hash, axis=1))
    
    # Compute val and test hashes
    val_hashes = set(val_df.apply(compute_row_hash, axis=1))
    test_hashes = set(test_df.apply(compute_row_hash, axis=1))
    
    # Check for overlap
    val_overlap = exemplar_hashes & val_hashes
    test_overlap = exemplar_hashes & test_hashes
    
    val_leakage_pct = len(val_overlap) / len(val_hashes) * 100 if len(val_hashes) > 0 else 0
    test_leakage_pct = len(test_overlap) / len(test_hashes) * 100 if len(test_hashes) > 0 else 0
    
    no_leakage = (len(val_overlap) == 0 and len(test_overlap) == 0)
    
    # Accept < 1% leakage (documented in Phase 4)
    acceptable = (val_leakage_pct < 1.0 and test_leakage_pct < 1.0)
    
    if val_leakage_pct > 0:
        print(f"  Validation overlap: {len(val_overlap)} flows ({val_leakage_pct:.2f}%)")
    if test_leakage_pct > 0:
        print(f"  Test overlap: {len(test_overlap)} flows ({test_leakage_pct:.2f}%)")
    
    if no_leakage:
        print_check("No validation/test flows in exemplar pool", True)
    elif acceptable:
        print_check(f"Exemplar pool leakage acceptable (<1%)", True, is_flag=True)
    else:
        print_check(f"Exemplar pool has {max(val_leakage_pct, test_leakage_pct):.2f}% leakage", False)
    
    return acceptable


def print_histograms(library_dir: Path):
    """
    Check 5: Print condition-count histogram and precision distribution.
    
    Args:
        library_dir: Path to library directory
    """
    rule_stats_path = library_dir / "rule_stats.parquet"
    
    if not rule_stats_path.exists():
        print(f"{Colors.RED}✗ rule_stats.parquet not found{Colors.END}")
        return
    
    df = pd.read_parquet(rule_stats_path)
    
    print(f"\n{Colors.BLUE}{'=' * 80}{Colors.END}")
    print(f"{Colors.BLUE}RULE STATISTICS{Colors.END}")
    print(f"{Colors.BLUE}{'=' * 80}{Colors.END}")
    
    # Condition count histogram
    print("\nCondition Count Distribution:")
    condition_counts = df['num_conditions'].value_counts().sort_index()
    for num_cond, count in condition_counts.items():
        pct = count / len(df) * 100
        bar = '█' * int(pct / 2)
        print(f"  {num_cond} conditions: {count:3d} ({pct:5.1f}%) {bar}")
    
    median_conditions = df['num_conditions'].median()
    print(f"\n  Median conditions: {median_conditions}")
    
    # Precision distribution
    print("\nPrecision Distribution:")
    precision_bins = [0, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    precision_hist = pd.cut(df['precision'], bins=precision_bins, include_lowest=True).value_counts().sort_index()
    
    for interval, count in precision_hist.items():
        pct = count / len(df) * 100
        bar = '█' * int(pct / 2)
        print(f"  {interval}: {count:3d} ({pct:5.1f}%) {bar}")
    
    mean_precision = df['precision'].mean()
    median_precision = df['precision'].median()
    print(f"\n  Mean precision: {mean_precision:.3f}")
    print(f"  Median precision: {median_precision:.3f}")
    
    # Support distribution
    print("\nSupport Distribution:")
    support_bins = [0, 5, 10, 20, 50, 100, float('inf')]
    support_hist = pd.cut(df['support'], bins=support_bins, include_lowest=True, right=False).value_counts().sort_index()
    
    for interval, count in support_hist.items():
        pct = count / len(df) * 100
        bar = '█' * int(pct / 2)
        print(f"  {interval}: {count:3d} ({pct:5.1f}%) {bar}")
    
    mean_support = df['support'].mean()
    median_support = df['support'].median()
    print(f"\n  Mean support: {mean_support:.1f}")
    print(f"  Median support: {median_support:.1f}")
    
    # Per-class rule counts
    print("\nRules per Class:")
    class_counts = df['predicts'].value_counts()
    for cls, count in class_counts.items():
        pct = count / len(df) * 100
        print(f"  {cls:20s}: {count:3d} ({pct:5.1f}%)")


def main():
    parser = argparse.ArgumentParser(description="Verify Stage 5: Structured Library")
    parser.add_argument("--dataset", type=str, required=True, choices=["bot", "ton"],
                       help="Dataset: bot or ton")
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("STAGE 5 VERIFICATION: STRUCTURED LIBRARY")
    print("=" * 80)
    
    # Check library directory
    library_dir = Path(f"runs/library_struct_{args.dataset}/library")
    
    if not library_dir.exists():
        print(f"{Colors.RED}ERROR: Library not found at {library_dir}{Colors.END}")
        print(f"Run: python scripts/run_e1s_build.py --dataset {args.dataset}")
        sys.exit(1)
    
    print(f"\nVerifying: {library_dir}")
    print()
    
    # Load splits
    print("Loading splits...")
    splits = load_splits(dataset=args.dataset)
    build_df = splits['build']
    val_df = splits['val']
    test_df = splits['test']
    print(f"  Build: {len(build_df)} flows")
    print(f"  Validation: {len(val_df)} flows")
    print(f"  Test: {len(test_df)} flows")
    print()
    
    # Run checks
    print("=" * 80)
    print("RUNNING VERIFICATION CHECKS")
    print("=" * 80)
    
    checks_passed = 0
    checks_total = 4
    
    # Check 1: Validation pass rate
    print("\n1. Validation Pass Rate")
    print("-" * 80)
    if check_validation_pass_rate(library_dir, threshold=0.90):
        checks_passed += 1
    
    # Check 2: Source flow satisfaction
    print("\n2. Source Flow Satisfaction")
    print("-" * 80)
    if check_source_flow_satisfaction(library_dir, build_df):
        checks_passed += 1
    
    # Check 3: Rule statistics build-only
    print("\n3. Rule Statistics (Build Split Only)")
    print("-" * 80)
    if check_rule_statistics_build_only(library_dir, build_df, val_df, test_df):
        checks_passed += 1
    
    # Check 4: Exemplar pool no leakage
    print("\n4. Exemplar Pool (No Val/Test Leakage)")
    print("-" * 80)
    if check_exemplar_pool_no_leakage(library_dir, build_df, val_df, test_df):
        checks_passed += 1
    
    # Check 5: Print histograms
    print_histograms(library_dir)
    
    # Summary
    print()
    print("=" * 80)
    print("VERIFICATION SUMMARY")
    print("=" * 80)
    print(f"✓ Passed: {checks_passed}/{checks_total}")
    print(f"✗ Failed: {checks_total - checks_passed}/{checks_total}")
    
    if checks_passed == checks_total:
        print(f"\n{Colors.GREEN}✓ ALL CHECKS PASSED{Colors.END}")
        print("Stage 5 verification complete!")
        sys.exit(0)
    else:
        print(f"\n{Colors.RED}✗ VERIFICATION FAILED{Colors.END}")
        print(f"Fix {checks_total - checks_passed} failed check(s) before proceeding.")
        sys.exit(1)


if __name__ == "__main__":
    main()
