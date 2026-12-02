"""
Feature Engineering for CRAG-MAIDS

Implements dual feature representation:
1. Text form (channel B + LLM prompt): Flow serialized to JSON with protocol names
2. Numeric vector (channel A): log1p + z-score, one-hots, TCP flag bits

Both representations come from the SAME flow - they must stay synchronized.
"""

import json
from typing import Dict, Any, List, Optional, Tuple

import numpy as np
import pandas as pd
import yaml
from sklearn.preprocessing import StandardScaler
import joblib
from pathlib import Path


class FeatureConfig:
    """Configuration for feature extraction."""
    
    def __init__(self, config_path: str = "configs/classes.yaml"):
        """Load configuration."""
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.protocol_map = self.config.get('protocol_map', {})
        self.service_ports = self.config.get('service_ports', [])
        self.port_ranges = self.config.get('port_ranges', {})
        self.tcp_flag_names = self.config.get('tcp_flags', [])
        
        # 14 required features
        self.feature_groups = self.config.get('feature_groups', {})
        
        # Build flat list of all features
        self.all_features = []
        for group_features in self.feature_groups.values():
            self.all_features.extend(group_features)


def protocol_number_to_name(protocol_num: int, protocol_map: Dict[int, str]) -> str:
    """
    Convert protocol number to human-readable name.
    
    Args:
        protocol_num: IP protocol number
        protocol_map: Mapping from number to name
    
    Returns:
        Protocol name or "PROTOCOL_{num}" if unknown
    """
    if pd.isna(protocol_num):
        return "UNKNOWN"
    
    proto_int = int(protocol_num)
    return protocol_map.get(proto_int, f"PROTOCOL_{proto_int}")


def to_json(row: pd.Series, config: FeatureConfig) -> str:
    """
    Convert a flow to JSON text representation for channel B and LLM prompts.
    
    Protocol numbers are mapped to names (6 → TCP, 17 → UDP, etc.).
    This is exactly the form the LLM sees.
    
    Args:
        row: DataFrame row with flow features
        config: FeatureConfig instance
    
    Returns:
        JSON string
    """
    # Build JSON object
    flow_obj = {}
    
    # Identifiers
    flow_obj['src_ip'] = str(row.get('IPV4_SRC_ADDR', 'unknown'))
    flow_obj['dst_ip'] = str(row.get('IPV4_DST_ADDR', 'unknown'))
    flow_obj['dst_port'] = int(row.get('L4_DST_PORT', 0)) if not pd.isna(row.get('L4_DST_PORT')) else 0
    flow_obj['protocol'] = protocol_number_to_name(
        row.get('PROTOCOL'),
        config.protocol_map
    )
    
    # Volume (bytes and packets)
    flow_obj['in_bytes'] = int(row.get('IN_BYTES', 0)) if not pd.isna(row.get('IN_BYTES')) else 0
    flow_obj['out_bytes'] = int(row.get('OUT_BYTES', 0)) if not pd.isna(row.get('OUT_BYTES')) else 0
    flow_obj['in_packets'] = int(row.get('IN_PKTS', 0)) if not pd.isna(row.get('IN_PKTS')) else 0
    flow_obj['out_packets'] = int(row.get('OUT_PKTS', 0)) if not pd.isna(row.get('OUT_PKTS')) else 0
    
    # Timing (milliseconds, microseconds)
    flow_obj['duration_ms'] = float(row.get('FLOW_DURATION_MILLISECONDS', 0.0)) if not pd.isna(row.get('FLOW_DURATION_MILLISECONDS')) else 0.0
    flow_obj['src_to_dst_iat_avg'] = float(row.get('SRC_TO_DST_IAT_AVG', 0.0)) if not pd.isna(row.get('SRC_TO_DST_IAT_AVG')) else 0.0
    flow_obj['dst_to_src_iat_avg'] = float(row.get('DST_TO_SRC_IAT_AVG', 0.0)) if not pd.isna(row.get('DST_TO_SRC_IAT_AVG')) else 0.0
    
    # Throughput (bits per second)
    flow_obj['src_to_dst_throughput'] = float(row.get('SRC_TO_DST_AVG_THROUGHPUT', 0.0)) if not pd.isna(row.get('SRC_TO_DST_AVG_THROUGHPUT')) else 0.0
    flow_obj['dst_to_src_throughput'] = float(row.get('DST_TO_SRC_AVG_THROUGHPUT', 0.0)) if not pd.isna(row.get('DST_TO_SRC_AVG_THROUGHPUT')) else 0.0
    
    # TCP flags (as integer)
    flow_obj['tcp_flags'] = int(row.get('TCP_FLAGS', 0)) if not pd.isna(row.get('TCP_FLAGS')) else 0
    
    # Convert to compact JSON (single line)
    return json.dumps(flow_obj, separators=(',', ':'))


