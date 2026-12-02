"""
Grader Module for CRAG (Corrective RAG)

Implements the retrieval evaluator that grades retrieved rules and decides
whether to keep, correct, or drop them based on condition satisfaction.

Key components:
1. sat(rule, flow): Compute satisfaction score (share of conditions met)
2. grade(rules, flow, prec, hi, lo): Grade rules and return verdict
3. Verdict types: Correct, Ambiguous, Incorrect
4. Context builder for each verdict type
"""

from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
import pandas as pd
import numpy as np

from src.rules import StructuredRule, RuleCondition


@dataclass
class GraderResult:
    """Result of grading retrieved rules."""
    verdict: str  # "Correct", "Ambiguous", or "Incorrect"
    kept_rules: List[Dict]  # Rules to show to LLM
    dropped_rules: List[Dict]  # Rules filtered out
    verdict_reason: str  # Explanation of verdict
    statistics: Dict  # Sat/prec per rule, agreement, etc.


def sat(rule: StructuredRule, flow: Dict) -> float:
    """
    Compute satisfaction score: share of conditions that are met.
    
    Uses raw-unit values from the flow dictionary.
    
    Args:
        rule: Structured rule to evaluate
        flow: Flow dictionary with raw feature values
    
    Returns:
        Satisfaction score in [0.0, 1.0]
        1.0 = all conditions met
        0.0 = no conditions met
    
    Example:
        rule = StructuredRule(
            conditions=[
                RuleCondition(feature="L4_DST_PORT", operator="==", value=80),
                RuleCondition(feature="IN_BYTES", operator=">", value=1000)
            ],
            ...
        )
        flow = {"L4_DST_PORT": 80, "IN_BYTES": 500, ...}
        sat(rule, flow) = 0.5  # 1 of 2 conditions met
    """
    if not rule.conditions:
        return 1.0  # Vacuously satisfied
    
    met_count = 0
    
    for condition in rule.conditions:
        feature = condition.feature
        operator = condition.operator
        threshold = condition.value
        
        # Get flow value (raw units)
        if feature not in flow:
            # Missing feature treated as not met
            continue
        
        flow_value = flow[feature]
        
        # Evaluate condition
        if operator == "<":
            met = flow_value < threshold
        elif operator == "<=":
            met = flow_value <= threshold
        elif operator == ">":
            met = flow_value > threshold
        elif operator == ">=":
            met = flow_value >= threshold
        elif operator == "==":
            met = flow_value == threshold
        elif operator == "!=":
            met = flow_value != threshold
        else:
            # Unknown operator treated as not met
            met = False
        
        if met:
            met_count += 1
    
    return met_count / len(rule.conditions)


def grade(
    rules: List[StructuredRule],
    flow: Dict,
    rule_ids: List[str],  # Corresponding IDs for each rule
    rule_stats: Dict[str, Dict],  # rule_id -> {support, precision}
    hi: float = 0.8,
    lo: float = 0.5,
    support_threshold: int = 5
) -> GraderResult:
    """
    Grade retrieved rules and return verdict.
    
    Grading logic:
    1. Compute sat(rule, flow) for each rule
    2. Keep rules with sat ≥ lo AND precision ≥ hi
    3. Compute verdict:
       - Correct: at least one kept rule predicts the true class, all agree
       - Ambiguous: kept rules disagree OR partial satisfaction
       - Incorrect: no kept rules, or none predict true class
    
    Note: This function does NOT know the true label. It grades based on
    whether kept rules agree (Correct), disagree (Ambiguous), or fail (Incorrect).
    
    Args:
        rules: Retrieved rules to grade
        flow: Flow dictionary
        rule_ids: List of rule IDs corresponding to rules
        rule_stats: Statistics per rule (support, precision)
        hi: High threshold for precision (default: 0.8)
        lo: float = 0.5,
        support_threshold: Support below this → precision = 0.5
    
    Returns:
        GraderResult with verdict and kept rules
    """
    # Compute sat and prec for each rule
    rule_scores = []
    
    for rule, rule_id in zip(rules, rule_ids):
        sat_score = sat(rule, flow)
        
        # Get precision from stats
        stats = rule_stats.get(rule_id, {})
        support = stats.get('support', 0)
        precision = stats.get('precision', 0.5)
        
        # Apply support threshold
        if support < support_threshold:
            precision = 0.5
        
        rule_scores.append({
            'rule': rule,
            'rule_id': rule_id,
            'sat': sat_score,
            'precision': precision,
            'support': support,
            'predicts': rule.predicts
        })
    
    # Filter: keep rules with sat ≥ lo
    passing_rules = [r for r in rule_scores if r['sat'] >= lo]
    failing_rules = [r for r in rule_scores if r['sat'] < lo]
    
    # Further filter: precision ≥ hi
    kept_rules = [r for r in passing_rules if r['precision'] >= hi]
    low_prec_rules = [r for r in passing_rules if r['precision'] < hi]
    
    # Combine low-precision and failing rules as dropped
    dropped_rules = low_prec_rules + failing_rules
    
    # Determine verdict
    if not kept_rules:
        # No rules pass both thresholds
        verdict = "Incorrect"
        reason = "No rules met both satisfaction and precision thresholds"
    else:
        # Check agreement among kept rules
        predicted_classes = set(r['predicts'] for r in kept_rules)
        
        if len(predicted_classes) == 1:
            # All kept rules agree
            verdict = "Correct"
            reason = f"All {len(kept_rules)} kept rules predict {predicted_classes.pop()}"
        else:
            # Kept rules disagree
            verdict = "Ambiguous"
            class_counts = {}
            for r in kept_rules:
                cls = r['predicts']
                class_counts[cls] = class_counts.get(cls, 0) + 1
            reason = f"Kept rules disagree: {class_counts}"
    
    # Compute statistics
    statistics = {
        'num_retrieved': len(rules),
        'num_kept': len(kept_rules),
        'num_dropped': len(dropped_rules),
        'sat_scores': [r['sat'] for r in rule_scores],
        'precision_scores': [r['precision'] for r in rule_scores],
        'kept_predictions': [r['predicts'] for r in kept_rules] if kept_rules else []
    }
    
    return GraderResult(
        verdict=verdict,
        kept_rules=kept_rules,
        dropped_rules=dropped_rules,
        verdict_reason=reason,
        statistics=statistics
    )


