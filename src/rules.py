"""
Structured Rule Schema and Validation for CRAG-MAIDS

This module defines the JSON schema for structured detection rules and provides
validation logic to ensure rules are syntactically correct and semantically valid.

A structured rule consists of:
- predicts: The class this rule predicts
- confused_with: The class initially predicted (before correction)
- conditions: 1-4 feature conditions that define when the rule applies
- explanation: Human-readable explanation of the rule logic

Each condition specifies a feature, comparison operator, and threshold value.
All conditions must be satisfied for the rule to match a flow.
"""

from typing import Literal, List, Optional, Any, Dict
from pydantic import BaseModel, Field, field_validator, model_validator
import pandas as pd


# Allowed features (from configs/feature_set.yaml - 12 features, NO IPs)
ALLOWED_FEATURES = {
    'L4_DST_PORT',
    'PROTOCOL',
    'IN_BYTES',
    'OUT_BYTES',
    'IN_PKTS',
    'OUT_PKTS',
    'FLOW_DURATION_MILLISECONDS',
    'SRC_TO_DST_IAT_AVG',
    'DST_TO_SRC_IAT_AVG',
    'SRC_TO_DST_AVG_THROUGHPUT',
    'DST_TO_SRC_AVG_THROUGHPUT',
    'TCP_FLAGS'
}

# Allowed comparison operators
ALLOWED_OPERATORS = {'<', '<=', '>', '>=', '==', '!='}

# Valid protocol numbers
VALID_PROTOCOLS = {1, 6, 17, 47, 50, 51, 58}  # ICMP, TCP, UDP, GRE, ESP, AH, ICMPv6

# Valid port range
VALID_PORT_RANGE = (1, 65535)

# TCP flag bits (each bit 0-1)
VALID_TCP_FLAGS = (0, 255)


class RuleCondition(BaseModel):
    """
    A single condition in a structured rule.
    
    Format: feature <operator> value
    Example: IN_BYTES > 1000
    """
    feature: str = Field(..., description="Feature name from allowed list")
    operator: Literal['<', '<=', '>', '>=', '==', '!='] = Field(..., description="Comparison operator")
    value: float = Field(..., description="Threshold value in raw units (not scaled)")
    
    @field_validator('feature')
    @classmethod
    def validate_feature(cls, v: str) -> str:
        """Ensure feature is in the allowed list."""
        if v not in ALLOWED_FEATURES:
            raise ValueError(
                f"Feature '{v}' not allowed. Must be one of: {', '.join(sorted(ALLOWED_FEATURES))}"
            )
        return v
    
    @field_validator('operator')
    @classmethod
    def validate_operator(cls, v: str) -> str:
        """Ensure operator is valid."""
        if v not in ALLOWED_OPERATORS:
            raise ValueError(
                f"Operator '{v}' not allowed. Must be one of: {', '.join(sorted(ALLOWED_OPERATORS))}"
            )
        return v
    
    @model_validator(mode='after')
    def validate_value_range(self) -> 'RuleCondition':
        """Validate value is in reasonable range for the feature."""
        feature = self.feature
        value = self.value
        
        # Protocol must be a valid protocol number
        if feature == 'PROTOCOL':
            if value not in VALID_PROTOCOLS:
                raise ValueError(
                    f"PROTOCOL value {value} not valid. Must be one of: {sorted(VALID_PROTOCOLS)}"
                )
        
        # Port must be in valid range
        elif feature == 'L4_DST_PORT':
            if not (VALID_PORT_RANGE[0] <= value <= VALID_PORT_RANGE[1]):
                raise ValueError(
                    f"L4_DST_PORT value {value} out of range. Must be in [{VALID_PORT_RANGE[0]}, {VALID_PORT_RANGE[1]}]"
                )
        
        # TCP_FLAGS must be 0-255
        elif feature == 'TCP_FLAGS':
            if not (VALID_TCP_FLAGS[0] <= value <= VALID_TCP_FLAGS[1]):
                raise ValueError(
                    f"TCP_FLAGS value {value} out of range. Must be in [{VALID_TCP_FLAGS[0]}, {VALID_TCP_FLAGS[1]}]"
                )
        
        # Counts (bytes, packets) must be non-negative
        elif feature in {'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS'}:
            if value < 0:
                raise ValueError(f"{feature} value {value} cannot be negative")
        
        # Durations and IATs must be non-negative
        elif feature in {'FLOW_DURATION_MILLISECONDS', 'SRC_TO_DST_IAT_AVG', 'DST_TO_SRC_IAT_AVG'}:
            if value < 0:
                raise ValueError(f"{feature} value {value} cannot be negative")
        
        # Throughput can be zero or positive
        elif feature in {'SRC_TO_DST_AVG_THROUGHPUT', 'DST_TO_SRC_AVG_THROUGHPUT'}:
            if value < 0:
                raise ValueError(f"{feature} value {value} cannot be negative")
        
        return self
    
    def evaluate(self, flow: pd.Series) -> bool:
        """
        Check if this condition is satisfied by the given flow.
        
        Args:
            flow: A pandas Series representing a network flow
            
        Returns:
            True if the condition is satisfied, False otherwise
        """
        if self.feature not in flow.index:
            return False
        
        flow_value = flow[self.feature]
        
        # Handle comparison
        if self.operator == '<':
            return flow_value < self.value
        elif self.operator == '<=':
            return flow_value <= self.value
        elif self.operator == '>':
            return flow_value > self.value
        elif self.operator == '>=':
            return flow_value >= self.value
        elif self.operator == '==':
            return flow_value == self.value
        elif self.operator == '!=':
            return flow_value != self.value
        else:
            return False
    
    def __str__(self) -> str:
        """Human-readable representation."""
        return f"{self.feature} {self.operator} {self.value}"


