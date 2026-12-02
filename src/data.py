"""
Data Loading and Split Protocol

Implements class-balanced, disjoint sampling for CRAG-MAIDS.
Every other module MUST call this split protocol - never re-implement it.
A flow in two splits would silently inflate every downstream metric.

Usage:
    from src.data import load_dataset, create_splits
    
    # Load raw data
    df = load_dataset('bot')
    
    # Create splits
    splits = create_splits(df, dataset='bot', seed=42)
    build, val, test = splits['build'], splits['val'], splits['test']
"""

import hashlib
import json
from pathlib import Path
from typing import Dict, List, Tuple, Optional

import pandas as pd
import yaml
import numpy as np
from tqdm import tqdm


class DataConfig:
    """Configuration for data loading and splits."""
    
    def __init__(self, config_path: str = "configs/classes.yaml"):
        """Load configuration from YAML."""
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.seed = self.config.get('seed', 42)
        self.protocol_map = self.config.get('protocol_map', {})
        
    def get_dataset_config(self, dataset: str) -> dict:
        """Get configuration for a specific dataset."""
        if dataset == 'bot':
            return self.config['bot_iot']
        elif dataset == 'ton':
            return self.config['ton_iot']
        else:
            raise ValueError(f"Unknown dataset: {dataset}. Use 'bot' or 'ton'")


def compute_row_hash(row: pd.Series, features: List[str]) -> str:
    """
    Compute a unique hash for a data row based on feature values.
    
    Used to verify split disjointness - no row should appear in multiple splits.
    
    Args:
        row: DataFrame row
        features: List of feature names to include in hash
    
    Returns:
        SHA256 hash as hex string
    """
    # Build canonical representation
    values = [str(row[feat]) for feat in features if feat in row.index]
    canonical = '|'.join(values)
    return hashlib.sha256(canonical.encode()).hexdigest()


def load_dataset(
    dataset: str,
    data_dir: str = "data/raw",
    nrows: Optional[int] = None,
    filter_classes: Optional[List[str]] = None,
    verbose: bool = True
) -> pd.DataFrame:
    """
    Load a NetFlow v3 dataset.
    
    Args:
        dataset: 'bot' for NF-BoT-IoT-v3 or 'ton' for NF-ToN-IoT-v3
        data_dir: Directory containing raw CSV files
        nrows: Optional limit on number of rows (for testing)
        filter_classes: Optional list of classes to keep (for memory efficiency)
        verbose: Print loading progress
    
    Returns:
        DataFrame with all columns from the CSV
    """
    if dataset == 'bot':
        filename = 'NF-BoT-IoT-v3.csv'
    elif dataset == 'ton':
        filename = 'NF-ToN-IoT-v3.csv'
    else:
        raise ValueError(f"Unknown dataset: {dataset}. Use 'bot' or 'ton'")
    
    csv_path = Path(data_dir) / filename
    
    if not csv_path.exists():
        raise FileNotFoundError(
            f"Dataset not found: {csv_path}\n"
            f"Please ensure {filename} is in {data_dir}/"
        )
    
    if verbose:
        print(f"Loading {filename}...")
        if nrows:
            print(f"  (limited to {nrows:,} rows for testing)")
        if filter_classes:
            print(f"  (filtering to classes: {filter_classes})")
    
    # If filtering classes, load in chunks to manage memory
    if filter_classes and nrows is None:
        chunks = []
        chunksize = 100000
        total_kept = 0
        
        if verbose:
            print(f"  Loading in chunks of {chunksize:,} rows...")
        
        for i, chunk in enumerate(pd.read_csv(csv_path, chunksize=chunksize)):
            # Filter to desired classes
            filtered_chunk = chunk[chunk['Attack'].isin(filter_classes)]
            if len(filtered_chunk) > 0:
                chunks.append(filtered_chunk)
                total_kept += len(filtered_chunk)
            
            if verbose and (i + 1) % 10 == 0:
                print(f"    Processed {(i+1) * chunksize:,} rows, kept {total_kept:,}...")
        
        df = pd.concat(chunks, ignore_index=True)
        
        if verbose:
            print(f"✓ Loaded {len(df):,} flows (filtered from larger dataset)")
    else:
        df = pd.read_csv(csv_path, nrows=nrows)
        
        if verbose:
            print(f"✓ Loaded {len(df):,} flows with {len(df.columns)} features")
    
    return df