def tcp_flags_to_bits(tcp_flags: int) -> np.ndarray:
    """
    Convert TCP flags integer to 8-bit array.
    
    Bits: FIN, SYN, RST, PSH, ACK, URG, ECE, CWR
    
    Args:
        tcp_flags: TCP flags as integer (0-255)
    
    Returns:
        8-element binary array
    """
    if pd.isna(tcp_flags):
        return np.zeros(8, dtype=np.float32)
    
    flags_int = int(tcp_flags)
    bits = np.zeros(8, dtype=np.float32)
    
    for i in range(8):
        if flags_int & (1 << i):
            bits[i] = 1.0
    
    return bits


def port_to_features(port: int, service_ports: List[int], port_ranges: Dict) -> np.ndarray:
    """
    Convert port number to one-hot + range bucket features.
    
    Args:
        port: Port number (0-65535)
        service_ports: List of common service ports for one-hot
        port_ranges: Dictionary with 'low', 'registered', 'dynamic' ranges
    
    Returns:
        Feature vector: [one_hot_service_ports..., bucket_low, bucket_reg, bucket_dyn]
    """
    if pd.isna(port):
        port = 0
    
    port_int = int(port)
    
    # One-hot for service ports
    one_hot = np.zeros(len(service_ports), dtype=np.float32)
    if port_int in service_ports:
        idx = service_ports.index(port_int)
        one_hot[idx] = 1.0
    
    # Range buckets
    bucket_low = 1.0 if port_ranges['low'][0] <= port_int <= port_ranges['low'][1] else 0.0
    bucket_reg = 1.0 if port_ranges['registered'][0] <= port_int <= port_ranges['registered'][1] else 0.0
    bucket_dyn = 1.0 if port_ranges['dynamic'][0] <= port_int <= port_ranges['dynamic'][1] else 0.0
    
    return np.concatenate([one_hot, [bucket_low, bucket_reg, bucket_dyn]])


def protocol_to_one_hot(protocol: int) -> np.ndarray:
    """
    Convert protocol number to one-hot: [TCP, UDP, ICMP, OTHER].
    
    Args:
        protocol: IP protocol number
    
    Returns:
        4-element one-hot vector
    """
    if pd.isna(protocol):
        return np.array([0, 0, 0, 1], dtype=np.float32)  # OTHER
    
    proto_int = int(protocol)
    
    if proto_int == 6:  # TCP
        return np.array([1, 0, 0, 0], dtype=np.float32)
    elif proto_int == 17:  # UDP
        return np.array([0, 1, 0, 0], dtype=np.float32)
    elif proto_int == 1:  # ICMP
        return np.array([0, 0, 1, 0], dtype=np.float32)
    else:  # OTHER
        return np.array([0, 0, 0, 1], dtype=np.float32)


