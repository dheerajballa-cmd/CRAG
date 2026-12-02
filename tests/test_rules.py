"""
Unit tests for structured rule validation (Phase 5)

Tests cover:
- RuleCondition validation (features, operators, value ranges)
- StructuredRule validation (condition count, schema)
- Rule evaluation on flows
- Satisfaction computation
- Source flow validation
- Rule statistics computation
"""

import pytest
import pandas as pd
import numpy as np
from pydantic import ValidationError

from src.rules import (
    RuleCondition,
    StructuredRule,
    validate_rule_on_source_flow,
    compute_rule_statistics,
    sat,
    ALLOWED_FEATURES,
    ALLOWED_OPERATORS
)


# =============================================================================
# Test RuleCondition Validation
# =============================================================================

class TestRuleConditionValidation:
    """Test validation of individual conditions."""
    
    def test_valid_condition(self):
        """Test creating a valid condition."""
        cond = RuleCondition(
            feature="IN_BYTES",
            operator=">",
            value=1000.0
        )
        assert cond.feature == "IN_BYTES"
        assert cond.operator == ">"
        assert cond.value == 1000.0
    
    def test_invalid_feature(self):
        """Test that invalid features are rejected."""
        with pytest.raises(ValidationError) as exc_info:
            RuleCondition(
                feature="INVALID_FEATURE",
                operator=">",
                value=100.0
            )
        assert "not allowed" in str(exc_info.value).lower()
    
    def test_invalid_operator(self):
        """Test that invalid operators are rejected."""
        with pytest.raises(ValidationError) as exc_info:
            RuleCondition(
                feature="IN_BYTES",
                operator="greater_than",
                value=100.0
            )
        # Pydantic will reject this as not in Literal options
    
    def test_protocol_validation(self):
        """Test that PROTOCOL values must be valid protocol numbers."""
        # Valid protocol (TCP = 6)
        cond = RuleCondition(feature="PROTOCOL", operator="==", value=6)
        assert cond.value == 6
        
        # Invalid protocol
        with pytest.raises(ValidationError) as exc_info:
            RuleCondition(feature="PROTOCOL", operator="==", value=999)
        assert "not valid" in str(exc_info.value).lower()
    
    def test_port_validation(self):
        """Test that port values must be in valid range."""
        # Valid port
        cond = RuleCondition(feature="L4_DST_PORT", operator="==", value=80)
        assert cond.value == 80
        
        # Port too high
        with pytest.raises(ValidationError) as exc_info:
            RuleCondition(feature="L4_DST_PORT", operator="==", value=70000)
        assert "out of range" in str(exc_info.value).lower()
        
        # Port too low
        with pytest.raises(ValidationError) as exc_info:
            RuleCondition(feature="L4_DST_PORT", operator="==", value=0)
        assert "out of range" in str(exc_info.value).lower()
    
    def test_tcp_flags_validation(self):
        """Test that TCP_FLAGS must be 0-255."""
        # Valid flag
        cond = RuleCondition(feature="TCP_FLAGS", operator="==", value=22)
        assert cond.value == 22
        
        # Flag too high
        with pytest.raises(ValidationError) as exc_info:
            RuleCondition(feature="TCP_FLAGS", operator="==", value=300)
        assert "out of range" in str(exc_info.value).lower()
    
    def test_negative_counts(self):
        """Test that counts cannot be negative."""
        with pytest.raises(ValidationError) as exc_info:
            RuleCondition(feature="IN_BYTES", operator=">", value=-100)
        assert "cannot be negative" in str(exc_info.value).lower()


# =============================================================================
# Test RuleCondition Evaluation
# =============================================================================

