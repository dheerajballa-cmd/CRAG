"""
Unit tests for Reciprocal Rank Fusion (RRF)

Tests the RRF algorithm with hand-made rank lists to verify:
- Correct score computation
- Proper handling of overlapping results
- Correct handling of unique results
- Edge cases (empty lists, single channel, etc.)
"""

import pytest
from src.retrieval import reciprocal_rank_fusion, RetrievalResult


class TestRRF:
    """Test Reciprocal Rank Fusion algorithm."""
    
    def test_perfect_agreement(self):
        """Test RRF when both channels rank items identically."""
        # Both channels: [A, B, C, D, E]
        results_a = [
            RetrievalResult(rule_id=1, score=10.0, rank=0),
            RetrievalResult(rule_id=2, score=9.0, rank=1),
            RetrievalResult(rule_id=3, score=8.0, rank=2),
            RetrievalResult(rule_id=4, score=7.0, rank=3),
            RetrievalResult(rule_id=5, score=6.0, rank=4),
        ]
        
        results_b = [
            RetrievalResult(rule_id=1, score=0.95, rank=0),
            RetrievalResult(rule_id=2, score=0.90, rank=1),
            RetrievalResult(rule_id=3, score=0.85, rank=2),
            RetrievalResult(rule_id=4, score=0.80, rank=3),
            RetrievalResult(rule_id=5, score=0.75, rank=4),
        ]
        
        fused = reciprocal_rank_fusion(results_a, results_b, c=60, k=5)
        
        # With perfect agreement, order should be preserved
        assert len(fused) == 5
        assert fused[0].rule_id == 1
        assert fused[1].rule_id == 2
        assert fused[2].rule_id == 3
        assert fused[3].rule_id == 4
        assert fused[4].rule_id == 5
        
        # Rule 1 should have highest score: 1/(60+0) + 1/(60+0) = 2/60 = 0.0333...
        assert fused[0].score == pytest.approx(2.0 / 60, abs=1e-6)
        
        # Rule 2: 1/(60+1) + 1/(60+1) = 2/61
        assert fused[1].score == pytest.approx(2.0 / 61, abs=1e-6)
    
    def test_complete_disagreement(self):
        """Test RRF when channels rank items in reverse order."""
        # Channel A: [1, 2, 3, 4, 5]
        results_a = [
            RetrievalResult(rule_id=1, score=10.0, rank=0),
            RetrievalResult(rule_id=2, score=9.0, rank=1),
            RetrievalResult(rule_id=3, score=8.0, rank=2),
            RetrievalResult(rule_id=4, score=7.0, rank=3),
            RetrievalResult(rule_id=5, score=6.0, rank=4),
        ]
        
        # Channel B: [5, 4, 3, 2, 1] (reverse)
        results_b = [
            RetrievalResult(rule_id=5, score=0.95, rank=0),
            RetrievalResult(rule_id=4, score=0.90, rank=1),
            RetrievalResult(rule_id=3, score=0.85, rank=2),
            RetrievalResult(rule_id=2, score=0.80, rank=3),
            RetrievalResult(rule_id=1, score=0.75, rank=4),
        ]
        
        fused = reciprocal_rank_fusion(results_a, results_b, c=60, k=5)
        
        # Calculate actual RRF scores:
        # Rule 1: 1/(60+0) + 1/(60+4) = 1/60 + 1/64 ≈ 0.03229
        # Rule 2: 1/(60+1) + 1/(60+3) = 1/61 + 1/63 ≈ 0.03226
        # Rule 3: 1/(60+2) + 1/(60+2) = 1/62 + 1/62 ≈ 0.03226
        # Rule 4: 1/(60+3) + 1/(60+1) = 1/63 + 1/61 ≈ 0.03226
        # Rule 5: 1/(60+4) + 1/(60+0) = 1/64 + 1/60 ≈ 0.03229
        # Rules 1 and 5 tie for first (0.03229)
        # Rules 2, 3, 4 tie for third (0.03226)
        
        # Top two should be rules 1 and 5 (order depends on tiebreaker)
        assert {fused[0].rule_id, fused[1].rule_id} == {1, 5}
        assert fused[0].score == pytest.approx(1/60 + 1/64, abs=1e-6)
        assert fused[1].score == pytest.approx(1/64 + 1/60, abs=1e-6)
        
        # Next three should be rules 2, 3, 4 (order depends on tiebreaker)
        assert {fused[2].rule_id, fused[3].rule_id, fused[4].rule_id} == {2, 3, 4}
        assert fused[2].score == pytest.approx(1/61 + 1/63, abs=1e-6)
    
    def test_partial_overlap(self):
        """Test RRF when channels have partial overlap."""
        # Channel A: [1, 2, 3, 4, 5]
        results_a = [
            RetrievalResult(rule_id=1, score=10.0, rank=0),
            RetrievalResult(rule_id=2, score=9.0, rank=1),
            RetrievalResult(rule_id=3, score=8.0, rank=2),
            RetrievalResult(rule_id=4, score=7.0, rank=3),
            RetrievalResult(rule_id=5, score=6.0, rank=4),
        ]
        
        # Channel B: [3, 4, 6, 7, 8] (some overlap)
        results_b = [
            RetrievalResult(rule_id=3, score=0.95, rank=0),
            RetrievalResult(rule_id=4, score=0.90, rank=1),
            RetrievalResult(rule_id=6, score=0.85, rank=2),
            RetrievalResult(rule_id=7, score=0.80, rank=3),
            RetrievalResult(rule_id=8, score=0.75, rank=4),
        ]
        
        fused = reciprocal_rank_fusion(results_a, results_b, c=60, k=5)
        
        # Rule 3: rank 2 in A, rank 0 in B = 1/62 + 1/60 = highest
        assert fused[0].rule_id == 3
        
        # Rule 4: rank 3 in A, rank 1 in B = 1/63 + 1/61
        assert fused[1].rule_id == 4
    
    def test_no_overlap(self):
        """Test RRF when channels have no overlap."""
        # Channel A: [1, 2, 3]
        results_a = [
            RetrievalResult(rule_id=1, score=10.0, rank=0),
            RetrievalResult(rule_id=2, score=9.0, rank=1),
            RetrievalResult(rule_id=3, score=8.0, rank=2),
        ]
        
        # Channel B: [4, 5, 6]
        results_b = [
            RetrievalResult(rule_id=4, score=0.95, rank=0),
            RetrievalResult(rule_id=5, score=0.90, rank=1),
            RetrievalResult(rule_id=6, score=0.85, rank=2),
        ]
        
        fused = reciprocal_rank_fusion(results_a, results_b, c=60, k=5)
        
        # All 6 rules should appear, ranked by their single-channel score
        assert len(fused) == 5  # Limited by k=5
        
        # Rules with rank 0 should be at top
        assert {fused[0].rule_id, fused[1].rule_id} == {1, 4}
    
    def test_empty_channel_a(self):
        """Test RRF when Channel A returns no results."""
        results_a = []
        
        results_b = [
            RetrievalResult(rule_id=1, score=0.95, rank=0),
            RetrievalResult(rule_id=2, score=0.90, rank=1),
            RetrievalResult(rule_id=3, score=0.85, rank=2),
        ]
        
        fused = reciprocal_rank_fusion(results_a, results_b, c=60, k=3)
        
        # Should return Channel B results only
        assert len(fused) == 3
        assert fused[0].rule_id == 1
        assert fused[1].rule_id == 2
        assert fused[2].rule_id == 3
    
    def test_empty_channel_b(self):
        """Test RRF when Channel B returns no results."""
        results_a = [
            RetrievalResult(rule_id=1, score=10.0, rank=0),
            RetrievalResult(rule_id=2, score=9.0, rank=1),
            RetrievalResult(rule_id=3, score=8.0, rank=2),
        ]
        
        results_b = []
        
        fused = reciprocal_rank_fusion(results_a, results_b, c=60, k=3)
        
        # Should return Channel A results only
        assert len(fused) == 3
        assert fused[0].rule_id == 1
        assert fused[1].rule_id == 2
        assert fused[2].rule_id == 3
    
    def test_both_channels_empty(self):
        """Test RRF when both channels return no results."""
        results_a = []
        results_b = []
        
        fused = reciprocal_rank_fusion(results_a, results_b, c=60, k=5)
        
        assert len(fused) == 0
    
    def test_k_larger_than_results(self):
        """Test RRF when k is larger than available results."""
        results_a = [
            RetrievalResult(rule_id=1, score=10.0, rank=0),
            RetrievalResult(rule_id=2, score=9.0, rank=1),
        ]
        
        results_b = [
            RetrievalResult(rule_id=3, score=0.95, rank=0),
        ]
        
        fused = reciprocal_rank_fusion(results_a, results_b, c=60, k=10)
        
        # Should return all 3 unique rules
        assert len(fused) == 3
    
    def test_different_c_values(self):
        """Test RRF with different c values."""
        results_a = [
            RetrievalResult(rule_id=1, score=10.0, rank=0),
            RetrievalResult(rule_id=2, score=9.0, rank=1),
        ]
        
        results_b = [
            RetrievalResult(rule_id=1, score=0.95, rank=0),
            RetrievalResult(rule_id=2, score=0.90, rank=1),
        ]
        
        # c = 60 (standard)
        fused_60 = reciprocal_rank_fusion(results_a, results_b, c=60, k=2)
        
        # c = 10 (more weight to rank)
        fused_10 = reciprocal_rank_fusion(results_a, results_b, c=10, k=2)
        
        # Both should have same order (perfect agreement)
        assert fused_60[0].rule_id == fused_10[0].rule_id == 1
        assert fused_60[1].rule_id == fused_10[1].rule_id == 2
        
        # But scores should be different
        assert fused_60[0].score != fused_10[0].score
        
        # With smaller c, top ranks matter more
        # c=10: 1/(10+0) + 1/(10+0) = 2/10 = 0.2
        # c=60: 1/(60+0) + 1/(60+0) = 2/60 = 0.0333...
        assert fused_10[0].score == pytest.approx(2.0 / 10, abs=1e-6)
        assert fused_60[0].score == pytest.approx(2.0 / 60, abs=1e-6)
    
    def test_score_computation(self):
        """Test exact RRF score computation."""
        # Single rule in both channels at different ranks
        results_a = [
            RetrievalResult(rule_id=1, score=10.0, rank=2),  # rank 2 in A
        ]
        
        results_b = [
            RetrievalResult(rule_id=1, score=0.85, rank=5),  # rank 5 in B
        ]
        
        fused = reciprocal_rank_fusion(results_a, results_b, c=60, k=1)
        
        # Score = 1/(60+2) + 1/(60+5) = 1/62 + 1/65
        expected_score = 1.0 / 62 + 1.0 / 65
        
        assert len(fused) == 1
        assert fused[0].rule_id == 1
        assert fused[0].score == pytest.approx(expected_score, abs=1e-9)
    
    def test_rank_field_updated(self):
        """Test that rank field is updated in fused results."""
        results_a = [
            RetrievalResult(rule_id=1, score=10.0, rank=0),
            RetrievalResult(rule_id=2, score=9.0, rank=1),
            RetrievalResult(rule_id=3, score=8.0, rank=2),
        ]
        
        results_b = [
            RetrievalResult(rule_id=1, score=0.95, rank=0),
            RetrievalResult(rule_id=2, score=0.90, rank=1),
            RetrievalResult(rule_id=3, score=0.85, rank=2),
        ]
        
        fused = reciprocal_rank_fusion(results_a, results_b, c=60, k=3)
        
        # Ranks in fused results should be 0, 1, 2
        assert fused[0].rank == 0
        assert fused[1].rank == 1
        assert fused[2].rank == 2