def to_vector(
    row: pd.Series,
    scaler: Optional[StandardScaler],
    config: FeatureConfig,
    include_ips: bool = False
) -> np.ndarray:
    """
    Convert a flow to numeric vector for channel A.
    
    Feature groups:
    - Volume/timing/throughput: log1p + z-score (if scaler provided)
    - Protocol: one-hot [TCP, UDP, ICMP, OTHER]
    - Port: one-hot for service ports + 3 range buckets
    - TCP flags: 8 bits
    - IPs: optionally 8 octets (4 src + 4 dst) for E0b test
    
    Args:
        row: DataFrame row
        scaler: Fitted StandardScaler (or None to skip scaling)
        config: FeatureConfig instance
        include_ips: Whether to include IP octets (E0b test only)
    
    Returns:
        Numeric feature vector
    """
    features = []
    
    # === Heavy-tailed counts: log1p transform ===
    volume_timing_features = [
        'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
        'FLOW_DURATION_MILLISECONDS', 'SRC_TO_DST_IAT_AVG', 'DST_TO_SRC_IAT_AVG',
        'SRC_TO_DST_AVG_THROUGHPUT', 'DST_TO_SRC_AVG_THROUGHPUT'
    ]
    
    volume_timing_values = []
    for feat in volume_timing_features:
        val = row.get(feat, 0.0)
        # Handle NaN, inf, negative
        if pd.isna(val) or np.isinf(val) or val < 0:
            val = 0.0
        volume_timing_values.append(np.log1p(val))
    
    volume_timing_array = np.array(volume_timing_values, dtype=np.float32)
    
    # Apply z-score scaling if scaler provided
    if scaler is not None:
        volume_timing_array = scaler.transform(volume_timing_array.reshape(1, -1))[0]
    
    features.append(volume_timing_array)
    
    # === Protocol one-hot ===
    protocol_feat = protocol_to_one_hot(row.get('PROTOCOL'))
    features.append(protocol_feat)
    
    # === Port features ===
    port_feat = port_to_features(
        row.get('L4_DST_PORT'),
        config.service_ports,
        config.port_ranges
    )
    features.append(port_feat)
    
    # === TCP flags (8 bits) ===
    tcp_feat = tcp_flags_to_bits(row.get('TCP_FLAGS'))
    features.append(tcp_feat)
    
    # === IP addresses (optional, E0b only) ===
    if include_ips:
        # Extract octets from IP strings
        src_ip = str(row.get('IPV4_SRC_ADDR', '0.0.0.0'))
        dst_ip = str(row.get('IPV4_DST_ADDR', '0.0.0.0'))
        
        try:
            src_octets = [int(x) / 255.0 for x in src_ip.split('.')]
            dst_octets = [int(x) / 255.0 for x in dst_ip.split('.')]
        except:
            src_octets = [0.0, 0.0, 0.0, 0.0]
            dst_octets = [0.0, 0.0, 0.0, 0.0]
        
        ip_feat = np.array(src_octets + dst_octets, dtype=np.float32)
        features.append(ip_feat)
    
    # Concatenate all features
    return np.concatenate(features)


def fit_scaler(
    df: pd.DataFrame,
    config: FeatureConfig,
    save_path: Optional[str] = None
) -> StandardScaler:
    """
    Fit StandardScaler on the build split ONLY.
    
    Computes mean and std for log1p-transformed volume/timing features.
    
    Args:
        df: Build split DataFrame
        config: FeatureConfig instance
        save_path: Optional path to save fitted scaler
    
    Returns:
        Fitted StandardScaler
    """
    volume_timing_features = [
        'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
        'FLOW_DURATION_MILLISECONDS', 'SRC_TO_DST_IAT_AVG', 'DST_TO_SRC_IAT_AVG',
        'SRC_TO_DST_AVG_THROUGHPUT', 'DST_TO_SRC_AVG_THROUGHPUT'
    ]
    
    # Extract and transform
    values_list = []
    for _, row in df.iterrows():
        row_values = []
        for feat in volume_timing_features:
            val = row.get(feat, 0.0)
            # Handle NaN, inf, negative
            if pd.isna(val) or np.isinf(val) or val < 0:
                val = 0.0
            row_values.append(np.log1p(val))
        values_list.append(row_values)
    
    # Convert to array
    values_array = np.array(values_list, dtype=np.float32)
    
    # Fit scaler
    scaler = StandardScaler()
    scaler.fit(values_array)
    
    print(f"  Fitted scaler on {len(df):,} build samples")
    print(f"  Feature means: {scaler.mean_[:3]}... (showing first 3)")
    print(f"  Feature stds:  {scaler.scale_[:3]}... (showing first 3)")
    
    # Save if path provided
    if save_path:
        Path(save_path).parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(scaler, save_path)
        print(f"  Saved scaler to {save_path}")
    
    return scaler