def compute_neighbour_agreement(
    flow: Dict,
    exemplar_pool_index,  # FAISS index
    exemplar_labels: np.ndarray,
    scaler,
    k: int = 10
) -> Dict[str, float]:
    """
    Compute neighbour agreement: share of k nearest exemplars with majority label.
    
    Args:
        flow: Flow dictionary
        exemplar_pool_index: FAISS index of exemplar pool
        exemplar_labels: Labels of exemplar pool flows
        scaler: Feature scaler
        k: Number of neighbours (default: 10)
    
    Returns:
        Dict with:
        - majority_label: Most common label among neighbours
        - agreement: Share of neighbours with majority label
        - label_counts: Count per label
    """
    from src.features import to_vector
    
    # Convert flow to vector
    flow_vec = to_vector(flow, scaler)
    flow_vec = flow_vec.reshape(1, -1).astype('float32')
    
    # Search k nearest neighbours
    distances, indices = exemplar_pool_index.search(flow_vec, k)
    
    # Get labels of neighbours
    neighbour_labels = exemplar_labels[indices[0]]
    
    # Count labels
    label_counts = {}
    for label in neighbour_labels:
        label_counts[label] = label_counts.get(label, 0) + 1
    
    # Find majority
    majority_label = max(label_counts, key=label_counts.get)
    agreement = label_counts[majority_label] / k
    
    return {
        'majority_label': majority_label,
        'agreement': agreement,
        'label_counts': label_counts,
        'k': k
    }