class TestRRFEdgeCases:
    """Test edge cases and special scenarios."""
    
    def test_single_result_per_channel(self):
        """Test with just one result per channel."""
        results_a = [RetrievalResult(rule_id=1, score=10.0, rank=0)]
        results_b = [RetrievalResult(rule_id=2, score=0.95, rank=0)]
        
        fused = reciprocal_rank_fusion(results_a, results_b, c=60, k=2)
        
        # Both should appear with equal scores (both rank 0)
        assert len(fused) == 2
        assert fused[0].score == fused[1].score == pytest.approx(1.0 / 60, abs=1e-9)
    
    def test_many_results(self):
        """Test with many results (stress test)."""
        # 100 results in each channel
        results_a = [RetrievalResult(rule_id=i, score=100-i, rank=i) for i in range(100)]
        results_b = [RetrievalResult(rule_id=i+50, score=0.9-i*0.001, rank=i) for i in range(100)]
        
        fused = reciprocal_rank_fusion(results_a, results_b, c=60, k=10)
        
        # Should return 10 results
        assert len(fused) == 10
        
        # All should have valid scores and ranks
        for result in fused:
            assert result.score > 0
            assert 0 <= result.rank < 10
    
    def test_duplicate_rule_ids_same_channel(self):
        """Test behavior when same rule appears twice in one channel (shouldn't happen, but test anyway)."""
        # This is actually an invalid input (same rule shouldn't have multiple ranks)
        # But RRF should handle it by using the last occurrence
        results_a = [
            RetrievalResult(rule_id=1, score=10.0, rank=0),
            RetrievalResult(rule_id=1, score=9.0, rank=1),  # Duplicate
        ]
        
        results_b = [
            RetrievalResult(rule_id=1, score=0.95, rank=0),
        ]
        
        fused = reciprocal_rank_fusion(results_a, results_b, c=60, k=1)
        
        # Should have rule 1 (with rank 1 from A, since it overwrites)
        assert len(fused) == 1
        assert fused[0].rule_id == 1


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
