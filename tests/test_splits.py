"""
Unit tests for data splitting (src/data.py).

Tests cover:
- Split reproducibility with seed
- Class balance
- Disjointness
- Quota validation
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
import pandas as pd
import numpy as np
from src.data import DataConfig, create_splits, compute_row_hash


@pytest.fixture
def config():
    """Data configuration."""
    return DataConfig()


@pytest.fixture
def sample_data():
    """Create sample balanced dataset."""
    np.random.seed(42)
    
    data = []
    classes = ['ClassA', 'ClassB', 'ClassC']
    
    for cls in classes:
        for i in range(100):  # 100 samples per class
            data.append({
                'IPV4_SRC_ADDR': f'192.168.1.{i}',
                'IPV4_DST_ADDR': f'10.0.0.{i}',
                'L4_DST_PORT': np.random.randint(1, 65535),
                'PROTOCOL': np.random.choice([6, 17, 1]),
                'IN_BYTES': np.random.randint(100, 10000),
                'OUT_BYTES': np.random.randint(100, 10000),
                'IN_PKTS': np.random.randint(1, 100),
                'OUT_PKTS': np.random.randint(1, 100),
                'FLOW_DURATION_MILLISECONDS': np.random.rand() * 1000,
                'SRC_TO_DST_IAT_AVG': np.random.rand() * 100,
                'DST_TO_SRC_IAT_AVG': np.random.rand() * 100,
                'SRC_TO_DST_AVG_THROUGHPUT': np.random.rand() * 10000,
                'DST_TO_SRC_AVG_THROUGHPUT': np.random.rand() * 10000,
                'TCP_FLAGS': np.random.randint(0, 256),
                'Attack': cls
            })
    
    return pd.DataFrame(data)


def test_config_loading():
    """Test configuration loads correctly."""
    config = DataConfig()
    
    assert config.seed == 42
    assert 'bot_iot' in config.config
    assert 'ton_iot' in config.config
    
    bot_config = config.get_dataset_config('bot')
    assert 'classes' in bot_config
    assert 'build_per_class' in bot_config


def test_row_hash_consistency():
    """Test row hash is consistent."""
    row = pd.Series({
        'IPV4_SRC_ADDR': '192.168.1.1',
        'IN_BYTES': 1500,
        'OUT_BYTES': 500,
        'PROTOCOL': 6
    })
    
    features = ['IPV4_SRC_ADDR', 'IN_BYTES', 'OUT_BYTES', 'PROTOCOL']
    
    hash1 = compute_row_hash(row, features)
    hash2 = compute_row_hash(row, features)
    
    assert hash1 == hash2
    assert isinstance(hash1, str)
    assert len(hash1) == 64  # SHA256 hex


def test_row_hash_different():
    """Test different rows produce different hashes."""
    row1 = pd.Series({'IPV4_SRC_ADDR': '192.168.1.1', 'IN_BYTES': 1500})
    row2 = pd.Series({'IPV4_SRC_ADDR': '192.168.1.2', 'IN_BYTES': 1500})
    
    features = ['IPV4_SRC_ADDR', 'IN_BYTES']
    
    hash1 = compute_row_hash(row1, features)
    hash2 = compute_row_hash(row2, features)
    
    assert hash1 != hash2


def test_split_reproducibility(sample_data):
    """Test splits are reproducible with same seed."""
    # Adjust sample data to have class 'Benign' instead of 'ClassA'
    sample_data['Attack'] = sample_data['Attack'].replace('ClassA', 'Benign')
    sample_data['Attack'] = sample_data['Attack'].replace('ClassB', 'DDoS')
    sample_data['Attack'] = sample_data['Attack'].replace('ClassC', 'DoS')
    
    # Need to create a temporary config
    import yaml
    import tempfile
    
    temp_config = {
        'seed': 42,
        'bot_iot': {
            'classes': ['Benign', 'DDoS', 'DoS'],
            'build_per_class': 50,
            'val_per_class': 25,
            'test_per_class': 25,
            'total_per_class': 100
        }
    }
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        yaml.dump(temp_config, f)
        temp_path = f.name
    
    try:
        splits1 = create_splits(sample_data, 'bot', seed=42, config_path=temp_path, verbose=False)
        splits2 = create_splits(sample_data, 'bot', seed=42, config_path=temp_path, verbose=False)
        
        # Check same sizes
        assert len(splits1['build']) == len(splits2['build'])
        assert len(splits1['val']) == len(splits2['val'])
        assert len(splits1['test']) == len(splits2['test'])
        
        # Check same content (by comparing first few rows)
        pd.testing.assert_frame_equal(
            splits1['build'].head(10).reset_index(drop=True),
            splits2['build'].head(10).reset_index(drop=True)
        )
    finally:
        Path(temp_path).unlink()


def test_split_class_balance(sample_data):
    """Test splits have correct class balance."""
    sample_data['Attack'] = sample_data['Attack'].replace('ClassA', 'Benign')
    sample_data['Attack'] = sample_data['Attack'].replace('ClassB', 'DDoS')
    sample_data['Attack'] = sample_data['Attack'].replace('ClassC', 'DoS')
    
    import yaml
    import tempfile
    
    temp_config = {
        'seed': 42,
        'bot_iot': {
            'classes': ['Benign', 'DDoS', 'DoS'],
            'build_per_class': 50,
            'val_per_class': 25,
            'test_per_class': 25,
            'total_per_class': 100
        }
    }
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        yaml.dump(temp_config, f)
        temp_path = f.name
    
    try:
        splits = create_splits(sample_data, 'bot', seed=42, config_path=temp_path, verbose=False)
        
        # Check build split
        build_counts = splits['build']['Attack'].value_counts()
        assert all(build_counts == 50)
        
        # Check val split
        val_counts = splits['val']['Attack'].value_counts()
        assert all(val_counts == 25)
        
        # Check test split
        test_counts = splits['test']['Attack'].value_counts()
        assert all(test_counts == 25)
        
    finally:
        Path(temp_path).unlink()


def test_split_sizes(sample_data):
    """Test split sizes match quotas."""
    sample_data['Attack'] = sample_data['Attack'].replace('ClassA', 'Benign')
    sample_data['Attack'] = sample_data['Attack'].replace('ClassB', 'DDoS')
    sample_data['Attack'] = sample_data['Attack'].replace('ClassC', 'DoS')
    
    import yaml
    import tempfile
    
    temp_config = {
        'seed': 42,
        'bot_iot': {
            'classes': ['Benign', 'DDoS', 'DoS'],
            'build_per_class': 50,
            'val_per_class': 25,
            'test_per_class': 25,
            'total_per_class': 100
        }
    }
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        yaml.dump(temp_config, f)
        temp_path = f.name
    
    try:
        splits = create_splits(sample_data, 'bot', seed=42, config_path=temp_path, verbose=False)
        
        assert len(splits['build']) == 50 * 3  # 3 classes
        assert len(splits['val']) == 25 * 3
        assert len(splits['test']) == 25 * 3
        
    finally:
        Path(temp_path).unlink()


def test_split_different_seeds(sample_data):
    """Test different seeds produce different splits."""
    sample_data['Attack'] = sample_data['Attack'].replace('ClassA', 'Benign')
    sample_data['Attack'] = sample_data['Attack'].replace('ClassB', 'DDoS')
    sample_data['Attack'] = sample_data['Attack'].replace('ClassC', 'DoS')
    
    import yaml
    import tempfile
    
    temp_config = {
        'seed': 42,
        'bot_iot': {
            'classes': ['Benign', 'DDoS', 'DoS'],
            'build_per_class': 50,
            'val_per_class': 25,
            'test_per_class': 25,
            'total_per_class': 100
        }
    }
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        yaml.dump(temp_config, f)
        temp_path = f.name
    
    try:
        splits1 = create_splits(sample_data, 'bot', seed=42, config_path=temp_path, verbose=False)
        splits2 = create_splits(sample_data, 'bot', seed=99, config_path=temp_path, verbose=False)
        
        # Sizes should be same
        assert len(splits1['build']) == len(splits2['build'])
        
        # But content should differ (check if first rows are different)
        try:
            pd.testing.assert_frame_equal(
                splits1['build'].head(10).reset_index(drop=True),
                splits2['build'].head(10).reset_index(drop=True)
            )
            # If we get here, they're the same (unlikely but possible)
            # Try more rows
            pd.testing.assert_frame_equal(
                splits1['build'],
                splits2['build']
            )
            pytest.fail("Different seeds produced identical splits (extremely unlikely)")
        except AssertionError:
            # Expected - splits should be different
            pass
            
    finally:
        Path(temp_path).unlink()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
