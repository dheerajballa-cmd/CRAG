"""
Retrieval Module for CRAG-MAIDS

Provides retrieval functions for:
- Channel A: Numeric vector search (FAISS IndexFlatL2)
- Channel B: Text embedding search (FAISS IndexFlatIP)
- Hybrid: RRF fusion of both channels

Used in Phase 6 (E2, E3) and Phase 7 (E4, E5, CRAG)
"""

from typing import List, Dict, Tuple
import numpy as np
from dataclasses import dataclass


@dataclass
class RetrievalResult:
    """A single retrieval result."""
    rule_id: int
    score: float  # Cosine similarity (B) or distance (A) or RRF score (hybrid)
    rank: int     # Position in results (0-indexed)


def retrieve_channel_a(
    library,
    query_vector: np.ndarray,
    k: int = 20
) -> List[RetrievalResult]:
    """
    Retrieve top-k rules using Channel A (numeric vectors).
    
    Uses FAISS IndexFlatL2 for exact L2 distance search.
    Lower distance = more similar.
    
    Args:
        library: StructuredExperienceLibrary with numeric_index
        query_vector: Numeric feature vector (32-dim)
        k: Number of results to retrieve
    
    Returns:
        List of RetrievalResult sorted by distance (ascending)
    """
    if library.size() == 0:
        return []
    
    # Search numeric index
    results = library.search_numeric(query_vector, k=k)
    
    # Convert to RetrievalResult
    retrieval_results = []
    for rank, result in enumerate(results):
        retrieval_results.append(RetrievalResult(
            rule_id=result['rule_id'],
            score=result['distance'],  # L2 distance (lower = better)
            rank=rank
        ))
    
    return retrieval_results


def retrieve_channel_b(
    library,
    query_json: str,
    k: int = 20
) -> List[RetrievalResult]:
    """
    Retrieve top-k rules using Channel B (text embeddings).
    
    Uses FAISS IndexFlatIP for cosine similarity search.
    Higher score = more similar.
    
    Args:
        library: StructuredExperienceLibrary with text_index
        query_json: JSON string of query flow
        k: Number of results to retrieve
    
    Returns:
        List of RetrievalResult sorted by cosine similarity (descending)
    """
    if library.size() == 0:
        return []
    
    # Search text index
    results = library.search_text(query_json, k=k)
    
    # Convert to RetrievalResult
    retrieval_results = []
    for rank, result in enumerate(results):
        retrieval_results.append(RetrievalResult(
            rule_id=result['rule_id'],
            score=result['score'],  # Cosine similarity (higher = better)
            rank=rank
        ))
    
    return retrieval_results


def reciprocal_rank_fusion(
    results_a: List[RetrievalResult],
    results_b: List[RetrievalResult],
    c: int = 60,
    k: int = 5
) -> List[RetrievalResult]:
    """
    Fuse results from two channels using Reciprocal Rank Fusion (RRF).
    
    RRF formula: score(rule) = sum_over_channels( 1 / (c + rank) )
    
    Where:
    - c = 60 (standard constant)
    - rank = position in that channel's ranking (0-indexed)
    
    Higher RRF score = better (rule appears high in multiple channels)
    
    Args:
        results_a: Results from Channel A
        results_b: Results from Channel B
        c: RRF constant (default: 60)
        k: Number of final results to return
    
    Returns:
        List of RetrievalResult sorted by RRF score (descending)
    """
    # Collect all unique rule IDs
    rule_ids = set()
    for result in results_a:
        rule_ids.add(result.rule_id)
    for result in results_b:
        rule_ids.add(result.rule_id)
    
    # Create rank lookup for each channel
    rank_a = {r.rule_id: r.rank for r in results_a}
    rank_b = {r.rule_id: r.rank for r in results_b}
    
    # Compute RRF scores
    rrf_scores = {}
    for rule_id in rule_ids:
        score = 0.0
        
        # Add contribution from Channel A (if present)
        if rule_id in rank_a:
            score += 1.0 / (c + rank_a[rule_id])
        
        # Add contribution from Channel B (if present)
        if rule_id in rank_b:
            score += 1.0 / (c + rank_b[rule_id])
        
        rrf_scores[rule_id] = score
    
    # Sort by RRF score (descending) and take top-k
    sorted_rules = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)
    
    # Convert to RetrievalResult
    results = []
    for rank, (rule_id, score) in enumerate(sorted_rules[:k]):
        results.append(RetrievalResult(
            rule_id=rule_id,
            score=score,
            rank=rank
        ))
    
    return results


def retrieve_hybrid(
    library,
    query_vector: np.ndarray,
    query_json: str,
    k_retrieve: int = 20,
    k_final: int = 5,
    c: int = 60
) -> List[RetrievalResult]:
    """
    Retrieve using hybrid approach: RRF fusion of Channel A and B.
    
    1. Retrieve top-k_retrieve from Channel A (numeric)
    2. Retrieve top-k_retrieve from Channel B (text)
    3. Fuse using RRF to get top-k_final
    
    Args:
        library: StructuredExperienceLibrary
        query_vector: Numeric feature vector (32-dim)
        query_json: JSON string of query flow
        k_retrieve: Number to retrieve from each channel (default: 20)
        k_final: Number of final fused results (default: 5)
        c: RRF constant (default: 60)
    
    Returns:
        List of RetrievalResult sorted by RRF score (descending)
    """
    # Retrieve from both channels
    results_a = retrieve_channel_a(library, query_vector, k=k_retrieve)
    results_b = retrieve_channel_b(library, query_json, k=k_retrieve)
    
    # Fuse with RRF
    fused_results = reciprocal_rank_fusion(results_a, results_b, c=c, k=k_final)
    
    return fused_results