class TestRuleConditionEvaluation:
    """Test condition evaluation on flows."""
    
    def test_less_than(self):
        """Test < operator."""
        cond = RuleCondition(feature="IN_BYTES", operator="<", value=1000)
        
        flow_match = pd.Series({"IN_BYTES": 500})
        flow_no_match = pd.Series({"IN_BYTES": 1500})
        
        assert cond.evaluate(flow_match) == True
        assert cond.evaluate(flow_no_match) == False
    
    def test_greater_equal(self):
        """Test >= operator."""
        cond = RuleCondition(feature="IN_PKTS", operator=">=", value=10)
        
        flow_match1 = pd.Series({"IN_PKTS": 10})
        flow_match2 = pd.Series({"IN_PKTS": 20})
        flow_no_match = pd.Series({"IN_PKTS": 5})
        
        assert cond.evaluate(flow_match1) == True
        assert cond.evaluate(flow_match2) == True
        assert cond.evaluate(flow_no_match) == False
    
    def test_equals(self):
        """Test == operator."""
        cond = RuleCondition(feature="PROTOCOL", operator="==", value=6)
        
        flow_match = pd.Series({"PROTOCOL": 6})
        flow_no_match = pd.Series({"PROTOCOL": 17})
        
        assert cond.evaluate(flow_match) == True
        assert cond.evaluate(flow_no_match) == False
    
    def test_not_equals(self):
        """Test != operator."""
        cond = RuleCondition(feature="PROTOCOL", operator="!=", value=6)
        
        flow_match = pd.Series({"PROTOCOL": 17})
        flow_no_match = pd.Series({"PROTOCOL": 6})
        
        assert cond.evaluate(flow_match) == True
        assert cond.evaluate(flow_no_match) == False
    
    def test_missing_feature(self):
        """Test that missing features return False."""
        cond = RuleCondition(feature="IN_BYTES", operator=">", value=100)
        flow = pd.Series({"OUT_BYTES": 500})  # Missing IN_BYTES
        
        assert cond.evaluate(flow) is False


# =============================================================================
# Test StructuredRule Validation
# =============================================================================

class TestStructuredRuleValidation:
    """Test validation of complete structured rules."""
    
    def test_valid_rule(self):
        """Test creating a valid rule."""
        rule = StructuredRule(
            predicts="DDoS",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="IN_PKTS", operator="<=", value=10),
                RuleCondition(feature="IN_BYTES", operator="<", value=1000)
            ],
            explanation="Low packet count and low bytes indicate DDoS"
        )
        
        assert rule.predicts == "DDoS"
        assert len(rule.conditions) == 2
    
    def test_min_conditions(self):
        """Test that at least 1 condition is required."""
        with pytest.raises(ValidationError):
            StructuredRule(
                predicts="DDoS",
                confused_with="Benign",
                conditions=[],  # Empty
                explanation="Test"
            )
    
    def test_max_conditions(self):
        """Test that maximum 4 conditions are allowed."""
        with pytest.raises(ValidationError):
            StructuredRule(
                predicts="DDoS",
                confused_with="Benign",
                conditions=[
                    RuleCondition(feature="IN_PKTS", operator="<", value=10),
                    RuleCondition(feature="OUT_PKTS", operator="<", value=10),
                    RuleCondition(feature="IN_BYTES", operator="<", value=1000),
                    RuleCondition(feature="OUT_BYTES", operator="<", value=1000),
                    RuleCondition(feature="FLOW_DURATION_MILLISECONDS", operator="<", value=100)
                ],  # 5 conditions
                explanation="Test"
            )
    
    def test_short_explanation(self):
        """Test that explanation must be at least 10 chars."""
        with pytest.raises(ValidationError):
            StructuredRule(
                predicts="DDoS",
                confused_with="Benign",
                conditions=[
                    RuleCondition(feature="IN_PKTS", operator="<", value=10)
                ],
                explanation="Short"  # Too short
            )


# =============================================================================
# Test StructuredRule Evaluation
# =============================================================================