def build_context_for_verdict(
    verdict: str,
    kept_rules: List[Dict],
    flow: Dict,
    exemplar_pool_index=None,
    exemplar_labels: Optional[np.ndarray] = None,
    scaler=None,
    max_rules: int = 3,
    max_exemplars: int = 5
) -> Tuple[str, Dict]:
    """
    Build LLM context based on verdict.
    
    Correct verdict:
    - Show up to max_rules passing rules
    - Mark conditions as met/not met
    - No exemplars needed
    
    Ambiguous verdict:
    - Show rules with sat ≥ 0.5 (failed conditions marked)
    - Add max_exemplars nearest labelled exemplars
    - Show neighbour agreement
    
    Incorrect verdict:
    - Drop all retrieved rules
    - Show max_exemplars nearest labelled exemplars only
    - Show neighbour agreement
    
    Args:
        verdict: "Correct", "Ambiguous", or "Incorrect"
        kept_rules: Rules that passed grading
        flow: Flow dictionary
        exemplar_pool_index: FAISS index (for Ambiguous/Incorrect)
        exemplar_labels: Labels array (for Ambiguous/Incorrect)
        scaler: Feature scaler (for Ambiguous/Incorrect)
        max_rules: Maximum rules to show (Correct/Ambiguous)
        max_exemplars: Maximum exemplars to show (Ambiguous/Incorrect)
    
    Returns:
        (context_string, context_metadata)
    """
    context_lines = []
    metadata = {'verdict': verdict}
    
    if verdict == "Correct":
        # Show up to max_rules passing rules with conditions marked
        rules_to_show = kept_rules[:max_rules]
        
        context_lines.append("Retrieved rules (all conditions satisfied):")
        for i, rule_dict in enumerate(rules_to_show, 1):
            rule = rule_dict['rule']
            sat_score = rule_dict['sat']
            prec = rule_dict['precision']
            
            context_lines.append(f"\nRule {i} (sat={sat_score:.2f}, prec={prec:.2f}):")
            context_lines.append(f"  Predicts: {rule.predicts}")
            context_lines.append(f"  Conditions:")
            for cond in rule.conditions:
                flow_val = flow.get(cond.feature, "N/A")
                met = "✓" if sat_score >= 0.99 else ""  # Simplified check
                context_lines.append(
                    f"    {met} {cond.feature} {cond.operator} {cond.value} "
                    f"(flow: {flow_val})"
                )
        
        metadata['num_rules_shown'] = len(rules_to_show)
        metadata['num_exemplars'] = 0
    
    elif verdict == "Ambiguous":
        # Show rules with sat ≥ 0.5
        rules_to_show = [r for r in kept_rules if r['sat'] >= 0.5][:max_rules]
        
        if rules_to_show:
            context_lines.append("Retrieved rules (some conditions failed):")
            for i, rule_dict in enumerate(rules_to_show, 1):
                rule = rule_dict['rule']
                sat_score = rule_dict['sat']
                prec = rule_dict['precision']
                
                context_lines.append(f"\nRule {i} (sat={sat_score:.2f}, prec={prec:.2f}):")
                context_lines.append(f"  Predicts: {rule.predicts}")
                context_lines.append(f"  Conditions:")
                for cond in rule.conditions:
                    flow_val = flow.get(cond.feature, "N/A")
                    # Check if condition is met
                    met = check_condition(cond, flow)
                    marker = "✓" if met else "✗"
                    context_lines.append(
                        f"    {marker} {cond.feature} {cond.operator} {cond.value} "
                        f"(flow: {flow_val})"
                    )
        
        # Add exemplars
        if exemplar_pool_index and exemplar_labels is not None and scaler:
            agreement_info = compute_neighbour_agreement(
                flow, exemplar_pool_index, exemplar_labels, scaler, k=max_exemplars
            )
            
            context_lines.append(f"\nNearest {max_exemplars} similar flows:")
            context_lines.append(f"  Majority label: {agreement_info['majority_label']}")
            context_lines.append(f"  Agreement: {agreement_info['agreement']*100:.0f}%")
            context_lines.append(f"  Label distribution: {agreement_info['label_counts']}")
            
            metadata['neighbour_agreement'] = agreement_info
        
        metadata['num_rules_shown'] = len(rules_to_show)
        metadata['num_exemplars'] = max_exemplars
    
    else:  # Incorrect
        # Drop all rules, show only exemplars
        context_lines.append("No reliable rules found for this flow.")
        
        if exemplar_pool_index and exemplar_labels is not None and scaler:
            agreement_info = compute_neighbour_agreement(
                flow, exemplar_pool_index, exemplar_labels, scaler, k=max_exemplars
            )
            
            context_lines.append(f"\nNearest {max_exemplars} similar flows:")
            context_lines.append(f"  Majority label: {agreement_info['majority_label']}")
            context_lines.append(f"  Agreement: {agreement_info['agreement']*100:.0f}%")
            context_lines.append(f"  Label distribution: {agreement_info['label_counts']}")
            
            metadata['neighbour_agreement'] = agreement_info
        
        metadata['num_rules_shown'] = 0
        metadata['num_exemplars'] = max_exemplars
    
    context = "\n".join(context_lines)
    return context, metadata


def check_condition(condition: RuleCondition, flow: Dict) -> bool:
    """
    Check if a single condition is met.
    
    Args:
        condition: Rule condition
        flow: Flow dictionary
    
    Returns:
        True if condition is met
    """
    feature = condition.feature
    operator = condition.operator
    threshold = condition.value
    
    if feature not in flow:
        return False
    
    flow_value = flow[feature]
    
    if operator == "<":
        return flow_value < threshold
    elif operator == "<=":
        return flow_value <= threshold
    elif operator == ">":
        return flow_value > threshold
    elif operator == ">=":
        return flow_value >= threshold
    elif operator == "==":
        return flow_value == threshold
    elif operator == "!=":
        return flow_value != threshold
    else:
        return False
