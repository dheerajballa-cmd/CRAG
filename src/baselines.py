"""
Classical ML Baselines for CRAG-MAIDS

This module implements classical machine learning baselines (E0a):
- SVM with RBF kernel
- Random Forest
- Gaussian Naive Bayes
- AdaBoost

Models are trained on build split, hyperparameters tuned on validation,
and evaluated on test split with 3 random seeds.
"""

import numpy as np
import pandas as pd
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import json
import joblib
from sklearn.svm import SVC
from sklearn.ensemble import RandomForestClassifier, AdaBoostClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    classification_report, confusion_matrix
)
from sklearn.model_selection import GridSearchCV
import matplotlib.pyplot as plt
import seaborn as sns


def extract_vectors(df: pd.DataFrame, dataset: str, include_ips: bool = False) -> np.ndarray:
    """
    Extract feature vectors from split DataFrame.
    
    Args:
        df: Split DataFrame with raw features
        dataset: 'bot' or 'ton' (for loading scaler)
        include_ips: Whether to include IP features (for E0b test only)
    
    Returns:
        Feature matrix (n_samples, n_features)
    """
    # Import here to avoid circular dependency
    from src.features import to_vector, load_scaler, FeatureConfig
    
    # Load scaler for this dataset
    scaler = load_scaler(f'data/processed/scaler_{dataset}.joblib')
    config = FeatureConfig()
    
    # Generate vectors for each row
    vectors = []
    for idx, row in df.iterrows():
        vec = to_vector(row, scaler, config, include_ips=include_ips)
        vectors.append(vec)
    
    return np.vstack(vectors)


def extract_labels(df: pd.DataFrame) -> np.ndarray:
    """
    Extract labels from split DataFrame.
    
    Args:
        df: Split DataFrame with 'Attack' column
    
    Returns:
        Label array (n_samples,) as numpy array
    """
    # Convert to numpy array to avoid Arrow array issues with sklearn
    return df['Attack'].to_numpy(dtype=str)


def train_svm(X_train: np.ndarray, y_train: np.ndarray,
              X_val: np.ndarray, y_val: np.ndarray,
              random_state: int = 42) -> SVC:
    """
    Train SVM with RBF kernel, tuning hyperparameters on validation.
    
    Args:
        X_train: Training features
        y_train: Training labels
        X_val: Validation features
        y_val: Validation labels
        random_state: Random seed
    
    Returns:
        Trained SVM model
    """
    param_grid = {
        'C': [1, 10, 100],
        'gamma': ['scale', 0.01, 0.1]
    }
    
    svm = SVC(kernel='rbf', random_state=random_state)
    
    # Grid search on validation set
    grid_search = GridSearchCV(
        svm, param_grid, cv=3, scoring='f1_macro',
        n_jobs=-1, verbose=0
    )
    
    grid_search.fit(X_train, y_train)
    
    print(f"  SVM best params: {grid_search.best_params_}")
    
    return grid_search.best_estimator_


def train_random_forest(X_train: np.ndarray, y_train: np.ndarray,
                        X_val: np.ndarray, y_val: np.ndarray,
                        random_state: int = 42,
                        n_estimators: int = 300) -> RandomForestClassifier:
    """
    Train Random Forest, tuning max_depth on validation.
    
    Args:
        X_train: Training features
        y_train: Training labels
        X_val: Validation features
        y_val: Validation labels
        random_state: Random seed
        n_estimators: Number of trees
    
    Returns:
        Trained Random Forest model
    """
    param_grid = {
        'max_depth': [None, 20]
    }
    
    rf = RandomForestClassifier(
        n_estimators=n_estimators,
        random_state=random_state,
        n_jobs=-1
    )
    
    # Grid search on validation set
    grid_search = GridSearchCV(
        rf, param_grid, cv=3, scoring='f1_macro',
        n_jobs=-1, verbose=0
    )
    
    grid_search.fit(X_train, y_train)
    
    print(f"  RF best params: {grid_search.best_params_}")
    
    return grid_search.best_estimator_


def train_naive_bayes(X_train: np.ndarray, y_train: np.ndarray) -> GaussianNB:
    """
    Train Gaussian Naive Bayes (no hyperparameters to tune).
    
    Args:
        X_train: Training features
        y_train: Training labels
    
    Returns:
        Trained Naive Bayes model
    """
    nb = GaussianNB()
    nb.fit(X_train, y_train)
    return nb