class TestStructuredRuleEvaluation:
    """Test rule evaluation and satisfaction."""
    
    def test_all_conditions_satisfied(self):
        """Test rule with all conditions satisfied."""
        rule = StructuredRule(
            predicts="Reconnaissance",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="IN_PKTS", operator="<=", value=10),
                RuleCondition(feature="OUT_PKTS", operator="<=", value=10),
                RuleCondition(feature="FLOW_DURATION_MILLISECONDS", operator="<", value=100)
            ],
            explanation="Low traffic, short duration"
        )
        
        flow = pd.Series({
            "IN_PKTS": 5,
            "OUT_PKTS": 3,
            "FLOW_DURATION_MILLISECONDS": 50
        })
        
        assert rule.evaluate(flow) is True
        assert rule.satisfaction(flow) == 1.0
    
    def test_partial_conditions_satisfied(self):
        """Test rule with some conditions failing."""
        rule = StructuredRule(
            predicts="Reconnaissance",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="IN_PKTS", operator="<=", value=10),
                RuleCondition(feature="OUT_PKTS", operator="<=", value=10),
                RuleCondition(feature="FLOW_DURATION_MILLISECONDS", operator="<", value=100)
            ],
            explanation="Low traffic, short duration"
        )
        
        flow = pd.Series({
            "IN_PKTS": 5,
            "OUT_PKTS": 20,  # Fails: > 10
            "FLOW_DURATION_MILLISECONDS": 50
        })
        
        assert rule.evaluate(flow) is False
        assert rule.satisfaction(flow) == 2.0 / 3.0  # 2 out of 3
    
    def test_no_conditions_satisfied(self):
        """Test rule with no conditions satisfied."""
        rule = StructuredRule(
            predicts="Reconnaissance",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="IN_PKTS", operator="<=", value=10),
                RuleCondition(feature="OUT_PKTS", operator="<=", value=10)
            ],
            explanation="Low traffic"
        )
        
        flow = pd.Series({
            "IN_PKTS": 100,
            "OUT_PKTS": 100
        })
        
        assert rule.evaluate(flow) is False
        assert rule.satisfaction(flow) == 0.0


# =============================================================================
# Test Source Flow Validation
# =============================================================================

class TestSourceFlowValidation:
    """Test validation of rules against their source flows."""
    
    def test_valid_rule_on_source(self):
        """Test rule that is consistent with source flow."""
        rule = StructuredRule(
            predicts="DDoS",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="IN_PKTS", operator="<=", value=10),
                RuleCondition(feature="IN_BYTES", operator="<", value=1000)
            ],
            explanation="Low packet and byte count"
        )
        
        source_flow = pd.Series({
            "IN_PKTS": 5,
            "IN_BYTES": 500,
            "Attack": "DDoS"
        })
        
        result = validate_rule_on_source_flow(rule, source_flow, "DDoS")
        
        assert result['valid'] is True
        assert result['satisfaction'] == 1.0
        assert len(result['errors']) == 0
    
    def test_wrong_predicts_label(self):
        """Test rule that predicts wrong label."""
        rule = StructuredRule(
            predicts="Benign",  # Wrong!
            confused_with="DDoS",
            conditions=[
                RuleCondition(feature="IN_PKTS", operator="<=", value=10)
            ],
            explanation="Test rule for validation"
        )
        
        source_flow = pd.Series({
            "IN_PKTS": 5,
            "Attack": "DDoS"
        })
        
        result = validate_rule_on_source_flow(rule, source_flow, "DDoS")
        
        assert result['valid'] is False
        assert len(result['errors']) > 0
        assert "predicts" in result['errors'][0].lower()
    
    def test_conditions_not_satisfied(self):
        """Test rule whose conditions don't match source flow."""
        rule = StructuredRule(
            predicts="DDoS",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="IN_PKTS", operator="<=", value=10),
                RuleCondition(feature="IN_BYTES", operator="<", value=100)  # This fails
            ],
            explanation="Test rule for validation"
        )
        
        source_flow = pd.Series({
            "IN_PKTS": 5,
            "IN_BYTES": 500,  # > 100, violates condition
            "Attack": "DDoS"
        })
        
        result = validate_rule_on_source_flow(rule, source_flow, "DDoS")
        
        assert result['valid'] is False
        assert result['satisfaction'] < 1.0
        assert len(result['errors']) > 0


# =============================================================================
# Test Rule Statistics
# =============================================================================

