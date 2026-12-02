#!/usr/bin/env python3
"""
Evaluation and Statistical Analysis Module (Phase 9)

Provides statistical evaluation functions:
- Bootstrap confidence intervals for macro F1
- McNemar's test for comparing consecutive ladder steps
- Error analysis utilities

Usage:
    from src.evaluate import bootstrap_ci, mcnemar_test
"""

import numpy as np
import pandas as pd
from typing import Tuple, Dict, List
from scipy import stats
from sklearn.metrics import f1_score, precision_recall_fscore_support
from sklearn.metrics import confusion_matrix


def bootstrap_ci(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    metric: str = 'f1_macro',
    n_bootstraps: int = 1000,
    confidence_level: float = 0.95,
    seed: int = 42
) -> Dict:
    """
    Compute bootstrap confidence interval for a metric.
    
    Args:
        y_true: True labels
        y_pred: Predicted labels
        metric: Metric to compute ('f1_macro', 'accuracy', 'precision_macro', 'recall_macro')
        n_bootstraps: Number of bootstrap samples
        confidence_level: Confidence level (default: 0.95 for 95% CI)
        seed: Random seed
    
    Returns:
        Dict with:
        - point_estimate: Original metric value
        - ci_low: Lower bound of CI
        - ci_high: Upper bound of CI
        - std: Standard deviation of bootstrap distribution
    """
    rng = np.random.RandomState(seed)
    n_samples = len(y_true)
    
    # Compute point estimate
    if metric == 'f1_macro':
        point_estimate = f1_score(y_true, y_pred, average='macro', zero_division=0)
    elif metric == 'accuracy':
        point_estimate = (y_true == y_pred).mean()
    elif metric == 'precision_macro':
        point_estimate = precision_recall_fscore_support(
            y_true, y_pred, average='macro', zero_division=0
        )[0]
    elif metric == 'recall_macro':
        point_estimate = precision_recall_fscore_support(
            y_true, y_pred, average='macro', zero_division=0
        )[1]
    else:
        raise ValueError(f"Unknown metric: {metric}")
    
    # Bootstrap
    bootstrap_scores = []
    
    for _ in range(n_bootstraps):
        # Resample with replacement
        indices = rng.choice(n_samples, size=n_samples, replace=True)
        y_true_boot = y_true[indices]
        y_pred_boot = y_pred[indices]
        
        # Compute metric on bootstrap sample
        if metric == 'f1_macro':
            score = f1_score(y_true_boot, y_pred_boot, average='macro', zero_division=0)
        elif metric == 'accuracy':
            score = (y_true_boot == y_pred_boot).mean()
        elif metric == 'precision_macro':
            score = precision_recall_fscore_support(
                y_true_boot, y_pred_boot, average='macro', zero_division=0
            )[0]
        elif metric == 'recall_macro':
            score = precision_recall_fscore_support(
                y_true_boot, y_pred_boot, average='macro', zero_division=0
            )[1]
        
        bootstrap_scores.append(score)
    
    bootstrap_scores = np.array(bootstrap_scores)
    
    # Compute CI
    alpha = 1 - confidence_level
    ci_low = np.percentile(bootstrap_scores, 100 * alpha / 2)
    ci_high = np.percentile(bootstrap_scores, 100 * (1 - alpha / 2))
    
    return {
        'point_estimate': float(point_estimate),
        'ci_low': float(ci_low),
        'ci_high': float(ci_high),
        'std': float(bootstrap_scores.std()),
        'n_bootstraps': n_bootstraps,
        'confidence_level': confidence_level
    }


def mcnemar_test(
    y_true: np.ndarray,
    y_pred1: np.ndarray,
    y_pred2: np.ndarray,
    continuity: bool = True
) -> Dict:
    """
    Perform McNemar's test to compare two classifiers on the same test set.
    
    Tests whether the two classifiers have significantly different error rates.
    
    Args:
        y_true: True labels
        y_pred1: Predictions from classifier 1
        y_pred2: Predictions from classifier 2
        continuity: Apply continuity correction (default: True)
    
    Returns:
        Dict with:
        - statistic: McNemar's test statistic
        - p_value: Two-tailed p-value
        - significant: True if p < 0.05
        - n_01: Number of flows where classifier 1 wrong, classifier 2 correct
        - n_10: Number of flows where classifier 1 correct, classifier 2 wrong
    """
    # Build contingency table
    # Rows: classifier 1 (wrong=0, correct=1)
    # Cols: classifier 2 (wrong=0, correct=1)
    
    correct1 = (y_pred1 == y_true).astype(int)
    correct2 = (y_pred2 == y_true).astype(int)
    
    # Count disagreements
    n_00 = np.sum((correct1 == 0) & (correct2 == 0))  # Both wrong
    n_01 = np.sum((correct1 == 0) & (correct2 == 1))  # 1 wrong, 2 correct
    n_10 = np.sum((correct1 == 1) & (correct2 == 0))  # 1 correct, 2 wrong
    n_11 = np.sum((correct1 == 1) & (correct2 == 1))  # Both correct
    
    # McNemar's test focuses on disagreements (n_01 and n_10)
    # H0: n_01 = n_10 (no difference in error rates)
    
    # Build contingency table for scipy
    table = np.array([[n_00, n_01], [n_10, n_11]])
    
    # Perform test
    result = stats.contingency.mcnemar(table, correction=continuity)
    
    return {
        'statistic': float(result.statistic),
        'p_value': float(result.pvalue),
        'significant': result.pvalue < 0.05,
        'n_00': int(n_00),
        'n_01': int(n_01),
        'n_10': int(n_10),
        'n_11': int(n_11),
        'contingency_table': table.tolist()
    }


