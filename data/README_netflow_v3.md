# NetFlow v3 Datasets

This directory contains the **NetFlow v3** datasets used in CRAG-MAIDS experiments.

## Datasets

### NF-BoT-IoT-v3
- **File**: `raw/NF-BoT-IoT-v3.csv` (~3.8 GB)
- **Total Flows**: 16,993,808
- **Classes**: Benign, Reconnaissance, DDoS, DoS, Theft
- **Source**: University of Queensland Research Data Manager
- **UQ RDM Link**: https://rdm.uq.edu.au/files/db0187cc-1f78-4215-8e34-303364498866
- **eSpace Link**: https://espace.library.uq.edu.au/view/UQ:44d7c5e

### NF-ToN-IoT-v3
- **File**: `raw/NF-ToN-IoT-v3.csv` (~5.3 GB)
- **Total Flows**: 27,520,260
- **Classes**: Benign, Scanning, DDoS, Backdoor, DoS, Injection, Password, XSS, MITM, Ransomware
- **Source**: University of Queensland Research Data Manager
- **UQ RDM Link**: https://rdm.uq.edu.au/files/343e2e8c-6e6e-4a0c-813d-a46acea1b7f4
- **eSpace Link**: https://espace.library.uq.edu.au/view/UQ:44d7c5e

## License & Terms of Use

These datasets are provided by the **University of Queensland** under **open access** terms.

### Citation Requirement

**You MUST cite the following papers when using these datasets:**

1. **NetFlow v3 Temporal Analysis** (Primary Citation):
   ```
   Luay, M., et al. (2025). Temporal Analysis of NetFlow Datasets for Network 
   Intrusion Detection Systems. arXiv preprint arXiv:2503.04404.
   ```

2. **Original NetFlow Dataset Paper**:
   ```
   Sarhan, M., Layeghy, S., Moustafa, N., & Portmann, M. (2020). 
   NetFlow Datasets for Machine Learning-based Network Intrusion Detection Systems. 
   arXiv preprint arXiv:2011.09144.
   ```

### Terms

- **Academic Use**: Permitted for research and educational purposes
- **Commercial Use**: Contact University of Queensland for licensing
- **Redistribution**: Raw data files must NOT be committed to public repositories
- **Attribution**: Must include the citations above in any publication or derivative work

## Features

The datasets contain **53 features** per flow. For this research, we use **14 features** (or 12 without IPs):

| Feature Group | Features |
|---------------|----------|
| **Identifiers** | IPV4_SRC_ADDR, IPV4_DST_ADDR, L4_DST_PORT, PROTOCOL |
| **Volume** | IN_BYTES, OUT_BYTES, IN_PKTS, OUT_PKTS |
| **Timing** | FLOW_DURATION_MILLISECONDS, SRC_TO_DST_IAT_AVG, DST_TO_SRC_IAT_AVG |
| **Throughput** | SRC_TO_DST_AVG_THROUGHPUT, DST_TO_SRC_AVG_THROUGHPUT |
| **TCP Flags** | TCP_FLAGS |

**Label Column**: `Attack` (multi-class attack type)

**Timestamp**: `FLOW_START_MILLISECONDS` (used for time-ordered splits only, never as a feature)

## Classes Used

### NF-BoT-IoT-v3 (4 classes)
- Benign
- Reconnaissance  
- DDoS
- DoS

**Dropped**: Theft (1,651 flows - insufficient for balanced sampling)

### NF-ToN-IoT-v3 (9 classes)
- Benign
- Scanning
- DDoS
- Backdoor
- DoS
- Injection
- Password
- XSS
- MITM

**Dropped**: Ransomware (3,971 flows - insufficient for balanced sampling)

## Data Splits

All splits are **class-balanced** and **disjoint** (zero row overlap), created with seed 42:

| Dataset | Build | Validation | Test | Total per Class |
|---------|-------|------------|------|-----------------|
| **NF-BoT-IoT** | 1,250 | 250 | 500 | 2,000 × 4 = 8,000 |
| **NF-ToN-IoT** | 560 | 110 | 220 | 890 × 9 = 8,010 |

Splits are saved to `splits/` as Parquet files:
- `bot_build.parquet`, `bot_val.parquet`, `bot_test.parquet`
- `ton_build.parquet`, `ton_val.parquet`, `ton_test.parquet`

## Preprocessing Decisions

Documented in `DATA_REPORT.md` after Stage 1 completion:
- NaN/inf handling
- Zero-duration flow handling  
- Protocol number → name mapping
- Port bucketing strategy
- Scaler fitting (build split only)

## Verification

Run `scripts/verify_stage_1.py` to verify:
- All split files exist
- Class counts match quotas exactly
- Zero row-hash overlap between splits
- No NaN/inf in feature vectors
- Scalers were fit on build split only

## Hugging Face Mirror (Optional)

A Parquet mirror is available at:
- https://huggingface.co/datasets/keys-i/netFlow

This can be used as an alternative to UQ RDM CSVs for faster loading.

## References

1. Luay, M., et al. (2025). Temporal Analysis of NetFlow Datasets for Network Intrusion Detection Systems. *arXiv preprint arXiv:2503.04404*.

2. Sarhan, M., Layeghy, S., Moustafa, N., & Portmann, M. (2020). NetFlow Datasets for Machine Learning-based Network Intrusion Detection Systems. *arXiv preprint arXiv:2011.09144*.

3. Moustafa, N., & Slay, J. (2015). The BoT-IoT Dataset. *University of New South Wales*.

4. Moustafa, N. (2019). The ToN-IoT Dataset. *University of New South Wales*.

---

**Last Updated**: November 24, 2026  
**Data Version**: NetFlow v3  
**CRAG-MAIDS Phase**: 1