class TestRuleStatistics:
    """Test computation of rule statistics."""
    
    def test_compute_statistics_high_support(self):
        """Test statistics with good support."""
        rule = StructuredRule(
            predicts="DDoS",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="IN_PKTS", operator="<=", value=10)
            ],
            explanation="Low packets"
        )
        
        # Create build data
        build_data = pd.DataFrame({
            "IN_PKTS": [5, 8, 15, 3, 7, 20, 4, 6, 9, 12],
            "Attack": ["DDoS", "DDoS", "Benign", "DDoS", "DDoS", "Benign", "DDoS", "DoS", "DDoS", "Benign"]
        })
        
        stats = compute_rule_statistics(rule, rule_id=0, build_data=build_data)
        
        # Flows with IN_PKTS <= 10: indices 0,1,3,4,6,7,8 (7 flows)
        # Of these, 6 are DDoS, 1 is DoS
        assert stats.support == 7
        assert stats.precision == 6 / 7
        assert stats.predicts == "DDoS"
        assert stats.num_conditions == 1
    
    def test_compute_statistics_low_support(self):
        """Test that precision is 0.5 when support < 5."""
        rule = StructuredRule(
            predicts="DDoS",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="IN_PKTS", operator="==", value=1)
            ],
            explanation="Exactly 1 packet"
        )
        
        build_data = pd.DataFrame({
            "IN_PKTS": [1, 2, 3, 1, 5],
            "Attack": ["DDoS", "Benign", "DoS", "DDoS", "Benign"]
        })
        
        stats = compute_rule_statistics(rule, rule_id=0, build_data=build_data)
        
        # Support = 2 (< 5), so precision = 0.5
        assert stats.support == 2
        assert stats.precision == 0.5
    
    def test_compute_statistics_zero_support(self):
        """Test that precision is 0.5 when no flows match."""
        rule = StructuredRule(
            predicts="DDoS",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="IN_PKTS", operator="==", value=999)
            ],
            explanation="Impossible condition"
        )
        
        build_data = pd.DataFrame({
            "IN_PKTS": [1, 2, 3, 4, 5],
            "Attack": ["DDoS", "Benign", "DoS", "DDoS", "Benign"]
        })
        
        stats = compute_rule_statistics(rule, rule_id=0, build_data=build_data)
        
        assert stats.support == 0
        assert stats.precision == 0.5


# =============================================================================
# Test sat() Function
# =============================================================================

class TestSatFunction:
    """Test the sat() convenience function."""
    
    def test_sat_full(self):
        """Test sat returns 1.0 when all conditions satisfied."""
        rule = StructuredRule(
            predicts="DDoS",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="IN_PKTS", operator="<", value=10)
            ],
            explanation="Test rule for validation"
        )
        
        flow = pd.Series({"IN_PKTS": 5})
        assert sat(rule, flow) == 1.0
    
    def test_sat_partial(self):
        """Test sat returns fraction when partial match."""
        rule = StructuredRule(
            predicts="DDoS",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="IN_PKTS", operator="<", value=10),
                RuleCondition(feature="OUT_PKTS", operator="<", value=10)
            ],
            explanation="Test rule for validation"
        )
        
        flow = pd.Series({"IN_PKTS": 5, "OUT_PKTS": 20})
        assert sat(rule, flow) == 0.5
    
    def test_sat_zero(self):
        """Test sat returns 0.0 when no conditions satisfied."""
        rule = StructuredRule(
            predicts="DDoS",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="IN_PKTS", operator="<", value=10)
            ],
            explanation="Test rule for validation"
        )
        
        flow = pd.Series({"IN_PKTS": 100})
        assert sat(rule, flow) == 0.0


# =============================================================================
# Test All Features and Operators
# =============================================================================

class TestAllowedFeaturesAndOperators:
    """Test that all allowed features and operators work."""
    
    def test_all_features_valid(self):
        """Test that all allowed features can be used."""
        for feature in ALLOWED_FEATURES:
            # Use a safe value that works for all features
            value = 100.0 if feature != "PROTOCOL" else 6
            
            cond = RuleCondition(
                feature=feature,
                operator=">",
                value=value
            )
            assert cond.feature == feature
    
    def test_all_operators_valid(self):
        """Test that all allowed operators work."""
        for operator in ALLOWED_OPERATORS:
            cond = RuleCondition(
                feature="IN_BYTES",
                operator=operator,
                value=1000.0
            )
            assert cond.operator == operator


# =============================================================================
# Run Tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
