"""
Unit tests for grader module (CRAG retrieval evaluator).

Tests:
1. sat() function with various satisfaction levels
2. grade() function with different verdict scenarios
3. Edge cases: empty rules, missing features, support thresholds
"""

import pytest
import numpy as np
from src.grader import sat, grade, compute_neighbour_agreement, build_context_for_verdict, GraderResult
from src.rules import StructuredRule, RuleCondition


class TestSatisfaction:
    """Test the sat() function."""
    
    def test_all_conditions_met(self):
        """Test sat = 1.0 when all conditions are met."""
        rule = StructuredRule(
            predicts="Attack",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="L4_DST_PORT", operator="==", value=80),
                RuleCondition(feature="IN_BYTES", operator=">", value=1000),
                RuleCondition(feature="PROTOCOL", operator="==", value=6)
            ],
            explanation="High traffic to port 80",
            flow_id="test_1"
        )
        
        flow = {
            "L4_DST_PORT": 80,
            "IN_BYTES": 5000,
            "PROTOCOL": 6
        }
        
        assert sat(rule, flow) == 1.0
    
    def test_no_conditions_met(self):
        """Test sat = 0.0 when no conditions are met."""
        rule = StructuredRule(
            predicts="Attack",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="L4_DST_PORT", operator="==", value=80),
                RuleCondition(feature="IN_BYTES", operator=">", value=1000)
            ],
            explanation="Test rule for no conditions met",
            flow_id="test_2"
        )
        
        flow = {
            "L4_DST_PORT": 443,  # != 80
            "IN_BYTES": 500      # not > 1000
        }
        
        assert sat(rule, flow) == 0.0
    
    def test_partial_satisfaction(self):
        """Test sat = 0.5 when half the conditions are met."""
        rule = StructuredRule(
            predicts="Attack",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="L4_DST_PORT", operator="==", value=80),
                RuleCondition(feature="IN_BYTES", operator=">", value=1000)
            ],
            explanation="Partial satisfaction test rule",
            flow_id="test_3"
        )
        
        flow = {
            "L4_DST_PORT": 80,   # == 80 ✓
            "IN_BYTES": 500      # not > 1000 ✗
        }
        
        assert sat(rule, flow) == 0.5
    
    def test_missing_feature(self):
        """Test that missing features count as not met."""
        rule = StructuredRule(
            predicts="Attack",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="L4_DST_PORT", operator="==", value=80),
                RuleCondition(feature="IN_BYTES", operator=">", value=100)
            ],
            explanation="Missing feature test rule",
            flow_id="test_4"
        )
        
        flow = {
            "L4_DST_PORT": 80
            # IN_BYTES not in flow - counts as not met
        }
        
        # 1 met, 1 missing = 0.5
        assert sat(rule, flow) == 0.5
    
    def test_all_operators(self):
        """Test all supported operators."""
        # Test <
        rule_lt = StructuredRule(
            predicts="A", confused_with="B",
            conditions=[RuleCondition(feature="IN_BYTES", operator="<", value=100)],
            explanation="Less than operator test", flow_id="test_lt"
        )
        assert sat(rule_lt, {"IN_BYTES": 50}) == 1.0
        assert sat(rule_lt, {"IN_BYTES": 100}) == 0.0
        assert sat(rule_lt, {"IN_BYTES": 150}) == 0.0
        
        # Test <=
        rule_le = StructuredRule(
            predicts="A", confused_with="B",
            conditions=[RuleCondition(feature="IN_BYTES", operator="<=", value=100)],
            explanation="Less than or equal operator test", flow_id="test_le"
        )
        assert sat(rule_le, {"IN_BYTES": 50}) == 1.0
        assert sat(rule_le, {"IN_BYTES": 100}) == 1.0
        assert sat(rule_le, {"IN_BYTES": 150}) == 0.0
        
        # Test >
        rule_gt = StructuredRule(
            predicts="A", confused_with="B",
            conditions=[RuleCondition(feature="IN_BYTES", operator=">", value=100)],
            explanation="Greater than operator test", flow_id="test_gt"
        )
        assert sat(rule_gt, {"IN_BYTES": 50}) == 0.0
        assert sat(rule_gt, {"IN_BYTES": 100}) == 0.0
        assert sat(rule_gt, {"IN_BYTES": 150}) == 1.0
        
        # Test >=
        rule_ge = StructuredRule(
            predicts="A", confused_with="B",
            conditions=[RuleCondition(feature="IN_BYTES", operator=">=", value=100)],
            explanation="Greater than or equal operator test", flow_id="test_ge"
        )
        assert sat(rule_ge, {"IN_BYTES": 50}) == 0.0
        assert sat(rule_ge, {"IN_BYTES": 100}) == 1.0
        assert sat(rule_ge, {"IN_BYTES": 150}) == 1.0
        
        # Test ==
        rule_eq = StructuredRule(
            predicts="A", confused_with="B",
            conditions=[RuleCondition(feature="L4_DST_PORT", operator="==", value=100)],
            explanation="Equal operator test", flow_id="test_eq"
        )
        assert sat(rule_eq, {"L4_DST_PORT": 50}) == 0.0
        assert sat(rule_eq, {"L4_DST_PORT": 100}) == 1.0
        assert sat(rule_eq, {"L4_DST_PORT": 150}) == 0.0
        
        # Test !=
        rule_ne = StructuredRule(
            predicts="A", confused_with="B",
            conditions=[RuleCondition(feature="L4_DST_PORT", operator="!=", value=100)],
            explanation="Not equal operator test", flow_id="test_ne"
        )
        assert sat(rule_ne, {"L4_DST_PORT": 50}) == 1.0
        assert sat(rule_ne, {"L4_DST_PORT": 100}) == 0.0
        assert sat(rule_ne, {"L4_DST_PORT": 150}) == 1.0
    
    def test_empty_conditions(self):
        """Test that rule with minimal conditions works."""
        # Modified: pydantic requires at least 1 condition
        rule = StructuredRule(
            predicts="Attack",
            confused_with="Benign",
            conditions=[
                RuleCondition(feature="L4_DST_PORT", operator="==", value=80)
            ],
            explanation="Single condition test rule",
            flow_id="test_single"
        )
        
        flow = {"L4_DST_PORT": 80}
        
        assert sat(rule, flow) == 1.0


