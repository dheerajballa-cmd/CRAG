"""
MA-IDS Pipeline Implementation (Phase 4)

This module implements the Phase 1 build loop for the Experience Library:
1. Stream build flows in fixed seed order
2. Retrieve top-1 similar error from Experience Library
3. Classify with rule injection (if cosine >= tau)
4. Call Error Analysis Agent on mistakes
5. Add new rules to library immediately

The build loop produces:
- Populated Experience Library with error correction rules
- Learning curve showing F1 improvement over time
- Build log with per-flow predictions and retrievals
"""

import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import pandas as pd
import numpy as np
from tqdm import tqdm
from sklearn.metrics import f1_score, accuracy_score, precision_recall_fscore_support

from src.library import ExperienceLibrary
from src.llm import LLMClient
from src.prompts import (
    get_zeroshot_classification_prompt,
    get_error_analysis_prompt,
    format_flow_to_json,
    ClassificationOutput,
    ErrorAnalysisOutput
)


class MAIDSPipeline:
    """
    Multi-Agent Intrusion Detection System pipeline with Experience Library.
    
    Implements the build-classify-analyze loop:
    - Retrieve similar past errors
    - Inject correction rules into classification prompt
    - Analyze new errors and add to library
    """
    
    def __init__(
        self,
        llm_client: LLMClient,
        library: ExperienceLibrary,
        classes: List[str],
        dataset_name: str = "unknown",
        tau: float = 0.7,
        enable_error_analysis: bool = True,
        rolling_window: int = 500
    ):
        """
        Initialize MA-IDS pipeline.
        
        Args:
            llm_client: LLM client for classification and error analysis
            library: Experience Library for storing/retrieving rules
            classes: Valid class names for classification
            dataset_name: Dataset name for context
            tau: Cosine similarity threshold for rule injection
            enable_error_analysis: Whether to call Error Analysis Agent
            rolling_window: Window size for rolling F1 calculation
        """
        self.llm = llm_client
        self.library = library
        self.classes = classes
        self.dataset_name = dataset_name
        self.tau = tau
        self.enable_error_analysis = enable_error_analysis
        self.rolling_window = rolling_window
        
        # Build log
        self.build_log: List[Dict] = []
        
    def classify_flow(
        self,
        flow: Dict,
        retrieved_rule: Optional[str] = None,
        cosine_sim: Optional[float] = None
    ) -> Tuple[str, str, str]:
        """
        Classify a single flow with optional rule injection.
        
        Args:
            flow: Flow dictionary with features
            retrieved_rule: Retrieved correction rule (if any)
            cosine_sim: Cosine similarity score (if retrieved)
        
        Returns:
            Tuple of (predicted_label, reason, evidence)
        """
        # Format flow to JSON
        flow_json = format_flow_to_json(flow)
        
        # Build base prompt
        base_prompt = get_zeroshot_classification_prompt(
            flow_json=flow_json,
            classes=self.classes,
            dataset_name=self.dataset_name
        )
        
        # Inject rule if similarity >= tau
        if retrieved_rule and cosine_sim and cosine_sim >= self.tau:
            rule_injection = f"""
CORRECTION RULE (from past similar error, cosine similarity = {cosine_sim:.3f}):
{retrieved_rule}

This rule was learned from a previous misclassification. Consider it when making your decision.
"""
            # Insert after the flow JSON section
            prompt = base_prompt.replace(
                "ANALYSIS STEPS:",
                rule_injection + "\nANALYSIS STEPS:"
            )
        else:
            prompt = base_prompt
        
        # Call LLM
        messages = [{"role": "user", "content": prompt}]
        output = self.llm.chat_json(
            messages=messages,
            response_model=ClassificationOutput,
            max_retries_on_validation_error=1
        )
        
        # Handle validation failure
        if isinstance(output, dict) and "error" in output:
            # Default to first class on failure
            return self.classes[0], "Classification failed", "N/A"
        
        return output.label, output.reason, output.evidence
    
    def analyze_error(
        self,
        flow: Dict,
        predicted_label: str,
        true_label: str,
        retrieved_rule: Optional[str] = None
    ) -> Optional[str]:
        """
        Call Error Analysis Agent to generate correction rule.
        
        Args:
            flow: Misclassified flow
            predicted_label: Wrong prediction
            true_label: Correct label
            retrieved_rule: Rule that was retrieved (if any)
        
        Returns:
            Generated correction rule, or None on failure
        """
        if not self.enable_error_analysis:
            return None
        
        # Format flow to JSON
        flow_json = format_flow_to_json(flow)
        
        # Generate error analysis prompt
        prompt = get_error_analysis_prompt(
            flow_json=flow_json,
            predicted_label=predicted_label,
            true_label=true_label,
            existing_rule=retrieved_rule,
            dataset_name=self.dataset_name
        )
        
        # Call LLM
        messages = [{"role": "user", "content": prompt}]
        output = self.llm.chat_json(
            messages=messages,
            response_model=ErrorAnalysisOutput,
            max_retries_on_validation_error=1
        )
        
        # Handle validation failure
        if isinstance(output, dict) and "error" in output:
            return None
        
        return output.rule
    
    def build_library(
        self,
        build_df: pd.DataFrame,
        label_col: str = "Attack",
        verbose: bool = True
    ) -> Dict:
        """
        Build Experience Library by streaming build flows.
        
        Args:
            build_df: Build split DataFrame
            label_col: Column name for true labels
            verbose: Whether to show progress bar
        
        Returns:
            Dict with build statistics and learning curve
        """
        n_flows = len(build_df)
        predictions = []
        true_labels = []
        
        # Rolling F1 tracking
        rolling_f1s = []
        
        iterator = tqdm(build_df.iterrows(), total=n_flows, desc="Building library") \
                   if verbose else build_df.iterrows()
        
        for idx, row in iterator:
            # Use original_index if available (from limited sampling), otherwise use DataFrame index
            if 'original_index' in row:
                flow_id = row['original_index']
            else:
                flow_id = idx
            true_label = row[label_col]
            
            # Convert row to dict
            flow_dict = row.to_dict()
            
            # Retrieve top-1 similar error
            retrieved_entry = None
            retrieved_rule = None
            cosine_sim = None
            
            if self.library.size() > 0:
                flow_json_str = format_flow_to_json(flow_dict)
                results = self.library.search(flow_json_str, k=1)
                if results:
                    retrieved_entry = results[0]['entry']
                    retrieved_rule = retrieved_entry.rule_text
                    cosine_sim = results[0]['score']
            
            # Classify flow
            start_time = time.time()
            predicted_label, reason, evidence = self.classify_flow(
                flow=flow_dict,
                retrieved_rule=retrieved_rule,
                cosine_sim=cosine_sim
            )
            latency = time.time() - start_time
            
            # Track predictions
            predictions.append(predicted_label)
            true_labels.append(true_label)
            
            # Check if error
            is_error = (predicted_label != true_label)
            
            # Log this flow
            log_entry = {
                'flow_id': flow_id,
                'true_label': true_label,
                'predicted_label': predicted_label,
                'is_error': is_error,
                'retrieved_rule': retrieved_rule,
                'cosine_sim': cosine_sim if cosine_sim else 0.0,
                'rule_injected': (retrieved_rule is not None and cosine_sim and cosine_sim >= self.tau),
                'latency': latency
            }
            self.build_log.append(log_entry)
            
            # On error: analyze and add to library
            if is_error:
                # Generate correction rule
                rule = self.analyze_error(
                    flow=flow_dict,
                    predicted_label=predicted_label,
                    true_label=true_label,
                    retrieved_rule=retrieved_rule
                )
                
                # Add to library (even if rule generation failed)
                if rule:
                    # Format flow to JSON for library
                    flow_json = format_flow_to_json(flow_dict)
                    
                    self.library.add_entry(
                        flow_id=flow_id,
                        flow_json=flow_json,
                        predicted=predicted_label,
                        true_label=true_label,
                        rule_text=rule
                    )
            
            # Compute rolling F1 every 50 flows
            if (len(predictions) % 50 == 0) and len(predictions) >= self.rolling_window:
                window_start = max(0, len(predictions) - self.rolling_window)
                window_preds = predictions[window_start:]
                window_true = true_labels[window_start:]
                
                # Compute macro F1
                window_f1 = f1_score(
                    window_true, window_preds,
                    labels=self.classes,
                    average='macro',
                    zero_division=0.0
                )
                rolling_f1s.append({
                    'flow_count': len(predictions),
                    'macro_f1': window_f1
                })
        
        # Final metrics
        final_accuracy = accuracy_score(true_labels, predictions)
        final_f1 = f1_score(
            true_labels, predictions,
            labels=self.classes,
            average='macro',
            zero_division=0.0
        )
        
        # Per-class F1
        per_class_prec, per_class_rec, per_class_f1, _ = precision_recall_fscore_support(
            true_labels, predictions,
            labels=self.classes,
            average=None,
            zero_division=0.0
        )
        
        # Build statistics
        stats = {
            'n_flows': n_flows,
            'n_errors': sum(1 for entry in self.build_log if entry['is_error']),
            'library_size': self.library.size(),
            'final_accuracy': final_accuracy,
            'final_macro_f1': final_f1,
            'per_class_f1': {cls: f1 for cls, f1 in zip(self.classes, per_class_f1)},
            'rolling_f1_curve': rolling_f1s,
            'mean_latency': np.mean([e['latency'] for e in self.build_log]),
            'retrieval_stats': {
                'n_retrievals': sum(1 for e in self.build_log if e['retrieved_rule'] is not None),
                'n_injections': sum(1 for e in self.build_log if e['rule_injected']),
                'mean_cosine': np.mean([e['cosine_sim'] for e in self.build_log if e['cosine_sim'] > 0])
            }
        }
        
        return stats
    
    def test_library(
        self,
        test_df: pd.DataFrame,
        label_col: str = "Attack",
        verbose: bool = True
    ) -> Tuple[pd.DataFrame, Dict]:
        """
        Test frozen library on test split (Phase 2).
        
        Args:
            test_df: Test split DataFrame
            label_col: Column name for true labels
            verbose: Whether to show progress bar
        
        Returns:
            Tuple of (predictions DataFrame, metrics dict)
        """
        n_flows = len(test_df)
        results = []
        
        iterator = tqdm(test_df.iterrows(), total=n_flows, desc="Testing library") \
                   if verbose else test_df.iterrows()
        
        for idx, row in iterator:
            flow_id = idx
            true_label = row[label_col]
            flow_dict = row.to_dict()
            
            # Retrieve top-1 similar error
            retrieved_entry = None
            retrieved_rule = None
            cosine_sim = None
            
            if self.library.size() > 0:
                flow_json_str = format_flow_to_json(flow_dict)
                search_results = self.library.search(flow_json_str, k=1)
                if search_results:
                    retrieved_entry = search_results[0]['entry']
                    retrieved_rule = retrieved_entry.rule_text
                    cosine_sim = search_results[0]['score']
            
            # Classify flow
            start_time = time.time()
            predicted_label, reason, evidence = self.classify_flow(
                flow=flow_dict,
                retrieved_rule=retrieved_rule,
                cosine_sim=cosine_sim
            )
            latency = time.time() - start_time
            
            # Store result
            results.append({
                'flow_id': flow_id,
                'true_label': true_label,
                'predicted_label': predicted_label,
                'reason': reason,
                'evidence': evidence,
                'retrieved_rule': retrieved_rule,
                'cosine_sim': cosine_sim if cosine_sim else 0.0,
                'rule_injected': (retrieved_rule is not None and cosine_sim and cosine_sim >= self.tau),
                'latency': latency
            })
        
        # Convert to DataFrame
        predictions_df = pd.DataFrame(results)
        
        # Compute metrics
        true_labels = predictions_df['true_label'].tolist()
        predicted_labels = predictions_df['predicted_label'].tolist()
        
        accuracy = accuracy_score(true_labels, predicted_labels)
        macro_f1 = f1_score(
            true_labels, predicted_labels,
            labels=self.classes,
            average='macro',
            zero_division=0.0
        )
        
        # Per-class metrics
        per_class_prec, per_class_rec, per_class_f1, _ = precision_recall_fscore_support(
            true_labels, predicted_labels,
            labels=self.classes,
            average=None,
            zero_division=0.0
        )
        
        metrics = {
            'accuracy': accuracy,
            'macro_f1': macro_f1,
            'per_class_precision': {cls: p for cls, p in zip(self.classes, per_class_prec)},
            'per_class_recall': {cls: r for cls, r in zip(self.classes, per_class_rec)},
            'per_class_f1': {cls: f1 for cls, f1 in zip(self.classes, per_class_f1)},
            'mean_latency': predictions_df['latency'].mean(),
            'retrieval_stats': {
                'n_retrievals': sum(predictions_df['retrieved_rule'].notna()),
                'n_injections': sum(predictions_df['rule_injected']),
                'mean_cosine': predictions_df[predictions_df['cosine_sim'] > 0]['cosine_sim'].mean()
            }
        }
        
        return predictions_df, metrics


