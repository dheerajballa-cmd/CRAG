"""
Structured Experience Library for Phase 5+ (E1s-E7)

Extends the basic ExperienceLibrary with:
1. Structured rules (JSON with validated conditions)
2. Dual indexing: text embeddings (Channel B) + numeric vectors (Channel A)
3. Rule statistics (support, precision)
4. Validation and rejection tracking
"""

import numpy as np
import faiss
import json
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, asdict
from sentence_transformers import SentenceTransformer
import pandas as pd

from src.rules import StructuredRule, RuleCondition, compute_rule_statistics, validate_rule_on_source_flow


@dataclass
class StructuredLibraryEntry:
    """
    A single entry in the structured Experience Library.
    
    Attributes:
        flow_id: Original flow identifier from build split
        flow_json: JSON text representation (for Channel B embedding)
        flow_vector: Numeric feature vector (for Channel A retrieval)
        predicted: Original wrong prediction
        true_label: Correct label
        rule: Structured rule with conditions
        text_embedding: MiniLM embedding of flow_json (384-dim)
        rule_id: Index in the library
        support: Number of build flows matching this rule
        precision: Accuracy on matching flows
    """
    flow_id: int
    flow_json: str
    flow_vector: np.ndarray  # Numeric features (32-dim, no IPs)
    predicted: str
    true_label: str
    rule: StructuredRule
    text_embedding: np.ndarray  # MiniLM (384-dim)
    rule_id: int = -1
    support: int = 0
    precision: float = 0.5