def train_adaboost(X_train: np.ndarray, y_train: np.ndarray,
                   random_state: int = 42,
                   n_estimators: int = 200) -> AdaBoostClassifier:
    """
    Train AdaBoost (no hyperparameters to tune per plan).
    
    Args:
        X_train: Training features
        y_train: Training labels
        random_state: Random seed
        n_estimators: Number of estimators
    
    Returns:
        Trained AdaBoost model
    """
    ada = AdaBoostClassifier(
        n_estimators=n_estimators,
        random_state=random_state
    )
    ada.fit(X_train, y_train)
    return ada


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray,
                   classes: List[str]) -> Dict:
    """
    Compute comprehensive metrics for multi-class classification.
    
    Args:
        y_true: True labels
        y_pred: Predicted labels
        classes: List of class names
    
    Returns:
        Dictionary with accuracy, macro P/R/F1, per-class F1, benign FPR, attack miss rate
    """
    # Basic metrics
    accuracy = accuracy_score(y_true, y_pred)
    precision_macro = precision_score(y_true, y_pred, average='macro', zero_division=0)
    recall_macro = recall_score(y_true, y_pred, average='macro', zero_division=0)
    f1_macro = f1_score(y_true, y_pred, average='macro', zero_division=0)
    
    # Per-class F1
    f1_per_class = f1_score(y_true, y_pred, average=None, zero_division=0, labels=classes)
    per_class_f1 = {cls: f1 for cls, f1 in zip(classes, f1_per_class)}
    
    # Benign FPR (false positive rate)
    # FPR = FP / (FP + TN)
    # For multi-class: benign predicted as attack / total actual benign
    benign_mask = (y_true == 'Benign')
    if benign_mask.sum() > 0:
        benign_fp = ((y_true == 'Benign') & (y_pred != 'Benign')).sum()
        benign_fpr = benign_fp / benign_mask.sum()
    else:
        benign_fpr = 0.0
    
    # Attack miss rate (false negative rate)
    # Miss rate = FN / (FN + TP)
    # For multi-class: attack predicted as benign / total actual attacks
    attack_mask = (y_true != 'Benign')
    if attack_mask.sum() > 0:
        attack_fn = ((y_true != 'Benign') & (y_pred == 'Benign')).sum()
        attack_miss_rate = attack_fn / attack_mask.sum()
    else:
        attack_miss_rate = 0.0
    
    return {
        'accuracy': float(accuracy),
        'precision_macro': float(precision_macro),
        'recall_macro': float(recall_macro),
        'f1_macro': float(f1_macro),
        'per_class_f1': per_class_f1,
        'benign_fpr': float(benign_fpr),
        'attack_miss_rate': float(attack_miss_rate)
    }


def aggregate_metrics(metrics_list: List[Dict]) -> Dict:
    """
    Aggregate metrics across multiple seeds (mean ± std).
    
    Args:
        metrics_list: List of metric dictionaries from different seeds
    
    Returns:
        Dictionary with mean and std for each metric
    """
    # Extract scalar metrics
    scalar_keys = ['accuracy', 'precision_macro', 'recall_macro', 'f1_macro',
                   'benign_fpr', 'attack_miss_rate']
    
    aggregated = {}
    
    for key in scalar_keys:
        values = [m[key] for m in metrics_list]
        aggregated[f'{key}_mean'] = float(np.mean(values))
        aggregated[f'{key}_std'] = float(np.std(values))
    
    # Aggregate per-class F1
    classes = list(metrics_list[0]['per_class_f1'].keys())
    per_class_aggregated = {}
    
    for cls in classes:
        values = [m['per_class_f1'][cls] for m in metrics_list]
        per_class_aggregated[cls] = {
            'mean': float(np.mean(values)),
            'std': float(np.std(values))
        }
    
    aggregated['per_class_f1'] = per_class_aggregated
    
    return aggregated