# =============================================================================
# Utility Functions
# =============================================================================

def save_build_results(
    output_dir: Path,
    library: ExperienceLibrary,
    build_log: List[Dict],
    stats: Dict
):
    """
    Save build results to disk.
    
    Args:
        output_dir: Output directory
        library: Populated Experience Library
        build_log: Build log entries
        stats: Build statistics
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Save library
    library.save(output_dir / "library")
    
    # Save build log
    build_log_df = pd.DataFrame(build_log)
    build_log_df.to_csv(output_dir / "build_log.csv", index=False)
    
    # Save statistics
    with open(output_dir / "build_stats.json", "w") as f:
        json.dump(stats, f, indent=2)
    
    # Save rolling F1 curve
    if stats.get('rolling_f1_curve'):
        curve_df = pd.DataFrame(stats['rolling_f1_curve'])
        curve_df.to_csv(output_dir / "rolling_f1_curve.csv", index=False)


def save_test_results(
    output_dir: Path,
    predictions_df: pd.DataFrame,
    metrics: Dict
):
    """
    Save test results to disk.
    
    Args:
        output_dir: Output directory
        predictions_df: Predictions DataFrame
        metrics: Test metrics
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Save predictions
    predictions_df.to_csv(output_dir / "predictions.csv", index=False)
    
    # Save metrics
    with open(output_dir / "metrics.json", "w") as f:
        json.dump(metrics, f, indent=2)


    def build_structured_library(
        self,
        build_df: pd.DataFrame,
        label_col: str = "Attack",
        verbose: bool = True,
        max_retries: int = 1
    ) -> Dict:
        """
        Build Structured Experience Library (Phase 5+).
        
        Uses structured rules with validation and dual indexing.
        
        Args:
            build_df: Build split DataFrame
            label_col: Column name for true labels
            verbose: Whether to show progress bar
            max_retries: Number of retries on validation failure
        
        Returns:
            Dict with build statistics and learning curve
        """
        from src.structured_library import StructuredExperienceLibrary
        from src.rules import StructuredRule, RuleCondition
        from src.prompts import get_structured_error_analysis_prompt, StructuredErrorAnalysisOutput
        from src.features import to_vector
        import joblib
        
        # Initialize structured library
        structured_lib = StructuredExperienceLibrary(
            embedding_model="all-MiniLM-L6-v2",
            vector_dim=32  # 32-dim features (no IPs)
        )
        
        # Load scaler for numeric vectors
        scaler_path = Path(f"data/processed/scaler_{self.dataset}.joblib")
        if not scaler_path.exists():
            raise FileNotFoundError(f"Scaler not found: {scaler_path}")
        scaler = joblib.load(scaler_path)
        
        n_flows = len(build_df)
        predictions = []
        true_labels = []
        rolling_f1s = []
        
        iterator = tqdm(build_df.iterrows(), total=n_flows, desc="Building structured library") \
                   if verbose else build_df.iterrows()
        
        for idx, row in iterator:
            # Flow ID
            if 'original_index' in row:
                flow_id = row['original_index']
            else:
                flow_id = idx
            true_label = row[label_col]
            
            # Convert to dict
            flow_dict = row.to_dict()
            
            # Get numeric vector
            flow_vector = to_vector(row, scaler)
            
            # Retrieve top-1 (Channel B only for Phase 5)
            retrieved_entry = None
            retrieved_rule = None
            cosine_sim = None
            
            if structured_lib.size() > 0:
                flow_json_str = format_flow_to_json(flow_dict)
                results = structured_lib.search_text(flow_json_str, k=1)
                if results:
                    retrieved_entry = results[0]['entry']
                    retrieved_rule = retrieved_entry.rule.to_text()
                    cosine_sim = results[0]['score']
            
            # Classify flow
            start_time = time.time()
            predicted_label, reason, evidence = self.classify_flow(
                flow=flow_dict,
                retrieved_rule=retrieved_rule,
                cosine_sim=cosine_sim
            )
            latency = time.time() - start_time
            
            # Track predictions
            predictions.append(predicted_label)
            true_labels.append(true_label)
            
            # Check if error
            is_error = (predicted_label != true_label)
            
            # Log this flow
            log_entry = {
                'flow_id': flow_id,
                'true_label': true_label,
                'predicted_label': predicted_label,
                'is_error': is_error,
                'retrieved_rule': retrieved_rule,
                'cosine_sim': cosine_sim if cosine_sim else 0.0,
                'rule_injected': (retrieved_rule is not None and cosine_sim and cosine_sim >= self.tau),
                'latency': latency
            }
            self.build_log.append(log_entry)
            
            # On error: analyze and add to library
            if is_error:
                # Generate structured rule with retry logic
                rule_added = False
                attempts = 0
                validation_errors = []
                
                while not rule_added and attempts <= max_retries:
                    attempts += 1
                    
                    try:
                        # Generate structured rule
                        flow_json = format_flow_to_json(flow_dict)
                        prompt = get_structured_error_analysis_prompt(
                            flow_json=flow_json,
                            predicted_label=predicted_label,
                            true_label=true_label,
                            existing_rule=retrieved_rule,
                            dataset_name=self.dataset
                        )
                        
                        # Call LLM
                        response = self.llm.call(
                            messages=[{"role": "user", "content": prompt}],
                            response_format=StructuredErrorAnalysisOutput
                        )
                        
                        # Parse response
                        output = StructuredErrorAnalysisOutput.model_validate_json(response)
                        
                        # Convert to StructuredRule
                        conditions = [
                            RuleCondition(
                                feature=cond.feature,
                                operator=cond.operator,
                                value=cond.value
                            )
                            for cond in output.conditions
                        ]
                        
                        rule = StructuredRule(
                            predicts=output.predicts,
                            confused_with=output.confused_with,
                            conditions=conditions,
                            explanation=output.explanation
                        )
                        
                        # Add to library (with validation)
                        success, entry_id, errors = structured_lib.add_entry(
                            flow_id=flow_id,
                            flow_json=flow_json,
                            flow_vector=flow_vector,
                            flow_df_row=row,
                            predicted=predicted_label,
                            true_label=true_label,
                            rule=rule
                        )
                        
                        if success:
                            rule_added = True
                        else:
                            validation_errors = errors
                            if attempts <= max_retries and verbose:
                                print(f"\n[Retry {attempts}/{max_retries}] Validation failed for flow {flow_id}: {errors}")
                    
                    except Exception as e:
                        validation_errors = [str(e)]
                        if attempts <= max_retries and verbose:
                            print(f"\n[Retry {attempts}/{max_retries}] Exception for flow {flow_id}: {e}")
                
                # Log if all retries failed
                if not rule_added and verbose:
                    print(f"\n[REJECTED] Flow {flow_id} after {attempts} attempts: {validation_errors}")
            
            # Compute rolling F1 every 50 flows
            if (len(predictions) % 50 == 0) and len(predictions) >= self.rolling_window:
                window_start = max(0, len(predictions) - self.rolling_window)
                window_preds = predictions[window_start:]
                window_true = true_labels[window_start:]
                
                window_f1 = f1_score(
                    window_true, window_preds,
                    labels=self.classes,
                    average='macro',
                    zero_division=0.0
                )
                rolling_f1s.append({
                    'flow_count': len(predictions),
                    'macro_f1': window_f1
                })
        
        # Compute rule statistics on build split
        if verbose:
            print("\nComputing rule statistics on build split...")
        structured_lib.compute_all_statistics(build_df)
        
        # Build exemplar pool for Phase 7 (CRAG)
        if verbose:
            print("Building exemplar pool...")
        structured_lib.build_exemplar_pool(build_df, scaler, label_col=label_col)
        
        # Final metrics
        final_accuracy = accuracy_score(true_labels, predictions)
        final_f1 = f1_score(
            true_labels, predictions,
            labels=self.classes,
            average='macro',
            zero_division=0.0
        )
        
        # Per-class F1
        per_class_prec, per_class_rec, per_class_f1, _ = precision_recall_fscore_support(
            true_labels, predictions,
            labels=self.classes,
            average=None,
            zero_division=0.0
        )
        
        # Build statistics
        stats = {
            'n_flows': n_flows,
            'n_errors': sum(1 for entry in self.build_log if entry['is_error']),
            'library_size': structured_lib.size(),
            'rejected_count': len(structured_lib.rejected_rules),
            'validation_pass_rate': structured_lib.size() / (structured_lib.size() + len(structured_lib.rejected_rules)) if (structured_lib.size() + len(structured_lib.rejected_rules)) > 0 else 0.0,
            'final_accuracy': final_accuracy,
            'final_macro_f1': final_f1,
            'per_class_f1': {cls: f1 for cls, f1 in zip(self.classes, per_class_f1)},
            'rolling_f1_curve': rolling_f1s,
            'mean_latency': np.mean([e['latency'] for e in self.build_log]),
            'retrieval_stats': {
                'n_retrievals': sum(1 for e in self.build_log if e['retrieved_rule'] is not None),
                'n_injections': sum(1 for e in self.build_log if e['rule_injected']),
                'mean_cosine': np.mean([e['cosine_sim'] for e in self.build_log if e['cosine_sim'] > 0]) if any(e['cosine_sim'] > 0 for e in self.build_log) else 0.0
            }
        }
        
        # Store the structured library
        self.structured_library = structured_lib
        
        return stats
