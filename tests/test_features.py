"""
Unit tests for feature extraction (src/features.py).

Tests cover:
- NaN/inf handling
- Protocol mapping
- Vector dimensions
- TCP flag extraction
- Port encoding
- Feature ranges
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
import numpy as np
import pandas as pd
from src.features import (
    FeatureConfig,
    to_json,
    to_vector,
    tcp_flags_to_bits,
    port_to_features,
    protocol_to_one_hot,
    protocol_number_to_name,
    compute_vector_dimension
)


@pytest.fixture
def config():
    """Feature configuration."""
    return FeatureConfig()


@pytest.fixture
def sample_row():
    """Create a sample flow row."""
    return pd.Series({
        'IPV4_SRC_ADDR': '192.168.1.1',
        'IPV4_DST_ADDR': '10.0.0.1',
        'L4_DST_PORT': 80,
        'PROTOCOL': 6,  # TCP
        'IN_BYTES': 1500,
        'OUT_BYTES': 500,
        'IN_PKTS': 10,
        'OUT_PKTS': 5,
        'FLOW_DURATION_MILLISECONDS': 1000.0,
        'SRC_TO_DST_IAT_AVG': 100.0,
        'DST_TO_SRC_IAT_AVG': 50.0,
        'SRC_TO_DST_AVG_THROUGHPUT': 12000.0,
        'DST_TO_SRC_AVG_THROUGHPUT': 4000.0,
        'TCP_FLAGS': 18,  # SYN + ACK
        'Attack': 'Benign'
    })


def test_protocol_mapping(config):
    """Test protocol number to name mapping."""
    assert protocol_number_to_name(6, config.protocol_map) == "TCP"
    assert protocol_number_to_name(17, config.protocol_map) == "UDP"
    assert protocol_number_to_name(1, config.protocol_map) == "ICMP"
    assert protocol_number_to_name(99, config.protocol_map) == "PROTOCOL_99"
    assert protocol_number_to_name(np.nan, config.protocol_map) == "UNKNOWN"


def test_tcp_flags_extraction():
    """Test TCP flag bit extraction."""
    # SYN (0x02) + ACK (0x10) = 18
    flags = tcp_flags_to_bits(18)
    assert len(flags) == 8
    assert flags[1] == 1  # SYN
    assert flags[4] == 1  # ACK
    assert flags[0] == 0  # FIN
    assert flags[2] == 0  # RST
    
    # Test NaN handling
    flags_nan = tcp_flags_to_bits(np.nan)
    assert len(flags_nan) == 8
    assert all(flags_nan == 0)


def test_protocol_one_hot():
    """Test protocol one-hot encoding."""
    tcp = protocol_to_one_hot(6)
    assert len(tcp) == 4
    assert tcp[0] == 1  # TCP
    assert sum(tcp) == 1
    
    udp = protocol_to_one_hot(17)
    assert udp[1] == 1  # UDP
    
    icmp = protocol_to_one_hot(1)
    assert icmp[2] == 1  # ICMP
    
    other = protocol_to_one_hot(99)
    assert other[3] == 1  # OTHER
    
    # Test NaN
    nan_proto = protocol_to_one_hot(np.nan)
    assert nan_proto[3] == 1  # Defaults to OTHER


def test_port_features(config):
    """Test port encoding."""
    # Service port (HTTP)
    port_80 = port_to_features(80, config.service_ports, config.port_ranges)
    assert len(port_80) == 11  # 8 service + 3 buckets
    assert port_80[4] == 1  # HTTP is at index 4
    assert port_80[8] == 1  # Well-known range
    
    # Non-service port in registered range
    port_8000 = port_to_features(8000, config.service_ports, config.port_ranges)
    assert port_8000[9] == 1  # Registered range
    
    # Dynamic port
    port_50000 = port_to_features(50000, config.service_ports, config.port_ranges)
    assert port_50000[10] == 1  # Dynamic range
    
    # NaN handling (converts to port 0, which is outside all ranges)
    port_nan = port_to_features(np.nan, config.service_ports, config.port_ranges)
    assert len(port_nan) == 11
    assert np.sum(port_nan) == 0  # Port 0 is not in any service or range


def test_vector_dimension(config):
    """Test vector dimension calculation."""
    dim_no_ips = compute_vector_dimension(config, include_ips=False)
    assert dim_no_ips == 32  # 9 + 4 + 11 + 8
    
    dim_with_ips = compute_vector_dimension(config, include_ips=True)
    assert dim_with_ips == 40  # 32 + 8


def test_to_json_basic(sample_row, config):
    """Test JSON conversion."""
    json_str = to_json(sample_row, config)
    
    assert isinstance(json_str, str)
    assert '"protocol":"TCP"' in json_str
    assert '"dst_port":80' in json_str
    assert '"in_bytes":1500' in json_str


def test_to_json_nan_handling(config):
    """Test JSON conversion with NaN values."""
    row_with_nan = pd.Series({
        'IPV4_SRC_ADDR': '192.168.1.1',
        'IPV4_DST_ADDR': '10.0.0.1',
        'L4_DST_PORT': np.nan,
        'PROTOCOL': np.nan,
        'IN_BYTES': np.nan,
        'OUT_BYTES': 0,
        'IN_PKTS': np.nan,
        'OUT_PKTS': 0,
        'FLOW_DURATION_MILLISECONDS': np.nan,
        'SRC_TO_DST_IAT_AVG': np.nan,
        'DST_TO_SRC_IAT_AVG': np.nan,
        'SRC_TO_DST_AVG_THROUGHPUT': np.nan,
        'DST_TO_SRC_AVG_THROUGHPUT': np.nan,
        'TCP_FLAGS': np.nan,
    })
    
    json_str = to_json(row_with_nan, config)
    assert isinstance(json_str, str)
    # Should have zeros/defaults, not NaN
    assert 'nan' not in json_str.lower()
    assert 'null' not in json_str.lower()


def test_to_vector_basic(sample_row, config):
    """Test numeric vector conversion."""
    vector = to_vector(sample_row, None, config, include_ips=False)
    
    assert len(vector) == 32
    assert not np.isnan(vector).any()
    assert not np.isinf(vector).any()
    
    # First 9 should be log1p transformed (no scaling yet)
    assert vector[0] > 0  # log1p(1500) > 0
    
    # Protocol should be one-hot
    assert vector[9:13].sum() == 1  # Exactly one protocol
    
    # TCP flags should be binary
    assert all((vector[-8:] == 0) | (vector[-8:] == 1))


def test_to_vector_with_ips(sample_row, config):
    """Test vector with IP features."""
    vector = to_vector(sample_row, None, config, include_ips=True)
    
    assert len(vector) == 40
    
    # Last 8 should be IP octets normalized to [0, 1]
    ip_features = vector[-8:]
    assert all((ip_features >= 0) & (ip_features <= 1))


def test_to_vector_nan_handling(config):
    """Test vector conversion with NaN values."""
    row_with_nan = pd.Series({
        'IPV4_SRC_ADDR': '192.168.1.1',
        'IPV4_DST_ADDR': '10.0.0.1',
        'L4_DST_PORT': 80,
        'PROTOCOL': 6,
        'IN_BYTES': np.nan,
        'OUT_BYTES': np.inf,
        'IN_PKTS': -100,  # Negative
        'OUT_PKTS': 5,
        'FLOW_DURATION_MILLISECONDS': np.nan,
        'SRC_TO_DST_IAT_AVG': np.nan,
        'DST_TO_SRC_IAT_AVG': np.nan,
        'SRC_TO_DST_AVG_THROUGHPUT': np.nan,
        'DST_TO_SRC_AVG_THROUGHPUT': np.nan,
        'TCP_FLAGS': 18,
    })
    
    vector = to_vector(row_with_nan, None, config, include_ips=False)
    
    # Should handle NaN/inf/negative gracefully
    assert not np.isnan(vector).any()
    assert not np.isinf(vector).any()
    
    # NaN/inf/negative should become 0 before log1p
    # log1p(0) = 0
    assert vector[0] == 0  # IN_BYTES was NaN
    assert vector[1] == 0  # OUT_BYTES was inf
    assert vector[2] == 0  # IN_PKTS was negative


def test_to_vector_zero_duration(config):
    """Test zero-duration flow handling."""
    row_zero = pd.Series({
        'IPV4_SRC_ADDR': '192.168.1.1',
        'IPV4_DST_ADDR': '10.0.0.1',
        'L4_DST_PORT': 80,
        'PROTOCOL': 6,
        'IN_BYTES': 100,
        'OUT_BYTES': 50,
        'IN_PKTS': 1,
        'OUT_PKTS': 1,
        'FLOW_DURATION_MILLISECONDS': 0.0,  # Zero duration
        'SRC_TO_DST_IAT_AVG': 0.0,
        'DST_TO_SRC_IAT_AVG': 0.0,
        'SRC_TO_DST_AVG_THROUGHPUT': 0.0,
        'DST_TO_SRC_AVG_THROUGHPUT': 0.0,
        'TCP_FLAGS': 2,
    })
    
    vector = to_vector(row_zero, None, config, include_ips=False)
    
    # Should handle zero values (log1p(0) = 0)
    assert not np.isnan(vector).any()
    assert not np.isinf(vector).any()


def test_vector_consistency(sample_row, config):
    """Test that same input produces same output."""
    vector1 = to_vector(sample_row, None, config, include_ips=False)
    vector2 = to_vector(sample_row, None, config, include_ips=False)
    
    assert np.allclose(vector1, vector2)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
