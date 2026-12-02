"""
Experience Library for MA-IDS (Channel B)

Stores learned rules from misclassifications with:
- Flow JSON text embeddings (all-MiniLM-L6-v2)
- FAISS IndexFlatIP for cosine similarity search
- Rule text and metadata

This is "Channel B" in the MA-IDS architecture.
"""

from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import json
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class LibraryEntry:
    """
    Single entry in the Experience Library.
    
    Attributes:
        flow_id: Original flow identifier
        flow_json: JSON representation of the flow
        predicted: Original (wrong) prediction
        true_label: Correct label
        rule_text: Free-text rule explaining the error
        embedding: MiniLM embedding of flow_json (not serialized)
    """
    flow_id: int
    flow_json: str
    predicted: str
    true_label: str
    rule_text: str
    embedding: Optional[np.ndarray] = None
    
    def to_dict(self) -> Dict:
        """Convert to dict for serialization (excludes embedding)."""
        d = asdict(self)
        d.pop('embedding', None)  # Don't serialize embedding
        return d
    
    @classmethod
    def from_dict(cls, d: Dict) -> 'LibraryEntry':
        """Load from dict."""
        d.pop('embedding', None)  # Embedding will be recomputed
        return cls(**d)


class ExperienceLibrary:
    """
    Experience Library with MiniLM embeddings and FAISS search (Channel B).
    
    This is the core of MA-IDS: stores learned rules from past misclassifications
    and retrieves the most similar one for new flows.
    
    Usage:
        library = ExperienceLibrary()
        
        # During build phase (learning)
        library.add_entry(
            flow_id=0,
            flow_json='{"src_ip": "192.168.1.1", ...}',
            predicted="Benign",
            true_label="DDoS",
            rule_text="High packet rate indicates DDoS attack"
        )
        
        # During test phase (retrieval)
        results = library.search(flow_json, k=1, threshold=0.7)
        if results:
            top_rule = results[0]
            # Use top_rule['rule_text'] in LLM prompt
    """
    
    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2",
        normalize_embeddings: bool = True
    ):
        """
        Initialize Experience Library.
        
        Args:
            model_name: Sentence transformer model name
            normalize_embeddings: Whether to L2-normalize embeddings (required for cosine)
        """
        self.model_name = model_name
        self.normalize_embeddings = normalize_embeddings
        
        # Load sentence transformer
        print(f"Loading embedding model: {model_name}...")
        self.model = SentenceTransformer(model_name)
        self.embedding_dim = self.model.get_sentence_embedding_dimension()
        print(f"✓ Model loaded (dim={self.embedding_dim})")
        
        # Initialize FAISS index (IndexFlatIP for cosine similarity)
        self.index = faiss.IndexFlatIP(self.embedding_dim)
        
        # Store entries
        self.entries: List[LibraryEntry] = []
        
    def _embed_text(self, text: str) -> np.ndarray:
        """
        Embed text using sentence transformer.
        
        Args:
            text: Text to embed (flow JSON)
        
        Returns:
            Embedding vector (normalized if normalize_embeddings=True)
        """
        embedding = self.model.encode(text, convert_to_numpy=True)
        
        if self.normalize_embeddings:
            # L2 normalize for cosine similarity
            embedding = embedding / np.linalg.norm(embedding)
        
        return embedding.astype('float32')
    
    def add_entry(
        self,
        flow_id: int,
        flow_json: str,
        predicted: str,
        true_label: str,
        rule_text: str
    ) -> int:
        """
        Add a new entry to the library.
        
        Args:
            flow_id: Flow identifier
            flow_json: JSON string representation of flow
            predicted: Original (wrong) prediction
            true_label: Correct label
            rule_text: Free-text rule explaining the error
        
        Returns:
            Index of the added entry
        """
        # Embed flow JSON
        embedding = self._embed_text(flow_json)
        
        # Create entry
        entry = LibraryEntry(
            flow_id=flow_id,
            flow_json=flow_json,
            predicted=predicted,
            true_label=true_label,
            rule_text=rule_text,
            embedding=embedding
        )
        
        # Add to index
        self.index.add(embedding.reshape(1, -1))
        
        # Store entry
        self.entries.append(entry)
        
        return len(self.entries) - 1
    
    def search(
        self,
        flow_json: str,
        k: int = 1,
        threshold: Optional[float] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for most similar entries in the library.
        
        Args:
            flow_json: JSON string of query flow
            k: Number of results to return
            threshold: Optional cosine similarity threshold (0-1)
        
        Returns:
            List of dicts with keys: 'entry', 'score', 'index'
            Sorted by score (highest first)
        """
        if len(self.entries) == 0:
            return []
        
        # Embed query
        query_embedding = self._embed_text(flow_json)
        
        # Search FAISS index
        scores, indices = self.index.search(query_embedding.reshape(1, -1), k)
        
        # Format results
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:  # FAISS returns -1 for empty results
                continue
            
            # Apply threshold if specified
            if threshold is not None and score < threshold:
                continue
            
            results.append({
                'entry': self.entries[idx],
                'score': float(score),
                'index': int(idx)
            })
        
        return results
    
    def size(self) -> int:
        """Return number of entries in library."""
        return len(self.entries)
    
    def save(self, output_dir: Path):
        """
        Save library to disk.
        
        Args:
            output_dir: Directory to save to
        
        Saves:
            - entries.jsonl: Entry metadata (one JSON object per line)
            - index_text.faiss: FAISS index
            - metadata.json: Library metadata (size, model, dimension)
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Save entries as JSONL
        entries_file = output_dir / "entries.jsonl"
        with open(entries_file, 'w') as f:
            for entry in self.entries:
                f.write(json.dumps(entry.to_dict()) + '\n')
        
        # Save FAISS index
        index_file = output_dir / "index_text.faiss"
        faiss.write_index(self.index, str(index_file))
        
        # Save metadata
        metadata = {
            'n_entries': len(self.entries),
            'embedding_model': 'all-MiniLM-L6-v2',
            'embedding_dim': self.embedding_dim,
            'index_type': 'IndexFlatIP'
        }
        metadata_file = output_dir / "metadata.json"
        with open(metadata_file, 'w') as f:
            json.dump(metadata, f, indent=2)
        
        print(f"✓ Saved library ({len(self.entries)} entries) to {output_dir}")
    
    def load(self, library_dir: Path):
        """
        Load library from disk.
        
        Args:
            library_dir: Directory containing library files
        """
        library_dir = Path(library_dir)
        
        # Load entries
        entries_file = library_dir / "entries.jsonl"
        self.entries = []
        with open(entries_file, 'r') as f:
            for line in f:
                entry_dict = json.loads(line.strip())
                entry = LibraryEntry.from_dict(entry_dict)
                self.entries.append(entry)
        
        # Load FAISS index
        index_file = library_dir / "index_text.faiss"
        self.index = faiss.read_index(str(index_file))
        
        # Re-embed entries (needed for in-memory operations)
        for entry in self.entries:
            entry.embedding = self._embed_text(entry.flow_json)
        
        print(f"✓ Loaded library ({len(self.entries)} entries) from {library_dir}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get library statistics.
        
        Returns:
            Dict with statistics about the library
        """
        if len(self.entries) == 0:
            return {
                'total_entries': 0,
                'unique_flows': 0,
                'class_distribution': {},
                'avg_rule_length': 0.0
            }
        
        # Count entries per true label
        class_counts = {}
        for entry in self.entries:
            class_counts[entry.true_label] = class_counts.get(entry.true_label, 0) + 1
        
        # Average rule length
        avg_rule_length = np.mean([len(entry.rule_text) for entry in self.entries])
        
        # Unique flows
        unique_flows = len(set(entry.flow_id for entry in self.entries))
        
        return {
            'total_entries': len(self.entries),
            'unique_flows': unique_flows,
            'class_distribution': class_counts,
            'avg_rule_length': float(avg_rule_length)
        }


# Example usage
if __name__ == "__main__":
    # Create library
    library = ExperienceLibrary()
    
    # Add some example entries
    library.add_entry(
        flow_id=0,
        flow_json='{"src_ip": "192.168.1.10", "dst_port": 80, "in_packets": 5, "duration_ms": 1000}',
        predicted="Benign",
        true_label="DDoS",
        rule_text="Low packet count over short duration with port 80 suggests DDoS probing"
    )
    
    library.add_entry(
        flow_id=1,
        flow_json='{"src_ip": "10.0.0.5", "dst_port": 443, "in_packets": 2000, "duration_ms": 60000}',
        predicted="DDoS",
        true_label="Benign",
        rule_text="High packet count over long duration with HTTPS port indicates normal browsing"
    )
    
    # Search
    query = '{"src_ip": "192.168.1.20", "dst_port": 80, "in_packets": 4, "duration_ms": 1200}'
    results = library.search(query, k=1, threshold=0.5)
    
    print(f"\nQuery: {query}")
    print(f"Found {len(results)} results:")
    for result in results:
        print(f"  Score: {result['score']:.3f}")
        print(f"  Rule: {result['entry'].rule_text}")
    
    # Statistics
    stats = library.get_statistics()
    print(f"\nLibrary statistics:")
    print(f"  Total entries: {stats['total_entries']}")
    print(f"  Class distribution: {stats['class_distribution']}")
    
    # Save and load
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        library.save(Path(tmpdir))
        
        # Load into new library
        library2 = ExperienceLibrary()
        library2.load(Path(tmpdir))
        
        print(f"\nReloaded library with {library2.size()} entries")
