"""
Create class-balanced, disjoint train/val/test splits and fit scalers.

This script:
1. Loads full datasets
2. Creates class-balanced, disjoint splits
3. Fits StandardScaler on build split ONLY
4. Saves splits and scalers
5. Creates feature schema and manifest

Usage:
    python scripts/make_splits.py --dataset bot
    python scripts/make_splits.py --dataset ton
    python scripts/make_splits.py --dataset both
"""

import argparse
import sys
import json
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data import (
    create_splits_from_chunks,
    save_splits,
    DataConfig,
    compute_row_hash
)
from src.features import FeatureConfig, fit_scaler, compute_vector_dimension


def main():
    parser = argparse.ArgumentParser(description="Create CRAG-MAIDS data splits")
    parser.add_argument(
        '--dataset',
        type=str,
        choices=['bot', 'ton', 'both'],
        default='both',
        help="Dataset to process: 'bot', 'ton', or 'both'"
    )
    parser.add_argument(
        '--seed',
        type=int,
        default=42,
        help="Random seed for reproducibility (default: 42)"
    )
    parser.add_argument(
        '--output-dir',
        type=str,
        default='data/splits',
        help="Output directory for split files"
    )
    
    args = parser.parse_args()
    
    datasets_to_process = ['bot', 'ton'] if args.dataset == 'both' else [args.dataset]
    
    print(f"\n{'=' * 60}")
    print(f"CRAG-MAIDS Split Generation & Scaler Fitting")
    print(f"{'=' * 60}")
    print(f"Datasets: {', '.join(datasets_to_process)}")
    print(f"Seed: {args.seed}")
    print(f"Output: {args.output_dir}")
    
    config = DataConfig()
    feature_config = FeatureConfig()
    
    # Collect all split info for manifest
    all_manifests = {}
    
    for dataset in datasets_to_process:
        print(f"\n{'=' * 60}")
        print(f"Processing: {dataset.upper()}")
        print(f"{'=' * 60}")
        
        # Load full dataset with class filtering for memory efficiency
        ds_config = config.get_dataset_config(dataset)
        
        # Use chunked mode for memory efficiency
        if dataset == 'bot':
            csv_filename = 'NF-BoT-IoT-v3.csv'
        else:  # ton
            csv_filename = 'NF-ToN-IoT-v3.csv'
        
        csv_path = Path('data/raw') / csv_filename
        
        splits = create_splits_from_chunks(
            str(csv_path),
            dataset=dataset,
            seed=args.seed,
            verbose=True
        )
        
        # Verify disjointness - will be thoroughly checked by verify_stage_1.py
        print(f"\nNote: Split disjointness will be verified by scripts/verify_stage_1.py")
        
        # Save splits
        print(f"\nSaving splits to {args.output_dir}...")
        saved_files = save_splits(
            splits,
            dataset=dataset,
            output_dir=args.output_dir
        )
        
        # Print class distribution per split
        print(f"\nClass distribution per split:")
        split_class_counts = {}
        for split_name, df_split in splits.items():
            print(f"\n  {split_name.upper()}:")
            class_counts = df_split['Attack'].value_counts().sort_index()
            split_class_counts[split_name] = class_counts.to_dict()
            for class_name, count in class_counts.items():
                print(f"    {class_name:20s}: {count:4d}")
        
        # === FIT SCALER ON BUILD SPLIT ONLY ===
        print(f"\n{'=' * 60}")
        print(f"Fitting scaler on BUILD split ONLY")
        print(f"{'=' * 60}")
        
        scaler_path = f"data/processed/scaler_{dataset}.joblib"
        scaler = fit_scaler(
            splits['build'],
            feature_config,
            save_path=scaler_path
        )
        
        print(f"* Scaler saved to {scaler_path}")
        
        # === CREATE MANIFEST ===
        print(f"\nCreating split manifest...")
        
        # Feature columns for hash sampling
        feature_cols = [
            'IPV4_SRC_ADDR', 'IPV4_DST_ADDR', 'L4_DST_PORT', 'PROTOCOL',
            'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
            'FLOW_DURATION_MILLISECONDS', 'TCP_FLAGS'
        ]
        
        manifest = {
            'dataset': dataset,
            'seed': args.seed,
            'total_classes': len(config.get_dataset_config(dataset)['classes']),
            'classes': config.get_dataset_config(dataset)['classes'],
            'split_counts': {
                split_name: len(df_split)
                for split_name, df_split in splits.items()
            },
            'class_counts_per_split': split_class_counts,
            'split_files': saved_files,
            'scaler_file': scaler_path,
            'feature_dimension_no_ips': compute_vector_dimension(feature_config, include_ips=False),
            'feature_dimension_with_ips': compute_vector_dimension(feature_config, include_ips=True),
        }
        
        # Compute row hashes for each split (for verification)
        split_hashes = {}
        for split_name, df_split in splits.items():
            hashes = []
            for idx, row in df_split.head(100).iterrows():  # First 100 for sampling
                hash_val = compute_row_hash(row, feature_cols)
                hashes.append(hash_val)
            split_hashes[split_name] = hashes[:10]  # Store first 10
        
        manifest['sample_hashes'] = split_hashes
        
        # Save manifest
        manifest_path = f"data/splits/{dataset}_manifest.json"
        with open(manifest_path, 'w') as f:
            json.dump(manifest, f, indent=2)
        
        print(f"  Saved manifest to {manifest_path}")
        
        all_manifests[dataset] = manifest
    
    # === CREATE FEATURE SCHEMA ===
    print(f"\n{'=' * 60}")
    print(f"Creating feature schema")
    print(f"{'=' * 60}")
    
    feature_schema = {
        'version': '1.0',
        'feature_groups': feature_config.feature_groups,
        'numeric_features': {
            'volume_timing_throughput': [
                'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
                'FLOW_DURATION_MILLISECONDS', 'SRC_TO_DST_IAT_AVG', 'DST_TO_SRC_IAT_AVG',
                'SRC_TO_DST_AVG_THROUGHPUT', 'DST_TO_SRC_AVG_THROUGHPUT'
            ],
            'transform': 'log1p + z-score (fitted on build split only)',
            'dimension': 9
        },
        'protocol_one_hot': {
            'categories': ['TCP', 'UDP', 'ICMP', 'OTHER'],
            'dimension': 4
        },
        'port_features': {
            'service_ports': feature_config.service_ports,
            'range_buckets': ['low (1-1023)', 'registered (1024-49151)', 'dynamic (49152-65535)'],
            'dimension': len(feature_config.service_ports) + 3
        },
        'tcp_flags': {
            'bits': feature_config.tcp_flag_names,
            'dimension': 8
        },
        'ip_octets_optional': {
            'note': 'Only for E0b IP leakage test',
            'dimension': 8,
            'encoding': 'normalized to [0, 1]'
        },
        'total_dimension_no_ips': compute_vector_dimension(feature_config, include_ips=False),
        'total_dimension_with_ips': compute_vector_dimension(feature_config, include_ips=True),
    }
    
    schema_path = "data/processed/feature_schema.json"
    Path(schema_path).parent.mkdir(parents=True, exist_ok=True)
    with open(schema_path, 'w') as f:
        json.dump(feature_schema, f, indent=2)
    
    print(f"  Saved feature schema to {schema_path}")
    print(f"  Feature dimension (no IPs): {feature_schema['total_dimension_no_ips']}")
    print(f"  Feature dimension (with IPs): {feature_schema['total_dimension_with_ips']}")
    
    print(f"\n{'=' * 60}")
    print(f"* Split generation and scaler fitting complete!")
    print(f"{'=' * 60}")
    
    print(f"\nGenerated files:")
    for dataset, manifest in all_manifests.items():
        print(f"\n  {dataset.upper()}:")
        for split_name, filepath in manifest['split_files'].items():
            print(f"    {filepath}")
        print(f"    {manifest['scaler_file']}")
        print(f"    data/splits/{dataset}_manifest.json")
    
    print(f"\n  Feature schema:")
    print(f"    {schema_path}")
    
    print(f"\nNext steps:")
    print(f"  1. Run: python scripts/verify_stage_1.py")
    print(f"  2. Create: data/DATA_REPORT.md")
    print(f"  3. Proceed to Phase 2 (baselines)")
    print()


if __name__ == "__main__":
    main()