class StructuredRule(BaseModel):
    """
    A structured detection rule with validated conditions.
    
    The rule predicts a specific class when all conditions are met.
    It is generated from a flow that was initially misclassified.
    """
    predicts: str = Field(..., description="The class this rule predicts")
    confused_with: str = Field(..., description="The class initially predicted (wrong)")
    conditions: List[RuleCondition] = Field(..., min_length=1, max_length=4, description="1-4 conditions")
    explanation: str = Field(..., min_length=10, description="Human-readable explanation")
    
    @field_validator('conditions')
    @classmethod
    def validate_condition_count(cls, v: List[RuleCondition]) -> List[RuleCondition]:
        """Ensure 1-4 conditions."""
        if not (1 <= len(v) <= 4):
            raise ValueError(f"Must have 1-4 conditions, got {len(v)}")
        return v
    
    def evaluate(self, flow: pd.Series) -> bool:
        """
        Check if all conditions are satisfied by the given flow.
        
        Args:
            flow: A pandas Series representing a network flow
            
        Returns:
            True if ALL conditions are satisfied, False otherwise
        """
        return all(condition.evaluate(flow) for condition in self.conditions)
    
    def satisfaction(self, flow: pd.Series) -> float:
        """
        Compute the fraction of conditions satisfied by the flow.
        
        Args:
            flow: A pandas Series representing a network flow
            
        Returns:
            Satisfaction score in [0.0, 1.0]
        """
        if not self.conditions:
            return 0.0
        
        satisfied = sum(1 for condition in self.conditions if condition.evaluate(flow))
        return satisfied / len(self.conditions)
    
    def to_text(self) -> str:
        """
        Convert the rule to a human-readable text format.
        
        Returns:
            String representation of the rule
        """
        conditions_text = " AND ".join(str(c) for c in self.conditions)
        return f"IF {conditions_text} THEN predict {self.predicts} (explanation: {self.explanation})"
    
    def __str__(self) -> str:
        return self.to_text()


class RuleStatistics(BaseModel):
    """
    Statistics for a structured rule computed on the build split.
    
    - support: Number of flows matching all conditions
    - precision: Fraction of matching flows that have the predicted class
    """
    rule_id: int = Field(..., description="Index in the library")
    support: int = Field(..., ge=0, description="Number of flows matching conditions")
    precision: float = Field(..., ge=0.0, le=1.0, description="Precision on matching flows")
    predicts: str = Field(..., description="Class the rule predicts")
    num_conditions: int = Field(..., ge=1, le=4, description="Number of conditions")
    
    @field_validator('precision')
    @classmethod
    def handle_low_support(cls, v: float, info) -> float:
        """Set precision to 0.5 when support < 5 (unreliable estimate)."""
        # Note: This validation happens after all fields are set
        # We'll handle this in the compute_statistics function instead
        return v