class TestGrading:
    """Test the grade() function."""
    
    def test_verdict_correct_all_agree(self):
        """Test Correct verdict when all kept rules predict same class."""
        rules = [
            StructuredRule(
                predicts="Attack",
                confused_with="Benign",
                conditions=[
                    RuleCondition(feature="L4_DST_PORT", operator="==", value=80)
                ],
                explanation="Rule 1 for port 80 test"
            ),
            StructuredRule(
                predicts="Attack",
                confused_with="Benign",
                conditions=[
                    RuleCondition(feature="L4_DST_PORT", operator="==", value=80)
                ],
                explanation="Rule 2 for port 80 test"
            )
        ]
        
        rule_ids = ["rule_1", "rule_2"]
        flow = {"L4_DST_PORT": 80}
        
        rule_stats = {
            "rule_1": {"support": 10, "precision": 0.9},
            "rule_2": {"support": 15, "precision": 0.85}
        }
        
        result = grade(rules, flow, rule_ids, rule_stats, hi=0.8, lo=0.5)
        
        assert result.verdict == "Correct"
        assert len(result.kept_rules) == 2
        assert len(result.dropped_rules) == 0
    
    def test_verdict_ambiguous_disagree(self):
        """Test Ambiguous verdict when kept rules disagree."""
        rules = [
            StructuredRule(
                predicts="Attack",
                confused_with="Benign",
                conditions=[
                    RuleCondition(feature="L4_DST_PORT", operator="==", value=80)
                ],
                explanation="Rule 1 predicts Attack"
            ),
            StructuredRule(
                predicts="Benign",  # Different prediction
                confused_with="Attack",
                conditions=[
                    RuleCondition(feature="L4_DST_PORT", operator="==", value=80)
                ],
                explanation="Rule 2 predicts Benign"
            )
        ]
        
        rule_ids = ["rule_1", "rule_2"]
        flow = {"L4_DST_PORT": 80}
        
        rule_stats = {
            "rule_1": {"support": 10, "precision": 0.9},
            "rule_2": {"support": 15, "precision": 0.85}
        }
        
        result = grade(rules, flow, rule_ids, rule_stats, hi=0.8, lo=0.5)
        
        assert result.verdict == "Ambiguous"
        assert len(result.kept_rules) == 2
    
    def test_verdict_incorrect_no_passing_rules(self):
        """Test Incorrect verdict when no rules pass thresholds."""
        rules = [
            StructuredRule(
                predicts="Attack",
                confused_with="Benign",
                conditions=[
                    RuleCondition(feature="L4_DST_PORT", operator="==", value=80)
                ],
                explanation="Rule for port 80 only"
            )
        ]
        
        rule_ids = ["rule_1"]
        flow = {"L4_DST_PORT": 443}  # Doesn't match rule
        
        rule_stats = {
            "rule_1": {"support": 10, "precision": 0.9}
        }
        
        result = grade(rules, flow, rule_ids, rule_stats, hi=0.8, lo=0.5)
        
        assert result.verdict == "Incorrect"
        assert len(result.kept_rules) == 0
        assert len(result.dropped_rules) == 1
    
    def test_low_precision_filtered(self):
        """Test that low-precision rules are dropped even if sat ≥ lo."""
        rules = [
            StructuredRule(
                predicts="Attack",
                confused_with="Benign",
                conditions=[
                    RuleCondition(feature="L4_DST_PORT", operator="==", value=80)
                ],
                explanation="Low precision rule test"
            )
        ]
        
        rule_ids = ["rule_1"]
        flow = {"L4_DST_PORT": 80}  # Sat = 1.0
        
        rule_stats = {
            "rule_1": {"support": 10, "precision": 0.6}  # Below hi=0.8
        }
        
        result = grade(rules, flow, rule_ids, rule_stats, hi=0.8, lo=0.5)
        
        assert result.verdict == "Incorrect"
        assert len(result.kept_rules) == 0
    
    def test_support_threshold(self):
        """Test that support < 5 sets precision to 0.5."""
        rules = [
            StructuredRule(
                predicts="Attack",
                confused_with="Benign",
                conditions=[
                    RuleCondition(feature="L4_DST_PORT", operator="==", value=80)
                ],
                explanation="Low support rule test"
            )
        ]
        
        rule_ids = ["rule_1"]
        flow = {"L4_DST_PORT": 80}
        
        rule_stats = {
            "rule_1": {"support": 3, "precision": 0.9}  # Support < 5
        }
        
        result = grade(rules, flow, rule_ids, rule_stats, hi=0.8, lo=0.5, support_threshold=5)
        
        # Precision forced to 0.5, which is below hi=0.8
        assert result.verdict == "Incorrect"
        assert len(result.kept_rules) == 0
    
    def test_partial_satisfaction(self):
        """Test filtering with partial satisfaction."""
        rules = [
            StructuredRule(
                predicts="Attack",
                confused_with="Benign",
                conditions=[
                    RuleCondition(feature="L4_DST_PORT", operator="==", value=80),
                    RuleCondition(feature="IN_BYTES", operator=">", value=1000)
                ],
                explanation="Partial satisfaction test rule"
            )
        ]
        
        rule_ids = ["rule_1"]
        flow = {"L4_DST_PORT": 80, "IN_BYTES": 500}  # Sat = 0.5
        
        rule_stats = {
            "rule_1": {"support": 10, "precision": 0.9}
        }
        
        # With lo=0.5, should keep
        result = grade(rules, flow, rule_ids, rule_stats, hi=0.8, lo=0.5)
        assert result.verdict == "Correct"
        assert len(result.kept_rules) == 1
        
        # With lo=0.6, should drop
        result = grade(rules, flow, rule_ids, rule_stats, hi=0.8, lo=0.6)
        assert result.verdict == "Incorrect"
        assert len(result.kept_rules) == 0
    
    def test_empty_rules_list(self):
        """Test grading with no rules."""
        rules = []
        rule_ids = []
        flow = {"L4_DST_PORT": 80}
        rule_stats = {}
        
        result = grade(rules, flow, rule_ids, rule_stats, hi=0.8, lo=0.5)
        
        assert result.verdict == "Incorrect"
        assert len(result.kept_rules) == 0
        assert len(result.dropped_rules) == 0