def filter_classes(df: pd.DataFrame, dataset: str, config: DataConfig) -> pd.DataFrame:
    """
    Filter to keep only valid classes and drop out-of-scope ones.
    
    Args:
        df: Input DataFrame
        dataset: 'bot' or 'ton'
        config: DataConfig instance
    
    Returns:
        Filtered DataFrame with only valid classes
    """
    ds_config = config.get_dataset_config(dataset)
    valid_classes = ds_config['classes']
    
    # Filter to valid classes only
    df_filtered = df[df['Attack'].isin(valid_classes)].copy()
    
    dropped_count = len(df) - len(df_filtered)
    if dropped_count > 0:
        print(f"  Dropped {dropped_count:,} flows from excluded classes")
    
    return df_filtered


def create_splits(
    df: pd.DataFrame,
    dataset: str,
    seed: int = 42,
    config_path: str = "configs/classes.yaml",
    verbose: bool = True
) -> Dict[str, pd.DataFrame]:
    """
    Create class-balanced, disjoint build/val/test splits.
    
    This is the ONLY split protocol. Never re-implement it.
    
    Args:
        df: Input DataFrame with 'Attack' column
        dataset: 'bot' or 'ton'
        seed: Random seed for reproducibility
        config_path: Path to classes.yaml config
        verbose: Print progress
    
    Returns:
        Dictionary with keys 'build', 'val', 'test' containing DataFrames
    """
    config = DataConfig(config_path)
    ds_config = config.get_dataset_config(dataset)
    
    # Get quotas
    build_quota = ds_config['build_per_class']
    val_quota = ds_config['val_per_class']
    test_quota = ds_config['test_per_class']
    total_quota = ds_config['total_per_class']
    
    if verbose:
        print(f"\nCreating splits for {dataset} dataset:")
        print(f"  Quotas per class: build={build_quota}, val={val_quota}, test={test_quota}")
        print(f"  Seed: {seed}")
    
    # Filter to valid classes
    df_filtered = filter_classes(df, dataset, config)
    
    # Get class list
    classes = ds_config['classes']
    
    # Verify all classes present
    available_classes = df_filtered['Attack'].unique()
    missing = set(classes) - set(available_classes)
    if missing:
        raise ValueError(f"Missing classes in data: {missing}")
    
    # Initialize result dictionaries
    build_dfs = []
    val_dfs = []
    test_dfs = []
    
    # Random state
    rng = np.random.RandomState(seed)
    
    # Sample from each class
    for class_name in classes:
        class_df = df_filtered[df_filtered['Attack'] == class_name].copy()
        class_size = len(class_df)
        
        if verbose:
            print(f"\n  {class_name}:")
            print(f"    Available: {class_size:,} flows")
        
        # Check if we have enough samples
        if class_size < total_quota:
            raise ValueError(
                f"Class '{class_name}' has only {class_size:,} flows, "
                f"but need {total_quota} for balanced sampling"
            )
        
        # Shuffle with fixed seed
        class_df = class_df.sample(frac=1.0, random_state=rng).reset_index(drop=True)
        
        # Split into build/val/test
        build_end = build_quota
        val_end = build_end + val_quota
        test_end = val_end + test_quota
        
        build_sample = class_df.iloc[:build_end].copy()
        val_sample = class_df.iloc[build_end:val_end].copy()
        test_sample = class_df.iloc[val_end:test_end].copy()
        
        if verbose:
            print(f"    Sampled: build={len(build_sample)}, val={len(val_sample)}, test={len(test_sample)}")
        
        build_dfs.append(build_sample)
        val_dfs.append(val_sample)
        test_dfs.append(test_sample)
    
    # Concatenate all classes
    build = pd.concat(build_dfs, ignore_index=True)
    val = pd.concat(val_dfs, ignore_index=True)
    test = pd.concat(test_dfs, ignore_index=True)
    
    # Shuffle each split (so classes aren't in order)
    build = build.sample(frac=1.0, random_state=rng).reset_index(drop=True)
    val = val.sample(frac=1.0, random_state=rng).reset_index(drop=True)
    test = test.sample(frac=1.0, random_state=rng).reset_index(drop=True)
    
    if verbose:
        print(f"\n✓ Created splits:")
        print(f"    Build: {len(build):,} flows")
        print(f"    Val:   {len(val):,} flows")
        print(f"    Test:  {len(test):,} flows")
        print(f"    Total: {len(build) + len(val) + len(test):,} flows")
    
    return {
        'build': build,
        'val': val,
        'test': test
    }