def validate_rule_on_source_flow(rule: StructuredRule, source_flow: pd.Series, true_label: str) -> Dict[str, Any]:
    """
    Validate that a rule is consistent with its source flow.
    
    A valid rule must:
    1. Have predicts == true_label (rule predicts the correct class)
    2. All conditions must be satisfied by the source flow (sat = 1.0)
    
    Args:
        rule: The structured rule to validate
        source_flow: The flow that triggered this rule's creation
        true_label: The true label of the source flow
        
    Returns:
        Dict with 'valid' (bool) and 'errors' (list of error messages)
    """
    errors = []
    
    # Check 1: predicts must equal true label
    if rule.predicts != true_label:
        errors.append(
            f"Rule predicts '{rule.predicts}' but source flow has label '{true_label}'"
        )
    
    # Check 2: All conditions must hold on source flow
    satisfaction = rule.satisfaction(source_flow)
    if satisfaction < 1.0:
        failed_conditions = []
        for condition in rule.conditions:
            if not condition.evaluate(source_flow):
                flow_value = source_flow.get(condition.feature, None)
                failed_conditions.append(
                    f"{condition.feature} {condition.operator} {condition.value} "
                    f"(flow has {flow_value})"
                )
        
        errors.append(
            f"Rule satisfaction {satisfaction:.2f} < 1.0. Failed conditions: {', '.join(failed_conditions)}"
        )
    
    return {
        'valid': len(errors) == 0,
        'errors': errors,
        'satisfaction': satisfaction
    }


def compute_rule_statistics(
    rule: StructuredRule,
    rule_id: int,
    build_data: pd.DataFrame
) -> RuleStatistics:
    """
    Compute support and precision for a rule on the build split.
    
    Args:
        rule: The structured rule
        rule_id: Index of the rule in the library
        build_data: Build split DataFrame with 'Attack' column
        
    Returns:
        RuleStatistics object
    """
    # Find flows matching all conditions
    matching_mask = build_data.apply(rule.evaluate, axis=1)
    matching_flows = build_data[matching_mask]
    
    support = len(matching_flows)
    
    # Compute precision
    if support == 0:
        precision = 0.5  # No matching flows
    elif support < 5:
        precision = 0.5  # Unreliable estimate
    else:
        correct = (matching_flows['Attack'] == rule.predicts).sum()
        precision = correct / support
    
    return RuleStatistics(
        rule_id=rule_id,
        support=support,
        precision=precision,
        predicts=rule.predicts,
        num_conditions=len(rule.conditions)
    )


def sat(rule: StructuredRule, flow: pd.Series) -> float:
    """
    Compute satisfaction score: fraction of conditions met.
    
    This is a key function used by the retrieval grader in Phase 7 (CRAG).
    
    Args:
        rule: Structured rule
        flow: Flow to evaluate
        
    Returns:
        Satisfaction in [0.0, 1.0]
    """
    return rule.satisfaction(flow)