class StructuredExperienceLibrary:
    """
    Experience Library with structured rules and dual indexing.
    
    Supports:
    - Channel A: Numeric vector search (FAISS IndexFlatL2)
    - Channel B: Text embedding search (FAISS IndexFlatIP for cosine similarity)
    - Hybrid: RRF fusion of both channels (Phase 6)
    - Exemplar pool: All build flows for neighbour agreement and fallback context (Phase 7)
    """
    
    def __init__(
        self,
        embedding_model: str = "all-MiniLM-L6-v2",
        vector_dim: int = 32,  # Feature vector dimension (no IPs)
        device: str = "cpu"
    ):
        """
        Initialize the structured library.
        
        Args:
            embedding_model: SentenceTransformer model name
            vector_dim: Dimension of numeric feature vectors
            device: Device for embedding model
        """
        # Text embedding model (Channel B)
        self.embedding_model_name = embedding_model
        self.embedding_model = SentenceTransformer(embedding_model, device=device)
        self.embedding_dim = self.embedding_model.get_sentence_embedding_dimension()
        
        # Numeric vector dimension (Channel A)
        self.vector_dim = vector_dim
        
        # FAISS indices
        self.text_index = faiss.IndexFlatIP(self.embedding_dim)  # Cosine similarity (Channel B)
        self.numeric_index = faiss.IndexFlatL2(vector_dim)  # L2 distance (Channel A)
        
        # Library entries
        self.entries: List[StructuredLibraryEntry] = []
        
        # Rejected rules (for analysis)
        self.rejected_rules: List[Dict] = []
        
        # Exemplar pool (Phase 7: CRAG)
        self.exemplar_index: Optional[faiss.Index] = None  # FAISS IndexFlatL2
        self.exemplar_labels: Optional[np.ndarray] = None  # Class labels
        self.exemplar_ids: Optional[np.ndarray] = None     # Flow IDs
    
    def _embed_text(self, text: str) -> np.ndarray:
        """Embed text using SentenceTransformer."""
        embedding = self.embedding_model.encode(text, convert_to_numpy=True, normalize_embeddings=True)
        return embedding.astype('float32')
    
    def add_entry(
        self,
        flow_id: int,
        flow_json: str,
        flow_vector: np.ndarray,
        flow_df_row: pd.Series,
        predicted: str,
        true_label: str,
        rule: StructuredRule
    ) -> Tuple[bool, Optional[int], List[str]]:
        """
        Add a validated structured rule to the library.
        
        Args:
            flow_id: Flow identifier
            flow_json: JSON text representation
            flow_vector: Numeric feature vector (32-dim)
            flow_df_row: Original DataFrame row (for validation)
            predicted: Original wrong prediction
            true_label: Correct label
            rule: Structured rule
        
        Returns:
            (success, entry_id, errors)
            success: Whether rule was added
            entry_id: Index in library (or None if rejected)
            errors: List of validation errors (empty if success)
        """
        # Validate rule against source flow
        validation = validate_rule_on_source_flow(rule, flow_df_row, true_label)
        
        if not validation['valid']:
            # Reject this rule
            self.rejected_rules.append({
                'flow_id': flow_id,
                'rule': rule.model_dump(),
                'errors': validation['errors'],
                'satisfaction': validation['satisfaction']
            })
            return False, None, validation['errors']
        
        # Embed flow JSON (Channel B)
        text_embedding = self._embed_text(flow_json)
        
        # Create entry
        entry = StructuredLibraryEntry(
            flow_id=flow_id,
            flow_json=flow_json,
            flow_vector=flow_vector,
            predicted=predicted,
            true_label=true_label,
            rule=rule,
            text_embedding=text_embedding,
            rule_id=len(self.entries)
        )
        
        # Add to indices
        self.text_index.add(text_embedding.reshape(1, -1))
        self.numeric_index.add(flow_vector.reshape(1, -1))
        
        # Store entry
        self.entries.append(entry)
        
        return True, len(self.entries) - 1, []
    
    def search_text(self, query_json: str, k: int = 5) -> List[Dict]:
        """
        Search using text embeddings (Channel B).
        
        Args:
            query_json: JSON string of query flow
            k: Number of results
        
        Returns:
            List of dicts with 'entry', 'score', 'rule_id'
        """
        if self.size() == 0:
            return []
        
        # Embed query
        query_embedding = self._embed_text(query_json)
        
        # Search
        scores, indices = self.text_index.search(query_embedding.reshape(1, -1), min(k, self.size()))
        
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx >= 0 and idx < len(self.entries):
                results.append({
                    'entry': self.entries[idx],
                    'score': float(score),  # Cosine similarity
                    'rule_id': idx
                })
        
        return results
    
    def search_numeric(self, query_vector: np.ndarray, k: int = 20) -> List[Dict]:
        """
        Search using numeric vectors (Channel A).
        
        Args:
            query_vector: Numeric feature vector (32-dim)
            k: Number of results
        
        Returns:
            List of dicts with 'entry', 'distance', 'rule_id'
        """
        if self.size() == 0:
            return []
        
        # Search
        distances, indices = self.numeric_index.search(query_vector.reshape(1, -1), min(k, self.size()))
        
        results = []
        for distance, idx in zip(distances[0], indices[0]):
            if idx >= 0 and idx < len(self.entries):
                results.append({
                    'entry': self.entries[idx],
                    'distance': float(distance),  # L2 distance
                    'rule_id': idx
                })
        
        return results
    
    def size(self) -> int:
        """Return number of entries in library."""
        return len(self.entries)
    
    def get_entry(self, idx: int) -> Optional[StructuredLibraryEntry]:
        """Get entry by index."""
        if 0 <= idx < len(self.entries):
            return self.entries[idx]
        return None
    
    def compute_all_statistics(self, build_df: pd.DataFrame) -> None:
        """
        Compute support and precision for all rules on build split.
        
        Updates each entry's support and precision fields in-place.
        
        Args:
            build_df: Build split DataFrame with 'Attack' column
        """
        for entry in self.entries:
            stats = compute_rule_statistics(
                rule=entry.rule,
                rule_id=entry.rule_id,
                build_data=build_df
            )
            entry.support = stats.support
            entry.precision = stats.precision
    
    def build_exemplar_pool(
        self,
        build_df: pd.DataFrame,
        scaler,
        label_col: str = "Attack"
    ) -> None:
        """
        Build exemplar pool from all build-split flows.
        
        The exemplar pool is used in Phase 7 (CRAG) for:
        1. Neighbour agreement: voting by K nearest exemplars
        2. Fallback context: when no rules match (Incorrect verdict)
        
        Args:
            build_df: Build split DataFrame
            scaler: Fitted StandardScaler for feature vectors
            label_col: Column name for class labels
        """
        from src.features import to_vector
        
        n_flows = len(build_df)
        
        # Initialize FAISS index
        self.exemplar_index = faiss.IndexFlatL2(self.vector_dim)
        
        # Collect vectors and labels
        vectors = []
        labels = []
        ids = []
        
        for idx, row in build_df.iterrows():
            # Get numeric vector
            vector = to_vector(row, scaler)
            vectors.append(vector)
            
            # Get label
            label = row[label_col]
            labels.append(label)
            
            # Get ID
            if 'original_index' in row:
                flow_id = row['original_index']
            else:
                flow_id = idx
            ids.append(flow_id)
        
        # Convert to numpy arrays
        vectors_array = np.vstack(vectors).astype('float32')
        self.exemplar_labels = np.array(labels)
        self.exemplar_ids = np.array(ids)
        
        # Add to FAISS index
        self.exemplar_index.add(vectors_array)
        
        print(f"Exemplar pool built: {n_flows} flows indexed")
    
    def search_exemplars(
        self,
        query_vector: np.ndarray,
        k: int = 10
    ) -> Tuple[List[str], List[int], List[float]]:
        """
        Search for K nearest exemplars.
        
        Args:
            query_vector: Numeric feature vector (32-dim)
            k: Number of neighbours
        
        Returns:
            (labels, ids, distances) - lists of K nearest exemplars
        """
        if self.exemplar_index is None or self.exemplar_labels is None:
            return [], [], []
        
        # Search
        k_actual = min(k, self.exemplar_index.ntotal)
        distances, indices = self.exemplar_index.search(query_vector.reshape(1, -1), k_actual)
        
        # Extract results
        labels = [self.exemplar_labels[idx] for idx in indices[0] if idx >= 0]
        ids = [self.exemplar_ids[idx] for idx in indices[0] if idx >= 0]
        dists = [float(d) for d in distances[0] if d >= 0]
        
        return labels, ids, dists
    
    def compute_neighbour_agreement(
        self,
        query_vector: np.ndarray,
        k: int = 10
    ) -> Tuple[str, float]:
        """
        Compute neighbour agreement: majority label and its fraction.
        
        Used in Phase 7 (CRAG) for grader confidence.
        
        Args:
            query_vector: Numeric feature vector (32-dim)
            k: Number of neighbours to poll
        
        Returns:
            (majority_label, agreement_fraction)
        """
        labels, _, _ = self.search_exemplars(query_vector, k=k)
        
        if not labels:
            return "unknown", 0.0
        
        # Count labels
        from collections import Counter
        label_counts = Counter(labels)
        majority_label, majority_count = label_counts.most_common(1)[0]
        
        agreement = majority_count / len(labels)
        
        return majority_label, agreement
    
    def save(self, output_dir: Path) -> None:
        """
        Save library to disk.
        
        Files created:
        - entries.jsonl: One entry per line (flow_id, rule, labels, stats)
        - index_text.faiss: Text embedding index (Channel B)
        - index_numeric.faiss: Numeric vector index (Channel A)
        - rule_stats.parquet: Rule statistics (support, precision) for analysis
        - exemplar_pool.faiss: All build flows (Phase 7)
        - exemplar_labels.npy: Class labels for exemplars
        - exemplar_ids.npy: Flow IDs for exemplars
        - metadata.json: Library configuration
        - rejected_rules.jsonl: Rules that failed validation
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Save entries as JSONL
        with open(output_dir / "entries.jsonl", 'w') as f:
            for entry in self.entries:
                entry_dict = {
                    'rule_id': entry.rule_id,
                    'flow_id': entry.flow_id,
                    'predicted': entry.predicted,
                    'true_label': entry.true_label,
                    'rule': entry.rule.model_dump(),
                    'support': entry.support,
                    'precision': entry.precision
                }
                f.write(json.dumps(entry_dict) + '\n')
        
        # Save FAISS indices
        faiss.write_index(self.text_index, str(output_dir / "index_text.faiss"))
        faiss.write_index(self.numeric_index, str(output_dir / "index_numeric.faiss"))
        
        # Save rule statistics as parquet (Phase 5b.1)
        rule_stats_data = []
        for entry in self.entries:
            rule_stats_data.append({
                'rule_id': entry.rule_id,
                'support': entry.support,
                'precision': entry.precision,
                'predicts': entry.rule.predicts,
                'confused_with': entry.rule.confused_with,
                'num_conditions': len(entry.rule.conditions)
            })
        
        if rule_stats_data:
            rule_stats_df = pd.DataFrame(rule_stats_data)
            rule_stats_df.to_parquet(output_dir / "rule_stats.parquet", index=False)
        
        # Save exemplar pool
        if self.exemplar_index is not None:
            faiss.write_index(self.exemplar_index, str(output_dir / "exemplar_pool.faiss"))
            np.save(output_dir / "exemplar_labels.npy", self.exemplar_labels)
            np.save(output_dir / "exemplar_ids.npy", self.exemplar_ids)
        
        # Save metadata
        metadata = {
            'library_size': self.size(),
            'embedding_model': self.embedding_model_name,
            'embedding_dim': self.embedding_dim,
            'vector_dim': self.vector_dim,
            'rejected_count': len(self.rejected_rules),
            'validation_pass_rate': self.size() / (self.size() + len(self.rejected_rules)) if (self.size() + len(self.rejected_rules)) > 0 else 0.0,
            'exemplar_pool_size': self.exemplar_index.ntotal if self.exemplar_index else 0
        }
        with open(output_dir / "metadata.json", 'w') as f:
            json.dump(metadata, f, indent=2)
        
        # Save rejected rules
        with open(output_dir / "rejected_rules.jsonl", 'w') as f:
            for rejected in self.rejected_rules:
                f.write(json.dumps(rejected) + '\n')
    
    @classmethod
    def load(cls, library_dir: Path, build_df: pd.DataFrame) -> 'StructuredExperienceLibrary':
        """
        Load library from disk.
        
        Args:
            library_dir: Directory containing library files
            build_df: Build split (needed to reconstruct flow vectors and DataFrame rows)
        
        Returns:
            Loaded StructuredExperienceLibrary
        """
        # Load metadata
        with open(library_dir / "metadata.json", 'r') as f:
            metadata = json.load(f)
        
        # Create library
        library = cls(
            embedding_model=metadata['embedding_model'],
            vector_dim=metadata['vector_dim']
        )
        
        # Load FAISS indices
        library.text_index = faiss.read_index(str(library_dir / "index_text.faiss"))
        library.numeric_index = faiss.read_index(str(library_dir / "index_numeric.faiss"))
        
        # Load entries
        from src.features import to_vector
        from src.prompts import format_flow_to_json
        
        # Need scaler for vector reconstruction
        # This is a simplification - in practice, pass scaler as argument
        # For now, we'll store entries without full reconstruction
        
        entries = []
        with open(library_dir / "entries.jsonl", 'r') as f:
            for line in f:
                entry_dict = json.loads(line)
                
                # Reconstruct StructuredRule from dict
                conditions = [
                    RuleCondition(**cond) 
                    for cond in entry_dict['rule']['conditions']
                ]
                rule = StructuredRule(
                    predicts=entry_dict['rule']['predicts'],
                    confused_with=entry_dict['rule']['confused_with'],
                    conditions=conditions,
                    explanation=entry_dict['rule']['explanation']
                )
                
                # Get flow from build_df
                flow_id = entry_dict['flow_id']
                flow_row = build_df.loc[flow_id]
                flow_dict = flow_row.to_dict()
                flow_json = format_flow_to_json(flow_dict)
                
                # Get vector (need scaler - placeholder for now)
                flow_vector = np.zeros(metadata['vector_dim'], dtype='float32')
                
                # Get text embedding from index
                text_embedding = np.zeros(metadata['embedding_dim'], dtype='float32')
                
                # Create entry
                entry = StructuredLibraryEntry(
                    flow_id=flow_id,
                    flow_json=flow_json,
                    flow_vector=flow_vector,
                    predicted=entry_dict['predicted'],
                    true_label=entry_dict['true_label'],
                    rule=rule,
                    text_embedding=text_embedding,
                    rule_id=entry_dict['rule_id'],
                    support=entry_dict.get('support', 0),
                    precision=entry_dict.get('precision', 0.5)
                )
                
                entries.append(entry)
        
        library.entries = entries
        
        # Load rejected rules
        if (library_dir / "rejected_rules.jsonl").exists():
            with open(library_dir / "rejected_rules.jsonl", 'r') as f:
                library.rejected_rules = [json.loads(line) for line in f]
        
        # Load exemplar pool
        if (library_dir / "exemplar_pool.faiss").exists():
            library.exemplar_index = faiss.read_index(str(library_dir / "exemplar_pool.faiss"))
            library.exemplar_labels = np.load(library_dir / "exemplar_labels.npy")
            library.exemplar_ids = np.load(library_dir / "exemplar_ids.npy")
        
        return library
