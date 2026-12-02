"""
Quick data exploration script to understand dataset structure and classes.
This helps us identify which classes to keep/drop before implementing src/data.py.
"""

import pandas as pd
import sys
from pathlib import Path

def explore_dataset(csv_path, name):
    """Explore a dataset and print key information."""
    print(f"\n{'=' * 60}")
    print(f"Dataset: {name}")
    print(f"{'=' * 60}")
    
    # Read first few rows to understand structure
    print(f"\nReading first 10,000 rows to explore structure...")
    df_sample = pd.read_csv(csv_path, nrows=10000)
    
    print(f"\nShape: {df_sample.shape}")
    print(f"Columns: {len(df_sample.columns)}")
    
    # Check for Attack column
    if 'Attack' in df_sample.columns:
        print(f"\n✓ 'Attack' column found")
        print(f"\nClass distribution (first 10k rows):")
        print(df_sample['Attack'].value_counts().sort_index())
    else:
        print(f"\n✗ 'Attack' column NOT found")
        print(f"\nAvailable columns:")
        for col in sorted(df_sample.columns):
            print(f"  - {col}")
    
    # Check for timestamp
    if 'FLOW_START_MILLISECONDS' in df_sample.columns:
        print(f"\n✓ 'FLOW_START_MILLISECONDS' column found")
    
    # Check the 14 required features
    required_features = [
        'IPV4_SRC_ADDR', 'IPV4_DST_ADDR', 'L4_DST_PORT', 'PROTOCOL',
        'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
        'FLOW_DURATION_MILLISECONDS', 'SRC_TO_DST_IAT_AVG', 'DST_TO_SRC_IAT_AVG',
        'SRC_TO_DST_AVG_THROUGHPUT', 'DST_TO_SRC_AVG_THROUGHPUT', 'TCP_FLAGS'
    ]
    
    print(f"\n14 Required Features:")
    missing = []
    for feat in required_features:
        if feat in df_sample.columns:
            print(f"  ✓ {feat}")
        else:
            print(f"  ✗ {feat} (MISSING)")
            missing.append(feat)
    
    if missing:
        print(f"\n⚠ WARNING: {len(missing)} required features are missing!")
    
    # Now read full dataset to get complete class counts
    print(f"\n\nReading FULL dataset to count all classes...")
    print(f"This may take a few minutes for large files...")
    
    try:
        # Read only Attack column for efficiency
        df_full = pd.read_csv(csv_path, usecols=['Attack'])
        total_rows = len(df_full)
        
        print(f"\n✓ Total flows: {total_rows:,}")
        print(f"\nComplete class distribution:")
        class_counts = df_full['Attack'].value_counts().sort_index()
        
        for class_name, count in class_counts.items():
            percentage = (count / total_rows) * 100
            print(f"  {class_name:20s}: {count:12,} ({percentage:5.2f}%)")
        
        # Identify classes to drop (< 2000 samples for balanced sampling)
        print(f"\n\nClasses to DROP (< 2,000 flows for balanced sampling):")
        to_drop = []
        for class_name, count in class_counts.items():
            if count < 2000:
                to_drop.append(class_name)
                print(f"  ✗ {class_name}: {count:,} flows")
        
        if not to_drop:
            print(f"  (None - all classes have sufficient samples)")
        
        print(f"\n\nClasses to KEEP:")
        for class_name, count in class_counts.items():
            if count >= 2000:
                print(f"  ✓ {class_name}: {count:,} flows")
        
        return class_counts, to_drop
        
    except Exception as e:
        print(f"\n✗ Error reading full dataset: {e}")
        return None, []


def main():
    workspace_root = Path(__file__).parent.parent
    
    print(f"\n{'=' * 60}")
    print(f"NetFlow v3 Dataset Exploration")
    print(f"{'=' * 60}")
    
    # Explore BoT-IoT
    bot_path = workspace_root / "data" / "raw" / "NF-BoT-IoT-v3.csv"
    if bot_path.exists():
        bot_counts, bot_drop = explore_dataset(bot_path, "NF-BoT-IoT-v3")
    else:
        print(f"\n✗ NF-BoT-IoT-v3.csv not found at {bot_path}")
        bot_counts, bot_drop = None, []
    
    # Explore ToN-IoT  
    ton_path = workspace_root / "data" / "raw" / "NF-ToN-IoT-v3.csv"
    if ton_path.exists():
        ton_counts, ton_drop = explore_dataset(ton_path, "NF-ToN-IoT-v3")
    else:
        print(f"\n✗ NF-ToN-IoT-v3.csv not found at {ton_path}")
        ton_counts, ton_drop = None, []
    
    # Summary
    print(f"\n\n{'=' * 60}")
    print(f"SUMMARY")
    print(f"{'=' * 60}")
    
    if bot_counts is not None:
        print(f"\nNF-BoT-IoT-v3:")
        print(f"  Total classes: {len(bot_counts)}")
        print(f"  Classes to keep: {len(bot_counts) - len(bot_drop)}")
        print(f"  Classes to drop: {len(bot_drop)} → {bot_drop}")
    
    if ton_counts is not None:
        print(f"\nNF-ToN-IoT-v3:")
        print(f"  Total classes: {len(ton_counts)}")
        print(f"  Classes to keep: {len(ton_counts) - len(ton_drop)}")
        print(f"  Classes to drop: {len(ton_drop)} → {ton_drop}")
    
    print(f"\n{'=' * 60}")
    print(f"Next: Create configs/classes.yaml with final class lists")
    print(f"{'=' * 60}\n")


if __name__ == "__main__":
    main()