def are_near_duplicates(
    rule1: StructuredRule,
    rule2: StructuredRule,
    feature_stds: Dict[str, float],
    threshold_pct: float = 0.10
) -> bool:
    """
    Check if two rules are near-duplicates.
    
    Two rules are near-duplicates if they have:
    1. Same `predicts` class
    2. Same features and operators in conditions
    3. Thresholds within threshold_pct (default 10%) of feature's std
    
    Args:
        rule1: First rule
        rule2: Second rule
        feature_stds: Dict mapping feature name to its build-split standard deviation
        threshold_pct: Threshold percentage (default 0.10 = 10%)
    
    Returns:
        True if rules are near-duplicates, False otherwise
    """
    # Check 1: Same predicts class
    if rule1.predicts != rule2.predicts:
        return False
    
    # Check 2: Same number of conditions
    if len(rule1.conditions) != len(rule2.conditions):
        return False
    
    # Sort conditions by (feature, operator) for comparison
    def condition_key(cond):
        return (cond.feature, cond.operator)
    
    conds1 = sorted(rule1.conditions, key=condition_key)
    conds2 = sorted(rule2.conditions, key=condition_key)
    
    # Check 3: Same features and operators
    for c1, c2 in zip(conds1, conds2):
        if c1.feature != c2.feature or c1.operator != c2.operator:
            return False
    
    # Check 4: Thresholds within threshold_pct of feature std
    for c1, c2 in zip(conds1, conds2):
        feature = c1.feature
        
        # Get feature std (default to 1.0 if not found)
        std = feature_stds.get(feature, 1.0)
        
        # Threshold for this feature
        tolerance = threshold_pct * std
        
        # Check if values are within tolerance
        if abs(c1.value - c2.value) > tolerance:
            return False
    
    return True


def merge_near_duplicate_rules(
    rules: List[StructuredRule],
    rule_ids: List[str],
    rule_stats: pd.DataFrame,
    feature_stds: Dict[str, float],
    threshold_pct: float = 0.10
) -> Dict:
    """
    Merge near-duplicate rules, keeping the higher-precision rule.
    
    Args:
        rules: List of StructuredRule objects
        rule_ids: List of rule IDs (flow_ids)
        rule_stats: DataFrame with columns: flow_id, support, precision
        feature_stds: Dict mapping feature name to build-split std
        threshold_pct: Threshold percentage for near-duplicate detection
    
    Returns:
        Dict with:
        - kept_rules: List of StructuredRule objects
        - kept_ids: List of kept rule IDs
        - merge_log: List of dicts with merge decisions
        - stats: Summary statistics
    """
    if len(rules) == 0:
        return {
            'kept_rules': [],
            'kept_ids': [],
            'merge_log': [],
            'stats': {
                'original_count': 0,
                'kept_count': 0,
                'removed_count': 0,
                'merge_groups': 0
            }
        }
    
    # Build lookup for rule stats
    stats_dict = {}
    for rid in rule_ids:
        if rid in rule_stats.index:
            stats_dict[rid] = {
                'support': int(rule_stats.loc[rid, 'support']),
                'precision': float(rule_stats.loc[rid, 'precision'])
            }
        else:
            stats_dict[rid] = {'support': 0, 'precision': 0.5}
    
    # Track which rules to keep
    kept_indices = set(range(len(rules)))
    merge_log = []
    merge_groups = 0
    
    # Compare all pairs
    for i in range(len(rules)):
        if i not in kept_indices:
            continue
        
        for j in range(i + 1, len(rules)):
            if j not in kept_indices:
                continue
            
            # Check if near duplicates
            if are_near_duplicates(rules[i], rules[j], feature_stds, threshold_pct):
                # Merge: keep higher precision rule
                prec_i = stats_dict[rule_ids[i]]['precision']
                prec_j = stats_dict[rule_ids[j]]['precision']
                
                if prec_i >= prec_j:
                    # Keep i, remove j
                    kept_idx = i
                    removed_idx = j
                else:
                    # Keep j, remove i
                    kept_idx = j
                    removed_idx = i
                
                kept_indices.discard(removed_idx)
                
                merge_log.append({
                    'kept_id': rule_ids[kept_idx],
                    'kept_precision': stats_dict[rule_ids[kept_idx]]['precision'],
                    'removed_id': rule_ids[removed_idx],
                    'removed_precision': stats_dict[rule_ids[removed_idx]]['precision'],
                    'reason': 'near_duplicate'
                })
                
                merge_groups += 1
    
    # Extract kept rules
    kept_rules = [rules[i] for i in sorted(kept_indices)]
    kept_ids = [rule_ids[i] for i in sorted(kept_indices)]
    
    return {
        'kept_rules': kept_rules,
        'kept_ids': kept_ids,
        'merge_log': merge_log,
        'stats': {
            'original_count': len(rules),
            'kept_count': len(kept_rules),
            'removed_count': len(rules) - len(kept_rules),
            'merge_groups': merge_groups
        }
    }