class TestContextBuilder:
    """Test the context builder for different verdicts."""
    
    def test_correct_verdict_context(self):
        """Test context for Correct verdict."""
        kept_rules = [
            {
                'rule': StructuredRule(
                    predicts="Attack",
                    confused_with="Benign",
                    conditions=[
                        RuleCondition(feature="L4_DST_PORT", operator="==", value=80)
                    ],
                    explanation="Context builder test rule",
                    flow_id="rule_1"
                ),
                'sat': 1.0,
                'precision': 0.9,
                'support': 10,
                'predicts': 'Attack'
            }
        ]
        
        flow = {"L4_DST_PORT": 80}
        
        context, metadata = build_context_for_verdict(
            verdict="Correct",
            kept_rules=kept_rules,
            flow=flow
        )
        
        assert "Retrieved rules" in context
        assert "Predicts: Attack" in context
        assert metadata['verdict'] == "Correct"
        assert metadata['num_rules_shown'] == 1
        assert metadata['num_exemplars'] == 0
    
    def test_incorrect_verdict_context(self):
        """Test context for Incorrect verdict (no rules)."""
        kept_rules = []
        flow = {"L4_DST_PORT": 80}
        
        context, metadata = build_context_for_verdict(
            verdict="Incorrect",
            kept_rules=kept_rules,
            flow=flow
        )
        
        assert "No reliable rules" in context
        assert metadata['verdict'] == "Incorrect"
        assert metadata['num_rules_shown'] == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