def create_time_ordered_split(
    df: pd.DataFrame,
    dataset: str,
    seed: int = 42,
    config_path: str = "configs/classes.yaml",
    verbose: bool = True
) -> Dict[str, pd.DataFrame]:
    """
    Create time-ordered splits for robustness testing (E7).
    
    Build/val from earliest 70% of each class, test from latest 20%.
    
    Args:
        df: Input DataFrame with 'Attack' and 'FLOW_START_MILLISECONDS'
        dataset: 'bot' or 'ton'
        seed: Random seed
        config_path: Path to config
        verbose: Print progress
    
    Returns:
        Dictionary with 'build', 'val', 'test' splits
    """
    config = DataConfig(config_path)
    ds_config = config.get_dataset_config(dataset)
    
    build_quota = ds_config['build_per_class']
    val_quota = ds_config['val_per_class']
    test_quota = ds_config['test_per_class']
    
    if verbose:
        print(f"\nCreating TIME-ORDERED splits for {dataset} dataset:")
        print(f"  Build/Val from earliest 70%, Test from latest 20%")
    
    # Filter to valid classes
    df_filtered = filter_classes(df, dataset, config)
    
    # Verify timestamp column exists
    if 'FLOW_START_MILLISECONDS' not in df_filtered.columns:
        raise ValueError("FLOW_START_MILLISECONDS column not found in data")
    
    classes = ds_config['classes']
    rng = np.random.RandomState(seed)
    
    build_dfs = []
    val_dfs = []
    test_dfs = []
    
    for class_name in classes:
        class_df = df_filtered[df_filtered['Attack'] == class_name].copy()
        
        # Sort by timestamp
        class_df = class_df.sort_values('FLOW_START_MILLISECONDS').reset_index(drop=True)
        
        total_flows = len(class_df)
        
        # Calculate split points
        # Earliest 70% for build/val pool, latest 20% for test
        trainval_end_idx = int(total_flows * 0.70)
        test_start_idx = int(total_flows * 0.80)
        
        trainval_pool = class_df.iloc[:trainval_end_idx].copy()
        test_pool = class_df.iloc[test_start_idx:].copy()
        
        if verbose:
            print(f"\n  {class_name}: {total_flows:,} flows")
            print(f"    Train/Val pool: {len(trainval_pool):,} (earliest 70%)")
            print(f"    Test pool: {len(test_pool):,} (latest 20%)")
        
        # Sample from pools
        if len(trainval_pool) < (build_quota + val_quota):
            raise ValueError(
                f"Class '{class_name}' train/val pool too small: "
                f"{len(trainval_pool)} < {build_quota + val_quota}"
            )
        
        if len(test_pool) < test_quota:
            raise ValueError(
                f"Class '{class_name}' test pool too small: "
                f"{len(test_pool)} < {test_quota}"
            )
        
        # Random sample from pools
        trainval_sample = trainval_pool.sample(n=build_quota + val_quota, random_state=rng)
        build_sample = trainval_sample.iloc[:build_quota]
        val_sample = trainval_sample.iloc[build_quota:]
        
        test_sample = test_pool.sample(n=test_quota, random_state=rng)
        
        build_dfs.append(build_sample)
        val_dfs.append(val_sample)
        test_dfs.append(test_sample)
    
    # Concatenate and shuffle
    build = pd.concat(build_dfs, ignore_index=True).sample(frac=1.0, random_state=rng).reset_index(drop=True)
    val = pd.concat(val_dfs, ignore_index=True).sample(frac=1.0, random_state=rng).reset_index(drop=True)
    test = pd.concat(test_dfs, ignore_index=True).sample(frac=1.0, random_state=rng).reset_index(drop=True)
    
    if verbose:
        print(f"\n✓ Time-ordered splits created")
    
    return {
        'build': build,
        'val': val,
        'test': test
    }