def compute_retrieval_metrics(
    retrieved_rules: List[RetrievalResult],
    library,
    true_label: str,
    k: int = 5
) -> Dict[str, float]:
    """
    Compute retrieval metrics for a single query.
    
    A rule is "relevant" if rule.predicts == true_label
    
    Metrics:
    - Precision@k: fraction of top-k that are relevant
    - Hit@k: 1 if any top-k is relevant, 0 otherwise
    - MRR: 1 / rank of first relevant (0 if none)
    
    Args:
        retrieved_rules: List of retrieval results
        library: StructuredExperienceLibrary to get rule info
        true_label: True class label for the query
        k: Cutoff for precision and hit (default: 5)
    
    Returns:
        Dict with 'precision_at_k', 'hit_at_k', 'mrr'
    """
    if not retrieved_rules:
        return {
            'precision_at_k': 0.0,
            'hit_at_k': 0.0,
            'mrr': 0.0
        }
    
    # Check relevance for each result
    relevant = []
    for result in retrieved_rules[:k]:
        entry = library.get_entry(result.rule_id)
        if entry:
            is_relevant = (entry.rule.predicts == true_label)
            relevant.append(is_relevant)
        else:
            relevant.append(False)
    
    # Precision@k
    if relevant:
        precision_at_k = sum(relevant) / len(relevant)
    else:
        precision_at_k = 0.0
    
    # Hit@k
    hit_at_k = 1.0 if any(relevant) else 0.0
    
    # MRR (Mean Reciprocal Rank)
    mrr = 0.0
    for rank, is_relevant in enumerate(relevant):
        if is_relevant:
            mrr = 1.0 / (rank + 1)
            break
    
    return {
        'precision_at_k': precision_at_k,
        'hit_at_k': hit_at_k,
        'mrr': mrr
    }


def evaluate_retrieval_on_validation(
    library,
    val_df,
    scaler,
    k_retrieve: int = 20,
    k_values: List[int] = [3, 5, 10]
) -> Dict:
    """
    Evaluate retrieval performance on validation set.
    
    Computes metrics for:
    - Channel A only
    - Channel B only  
    - Hybrid (RRF fusion)
    
    For each k in k_values.
    
    Args:
        library: StructuredExperienceLibrary (frozen from Phase 5)
        val_df: Validation DataFrame
        scaler: Fitted StandardScaler
        k_retrieve: Number to retrieve per channel (default: 20)
        k_values: List of k values to evaluate (default: [3, 5, 10])
    
    Returns:
        Dict with metrics for each mode and k value
    """
    from src.features import to_vector
    from src.prompts import format_flow_to_json
    
    results = {
        'channel_a': {k: {'precision': [], 'hit': [], 'mrr': []} for k in k_values},
        'channel_b': {k: {'precision': [], 'hit': [], 'mrr': []} for k in k_values},
        'hybrid': {k: {'precision': [], 'hit': [], 'mrr': []} for k in k_values}
    }
    
    for idx, row in val_df.iterrows():
        true_label = row['Attack']
        
        # Get query representations
        query_vector = to_vector(row, scaler)
        flow_dict = row.to_dict()
        query_json = format_flow_to_json(flow_dict)
        
        # Retrieve from each channel
        results_a = retrieve_channel_a(library, query_vector, k=k_retrieve)
        results_b = retrieve_channel_b(library, query_json, k=k_retrieve)
        
        # Evaluate each k value
        for k in k_values:
            # Channel A
            metrics_a = compute_retrieval_metrics(results_a, library, true_label, k=k)
            results['channel_a'][k]['precision'].append(metrics_a['precision_at_k'])
            results['channel_a'][k]['hit'].append(metrics_a['hit_at_k'])
            results['channel_a'][k]['mrr'].append(metrics_a['mrr'])
            
            # Channel B
            metrics_b = compute_retrieval_metrics(results_b, library, true_label, k=k)
            results['channel_b'][k]['precision'].append(metrics_b['precision_at_k'])
            results['channel_b'][k]['hit'].append(metrics_b['hit_at_k'])
            results['channel_b'][k]['mrr'].append(metrics_b['mrr'])
            
            # Hybrid
            results_hybrid = reciprocal_rank_fusion(results_a, results_b, c=60, k=k)
            metrics_hybrid = compute_retrieval_metrics(results_hybrid, library, true_label, k=k)
            results['hybrid'][k]['precision'].append(metrics_hybrid['precision_at_k'])
            results['hybrid'][k]['hit'].append(metrics_hybrid['hit_at_k'])
            results['hybrid'][k]['mrr'].append(metrics_hybrid['mrr'])
    
    # Compute means
    summary = {
        'channel_a': {},
        'channel_b': {},
        'hybrid': {}
    }
    
    for mode in ['channel_a', 'channel_b', 'hybrid']:
        for k in k_values:
            summary[mode][f'k_{k}'] = {
                'precision_at_k': np.mean(results[mode][k]['precision']),
                'hit_at_k': np.mean(results[mode][k]['hit']),
                'mrr': np.mean(results[mode][k]['mrr'])
            }
    
    return summary