def plot_confusion_matrix(y_true: np.ndarray, y_pred: np.ndarray,
                         classes: List[str], save_path: Path,
                         title: str = "Confusion Matrix"):
    """
    Plot and save confusion matrix.
    
    Args:
        y_true: True labels
        y_pred: Predicted labels
        classes: List of class names
        save_path: Path to save figure
        title: Plot title
    """
    cm = confusion_matrix(y_true, y_pred, labels=classes)
    
    plt.figure(figsize=(10, 8))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues',
                xticklabels=classes, yticklabels=classes)
    plt.title(title, fontsize=14, fontweight='bold')
    plt.ylabel('True Label', fontsize=12)
    plt.xlabel('Predicted Label', fontsize=12)
    plt.xticks(rotation=45, ha='right')
    plt.yticks(rotation=0)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()
    
    print(f"  Saved confusion matrix: {save_path}")


def plot_feature_importance(model: RandomForestClassifier,
                           feature_names: List[str],
                           save_path: Path,
                           title: str = "Feature Importances",
                           top_k: int = 10):
    """
    Plot and save feature importances for Random Forest.
    
    Args:
        model: Trained Random Forest model
        feature_names: List of feature names
        save_path: Path to save figure
        title: Plot title
        top_k: Number of top features to show
    """
    importances = model.feature_importances_
    indices = np.argsort(importances)[::-1][:top_k]
    
    plt.figure(figsize=(10, 6))
    plt.bar(range(top_k), importances[indices], color='steelblue', alpha=0.8)
    plt.xticks(range(top_k), [feature_names[i] for i in indices], rotation=45, ha='right')
    plt.xlabel('Feature', fontsize=12)
    plt.ylabel('Importance', fontsize=12)
    plt.title(title, fontsize=14, fontweight='bold')
    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()
    
    print(f"  Saved feature importances: {save_path}")
    
    # Return top features for verification
    top_features = [(feature_names[i], importances[i]) for i in indices]
    return top_features


def get_feature_names(include_ips: bool = False) -> List[str]:
    """
    Get feature names for the vector representation.
    
    Args:
        include_ips: Whether IP features are included
    
    Returns:
        List of feature names
    """
    # Base numeric features (9)
    numeric = [
        'IN_BYTES_log', 'OUT_BYTES_log', 'IN_PKTS_log', 'OUT_PKTS_log',
        'DURATION_log', 'SRC_DST_IAT_log', 'DST_SRC_IAT_log',
        'SRC_DST_THROUGHPUT_log', 'DST_SRC_THROUGHPUT_log'
    ]
    
    # Protocol one-hot (4)
    protocol = ['PROTO_TCP', 'PROTO_UDP', 'PROTO_ICMP', 'PROTO_OTHER']
    
    # Port features (11)
    port_services = ['PORT_FTP', 'PORT_SSH', 'PORT_TELNET', 'PORT_DNS',
                     'PORT_HTTP', 'PORT_HTTPS', 'PORT_MQTT', 'PORT_8080']
    port_ranges = ['PORT_WELLKNOWN', 'PORT_REGISTERED', 'PORT_DYNAMIC']
    port = port_services + port_ranges
    
    # TCP flags (8)
    tcp_flags = ['FLAG_FIN', 'FLAG_SYN', 'FLAG_RST', 'FLAG_PSH',
                 'FLAG_ACK', 'FLAG_URG', 'FLAG_ECE', 'FLAG_CWR']
    
    features = numeric + protocol + port + tcp_flags
    
    if include_ips:
        # IP octets (8)
        ip_features = ['SRC_IP_OCT1', 'SRC_IP_OCT2', 'SRC_IP_OCT3', 'SRC_IP_OCT4',
                      'DST_IP_OCT1', 'DST_IP_OCT2', 'DST_IP_OCT3', 'DST_IP_OCT4']
        features = features + ip_features
    
    return features


def save_model(model, path: Path):
    """Save model to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, path)
    print(f"  Saved model: {path}")


def load_model(path: Path):
    """Load model from disk."""
    return joblib.load(path)


def save_metrics(metrics: Dict, path: Path):
    """Save metrics to JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w') as f:
        json.dump(metrics, f, indent=2)
    print(f"  Saved metrics: {path}")


def load_metrics(path: Path) -> Dict:
    """Load metrics from JSON."""
    with open(path, 'r') as f:
        return json.load(f)