def load_scaler(path: str) -> StandardScaler:
    """Load a saved StandardScaler."""
    return joblib.load(path)


def compute_vector_dimension(config: FeatureConfig, include_ips: bool = False) -> int:
    """
    Compute the dimension of the numeric feature vector.
    
    Args:
        config: FeatureConfig instance
        include_ips: Whether IPs are included
    
    Returns:
        Vector dimension
    """
    dim = 0
    
    # Volume/timing/throughput: 9 features
    dim += 9
    
    # Protocol one-hot: 4 features (TCP, UDP, ICMP, OTHER)
    dim += 4
    
    # Port: len(service_ports) + 3 range buckets
    dim += len(config.service_ports) + 3
    
    # TCP flags: 8 bits
    dim += 8
    
    # IPs: 8 octets (optional)
    if include_ips:
        dim += 8
    
    return dim


def process_dataframe(
    df: pd.DataFrame,
    scaler: Optional[StandardScaler],
    config: FeatureConfig,
    include_ips: bool = False,
    verbose: bool = True
) -> Tuple[List[str], np.ndarray]:
    """
    Process a DataFrame to extract both text and numeric features.
    
    Args:
        df: Input DataFrame
        scaler: Fitted StandardScaler (or None)
        config: FeatureConfig instance
        include_ips: Whether to include IP octets
        verbose: Print progress
    
    Returns:
        (text_list, vector_array) tuple
    """
    if verbose:
        print(f"Processing {len(df):,} flows...")
    
    text_list = []
    vector_list = []
    
    for idx, row in df.iterrows():
        # Text representation
        text = to_json(row, config)
        text_list.append(text)
        
        # Numeric vector
        vector = to_vector(row, scaler, config, include_ips=include_ips)
        vector_list.append(vector)
    
    vector_array = np.array(vector_list, dtype=np.float32)
    
    if verbose:
        print(f"  Text samples: {len(text_list)}")
        print(f"  Vector shape: {vector_array.shape}")
        print(f"  Vector has NaN: {np.isnan(vector_array).any()}")
        print(f"  Vector has inf: {np.isinf(vector_array).any()}")
    
    return text_list, vector_array


# Example usage
if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from src.data import load_dataset
    
    print("Testing feature extraction...")
    
    # Load small sample
    df = load_dataset('bot', nrows=100, verbose=False)
    config = FeatureConfig()
    
    # Test single row
    row = df.iloc[0]
    
    print(f"\n=== Text Representation ===")
    text = to_json(row, config)
    print(text)
    
    print(f"\n=== Numeric Vector (no scaler) ===")
    vector = to_vector(row, None, config, include_ips=False)
    print(f"Dimension: {len(vector)}")
    print(f"Sample values: {vector[:10]}")
    
    print(f"\n=== With IPs ===")
    vector_with_ips = to_vector(row, None, config, include_ips=True)
    print(f"Dimension: {len(vector_with_ips)}")
    
    expected_dim = compute_vector_dimension(config, include_ips=False)
    expected_dim_with_ips = compute_vector_dimension(config, include_ips=True)
    
    print(f"\n=== Dimension Check ===")
    print(f"Expected (no IPs): {expected_dim}, Actual: {len(vector)}")
    print(f"Expected (with IPs): {expected_dim_with_ips}, Actual: {len(vector_with_ips)}")
    
    print(f"\n✓ Feature extraction module ready")