def save_splits(
    splits: Dict[str, pd.DataFrame],
    dataset: str,
    output_dir: str = "data/splits",
    time_ordered: bool = False
) -> Dict[str, str]:
    """
    Save splits to Parquet files.
    
    Args:
        splits: Dictionary with 'build', 'val', 'test' DataFrames
        dataset: 'bot' or 'ton'
        output_dir: Output directory
        time_ordered: Whether these are time-ordered splits
    
    Returns:
        Dictionary mapping split names to file paths
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    suffix = "_time" if time_ordered else ""
    
    saved_files = {}
    for split_name, df in splits.items():
        filename = f"{dataset}{suffix}_{split_name}.parquet"
        filepath = output_path / filename
        
        df.to_parquet(filepath, index=False, engine='pyarrow')
        saved_files[split_name] = str(filepath)
        
        print(f"  Saved {split_name:5s}: {filepath} ({len(df):,} rows)")
    
    return saved_files


def load_splits(
    dataset: str,
    splits_dir: str = "data/splits",
    time_ordered: bool = False
) -> Dict[str, pd.DataFrame]:
    """
    Load previously saved splits.
    
    Args:
        dataset: 'bot' or 'ton'
        splits_dir: Directory containing split files
        time_ordered: Whether to load time-ordered splits
    
    Returns:
        Dictionary with 'build', 'val', 'test' DataFrames
    """
    splits_path = Path(splits_dir)
    suffix = "_time" if time_ordered else ""
    
    splits = {}
    for split_name in ['build', 'val', 'test']:
        filename = f"{dataset}{suffix}_{split_name}.parquet"
        filepath = splits_path / filename
        
        if not filepath.exists():
            raise FileNotFoundError(f"Split file not found: {filepath}")
        
        splits[split_name] = pd.read_parquet(filepath)
    
    return splits


def verify_split_disjointness(
    splits: Dict[str, pd.DataFrame],
    feature_columns: List[str]
) -> Tuple[bool, Dict[str, int]]:
    """
    Verify that splits have zero row overlap.
    
    Args:
        splits: Dictionary with split DataFrames
        feature_columns: Columns to use for computing row hashes
    
    Returns:
        (is_disjoint, overlap_counts) tuple
    """
    # Compute hashes for each split
    split_hashes = {}
    
    for split_name, df in splits.items():
        hashes = set()
        for idx, row in df.iterrows():
            hash_val = compute_row_hash(row, feature_columns)
            hashes.add(hash_val)
        split_hashes[split_name] = hashes
    
    # Check for overlaps
    overlaps = {}
    split_names = list(splits.keys())
    
    for i, name1 in enumerate(split_names):
        for name2 in split_names[i+1:]:
            overlap = split_hashes[name1] & split_hashes[name2]
            if overlap:
                overlaps[f"{name1}-{name2}"] = len(overlap)
    
    is_disjoint = len(overlaps) == 0
    
    return is_disjoint, overlaps


# Example usage
if __name__ == "__main__":
    # Test on small sample
    print("Testing data loading and splitting...")
    
    # Load small sample
    df = load_dataset('bot', nrows=10000)
    
    print(f"\nDataset shape: {df.shape}")
    print(f"Classes: {sorted(df['Attack'].unique())}")
    print(f"\nClass distribution:")
    print(df['Attack'].value_counts().sort_index())
    
    print("\n" + "="*60)
    print("Data loading module ready. Use scripts/make_splits.py for full processing.")


def create_splits_from_chunks(
    csv_path: str,
    dataset: str,
    seed: int = 42,
    config_path: str = "configs/classes.yaml",
    verbose: bool = True
) -> Dict[str, pd.DataFrame]:
    """
    Create class-balanced splits by sampling directly from chunked CSV reading.
    More memory-efficient for large datasets.
    
    Args:
        csv_path: Path to CSV file
        dataset: 'bot' or 'ton'
        seed: Random seed
        config_path: Path to config
        verbose: Print progress
    
    Returns:
        Dictionary with 'build', 'val', 'test' DataFrames
    """
    config = DataConfig(config_path)
    ds_config = config.get_dataset_config(dataset)
    
    build_quota = ds_config['build_per_class']
    val_quota = ds_config['val_per_class']
    test_quota = ds_config['test_per_class']
    total_quota = ds_config['total_per_class']
    
    classes = ds_config['classes']
    
    if verbose:
        print(f"\nCreating splits for {dataset} dataset (chunked mode):")
        print(f"  Quotas per class: build={build_quota}, val={val_quota}, test={test_quota}")
        print(f"  Seed: {seed}")
    
    # Initialize collectors per class
    class_samples = {cls: [] for cls in classes}
    class_counts = {cls: 0 for cls in classes}
    
    # Random state for sampling
    rng = np.random.RandomState(seed)
    
    # Read in chunks and sample
    chunksize = 100000
    total_rows_processed = 0
    
    if verbose:
        print(f"  Sampling from chunks...")
    
    for i, chunk in enumerate(pd.read_csv(csv_path, chunksize=chunksize)):
        # Filter to valid classes
        chunk_filtered = chunk[chunk['Attack'].isin(classes)]
        
        if len(chunk_filtered) == 0:
            continue
        
        # Sample from each class in this chunk
        for cls in classes:
            if class_counts[cls] >= total_quota * 3:  # Collect 3x to handle duplicates
                continue  # Already have enough for this class
            
            class_chunk = chunk_filtered[chunk_filtered['Attack'] == cls]
            
            if len(class_chunk) > 0:
                # Take all rows (don't sample yet - we'll shuffle and dedup later)
                needed = (total_quota * 3) - class_counts[cls]
                n_take = min(len(class_chunk), needed)
                
                # Take first n_take rows (we'll shuffle everything later)
                taken = class_chunk.iloc[:n_take].copy()
                class_samples[cls].append(taken)
                class_counts[cls] += n_take
        
        total_rows_processed += len(chunk)
        
        # Check if we have enough for all classes
        if all(count >= total_quota * 3 for count in class_counts.values()):
            if verbose:
                print(f"    * Collected enough samples for all classes after {total_rows_processed:,} rows")
            break
        
        if verbose and (i + 1) % 10 == 0:
            status = ", ".join([f"{cls}:{class_counts[cls]}/{total_quota*3}" for cls in classes])
            print(f"    Processed {total_rows_processed:,} rows - {status}")
    
    # Check if we got enough samples
    for cls in classes:
        if class_counts[cls] < total_quota:
            raise ValueError(
                f"Class '{cls}' only found {class_counts[cls]} flows, "
                f"need {total_quota} for balanced sampling"
            )
    
    # Concatenate samples per class and split
    build_dfs = []
    val_dfs = []
    test_dfs = []
    
    for cls in classes:
        # Concatenate all samples for this class
        class_df = pd.concat(class_samples[cls], ignore_index=True)
        
        if verbose:
            print(f"\n  {cls}: total collected = {len(class_df)}")
        
        # Drop any duplicate rows (by all columns)
        class_df = class_df.drop_duplicates().reset_index(drop=True)
        
        if verbose and len(class_df) < sum(len(c) for c in class_samples[cls]):
            dropped = sum(len(c) for c in class_samples[cls]) - len(class_df)
            print(f"    Dropped {dropped} duplicate rows")
        
        # We may have MORE than total_quota due to chunk sampling
        # Take exactly total_quota rows
        if len(class_df) > total_quota:
            class_df = class_df.iloc[:total_quota].reset_index(drop=True)
        
        if len(class_df) < total_quota:
            raise ValueError(
                f"Class '{cls}' only has {len(class_df)} unique flows after dedup, "
                f"need {total_quota}"
            )
        
        # Create shuffled index array
        indices = np.arange(len(class_df))
        rng.shuffle(indices)
        
        # Use shuffled indices to create splits (ensures no overlap)
        build_indices = indices[:build_quota]
        val_indices = indices[build_quota:build_quota + val_quota]
        test_indices = indices[build_quota + val_quota:build_quota + val_quota + test_quota]
        
        build_sample = class_df.iloc[build_indices].reset_index(drop=True)
        val_sample = class_df.iloc[val_indices].reset_index(drop=True)
        test_sample = class_df.iloc[test_indices].reset_index(drop=True)
        
        if verbose:
            print(f"    Split: build={len(build_sample)}, val={len(val_sample)}, test={len(test_sample)}")
        
        build_dfs.append(build_sample)
        val_dfs.append(val_sample)
        test_dfs.append(test_sample)
    
    # Concatenate all classes
    build = pd.concat(build_dfs, ignore_index=True).sample(frac=1.0, random_state=rng).reset_index(drop=True)
    val = pd.concat(val_dfs, ignore_index=True).sample(frac=1.0, random_state=rng).reset_index(drop=True)
    test = pd.concat(test_dfs, ignore_index=True).sample(frac=1.0, random_state=rng).reset_index(drop=True)
    
    if verbose:
        print(f"\n* Created splits:")
        print(f"    Build: {len(build):,} flows")
        print(f"    Val:   {len(val):,} flows")
        print(f"    Test:  {len(test):,} flows")
    
    return {
        'build': build,
        'val': val,
        'test': test
    }