def per_class_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    labels: List[str] = None
) -> pd.DataFrame:
    """
    Compute per-class precision, recall, F1.
    
    Args:
        y_true: True labels
        y_pred: Predicted labels
        labels: List of class labels (optional, inferred if not provided)
    
    Returns:
        DataFrame with columns: class, precision, recall, f1, support
    """
    if labels is None:
        labels = sorted(list(set(y_true) | set(y_pred)))
    
    precision, recall, f1, support = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, zero_division=0
    )
    
    df = pd.DataFrame({
        'class': labels,
        'precision': precision,
        'recall': recall,
        'f1': f1,
        'support': support
    })
    
    return df


def compute_confusion_matrix(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    labels: List[str] = None
) -> pd.DataFrame:
    """
    Compute confusion matrix as DataFrame.
    
    Args:
        y_true: True labels
        y_pred: Predicted labels
        labels: List of class labels (optional, inferred if not provided)
    
    Returns:
        DataFrame with true labels as rows, predicted labels as columns
    """
    if labels is None:
        labels = sorted(list(set(y_true) | set(y_pred)))
    
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    
    df = pd.DataFrame(
        cm,
        index=pd.Index(labels, name='True'),
        columns=pd.Index(labels, name='Predicted')
    )
    
    return df


def compare_confusion_matrices(
    y_true: np.ndarray,
    y_pred1: np.ndarray,
    y_pred2: np.ndarray,
    labels: List[str] = None,
    name1: str = "Config 1",
    name2: str = "Config 2"
) -> Dict:
    """
    Compare confusion matrices of two configurations.
    
    Args:
        y_true: True labels
        y_pred1: Predictions from configuration 1
        y_pred2: Predictions from configuration 2
        labels: List of class labels
        name1: Name of configuration 1
        name2: Name of configuration 2
    
    Returns:
        Dict with:
        - cm1: Confusion matrix for config 1
        - cm2: Confusion matrix for config 2
        - diff: Difference matrix (cm2 - cm1)
        - improvements: List of (true_class, pred_class) pairs where cm2 > cm1
        - regressions: List of (true_class, pred_class) pairs where cm2 < cm1
    """
    if labels is None:
        labels = sorted(list(set(y_true) | set(y_pred1) | set(y_pred2)))
    
    cm1 = compute_confusion_matrix(y_true, y_pred1, labels)
    cm2 = compute_confusion_matrix(y_true, y_pred2, labels)
    
    # Compute difference
    diff = cm2 - cm1
    
    # Find improvements and regressions (off-diagonal only)
    improvements = []
    regressions = []
    
    for true_label in labels:
        for pred_label in labels:
            if true_label == pred_label:
                continue  # Skip diagonal (correct predictions)
            
            delta = diff.loc[true_label, pred_label]
            
            if delta < 0:  # Fewer errors in cm2
                improvements.append({
                    'true_class': true_label,
                    'pred_class': pred_label,
                    'delta': int(delta),
                    'cm1': int(cm1.loc[true_label, pred_label]),
                    'cm2': int(cm2.loc[true_label, pred_label])
                })
            elif delta > 0:  # More errors in cm2
                regressions.append({
                    'true_class': true_label,
                    'pred_class': pred_label,
                    'delta': int(delta),
                    'cm1': int(cm1.loc[true_label, pred_label]),
                    'cm2': int(cm2.loc[true_label, pred_label])
                })
    
    return {
        'name1': name1,
        'name2': name2,
        'cm1': cm1,
        'cm2': cm2,
        'diff': diff,
        'improvements': sorted(improvements, key=lambda x: x['delta']),
        'regressions': sorted(regressions, key=lambda x: -x['delta'])
    }


def benign_fpr(y_true: np.ndarray, y_pred: np.ndarray, benign_label: str = 'Benign') -> float:
    """
    Compute False Positive Rate for benign class.
    
    FPR = (benign flows predicted as attack) / (total benign flows)
    
    Args:
        y_true: True labels
        y_pred: Predicted labels
        benign_label: Label for benign class
    
    Returns:
        False positive rate (0 to 1)
    """
    benign_mask = (y_true == benign_label)
    
    if benign_mask.sum() == 0:
        return 0.0
    
    false_positives = ((y_true == benign_label) & (y_pred != benign_label)).sum()
    total_benign = benign_mask.sum()
    
    return float(false_positives / total_benign)


def attack_miss_rate(y_true: np.ndarray, y_pred: np.ndarray, benign_label: str = 'Benign') -> float:
    """
    Compute miss rate for attack flows.
    
    Miss rate = (attack flows predicted as benign) / (total attack flows)
    
    Args:
        y_true: True labels
        y_pred: Predicted labels
        benign_label: Label for benign class
    
    Returns:
        Attack miss rate (0 to 1)
    """
    attack_mask = (y_true != benign_label)
    
    if attack_mask.sum() == 0:
        return 0.0
    
    misses = ((y_true != benign_label) & (y_pred == benign_label)).sum()
    total_attacks = attack_mask.sum()
    
    return float(misses / total_attacks)
