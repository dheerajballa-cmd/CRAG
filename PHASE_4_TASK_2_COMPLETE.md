# Phase 4 Task #2 Complete: Error Analysis Agent Prompt

**Date:** 2024-11-24  
**Task:** Implement Error Analysis Agent prompt in `src/prompts.py`

## Implementation Summary

Successfully implemented the Error Analysis Agent prompt that generates plain-English correction rules for misclassified network flows.

### Files Modified

1. **src/prompts.py**
   - Added `ErrorAnalysisOutput` Pydantic model with validation
   - Implemented `get_error_analysis_prompt()` function
   - Added comprehensive error analysis guidelines

2. **tests/test_prompts.py**
   - Created 19 unit tests for prompt generation
   - Tests cover both zero-shot and error analysis prompts
   - All tests passing ✓

3. **scripts/test_error_analysis.py**
   - Integration test with Groq API
   - Validates LLM output format and quality

## Prompt Design

### Input Parameters
- `flow_json`: JSON string of the misclassified flow
- `predicted_label`: Wrong prediction from model
- `true_label`: Correct class label
- `existing_rule`: Previous rule for similar errors (optional)
- `dataset_name`: Dataset context

### Output Schema (ErrorAnalysisOutput)
```python
{
    "rule": str,           # Plain-English correction rule (1-3 sentences)
    "key_features": str,   # Specific numeric thresholds
    "confidence": float    # 0.0-1.0 confidence score
}
```

### Prompt Features

1. **Clear Context**
   - Shows predicted vs true label
   - Provides feature descriptions
   - Includes existing rule if available

2. **Actionable Guidelines**
   - Focus on numeric thresholds
   - Be specific with feature values
   - Keep rules short (1-3 sentences)
   - Make rules applicable to future flows

3. **Example Rules**
   - Good examples: "DDoS flows have <10 packets AND <1KB bytes"
   - Bad examples: "This is an attack" (too vague)

4. **Confidence Scoring**
   - 0.9-1.0: Very clear pattern
   - 0.7-0.9: Good pattern, some ambiguity
   - 0.5-0.7: Weak pattern, needs more examples
   - <0.5: Very ambiguous case

## Test Results

### Unit Tests
```
19 tests passed in 0.47s
- ClassificationOutput validation: 4/4 ✓
- ErrorAnalysisOutput validation: 2/2 ✓
- Zero-shot prompt generation: 4/4 ✓
- Error analysis prompt generation: 5/5 ✓
- Utility functions: 4/4 ✓
```

### Integration Test (Groq API)
```
Input Flow:
- 4 in_packets / 4 out_packets
- 820 in_bytes / 328 out_bytes
- 850ms duration
- Port 80 (HTTP)
- TCP flags 18 (SYN+ACK)

Predicted: Benign (WRONG)
True Label: DDoS

LLM Generated Rule:
"TCP flows to port 80 with low packet counts (<=5) and small byte 
volumes (<1KB) exhibiting high inter-arrival times (>200ms) are 
likely DDoS probes or low-rate attacks, not Benign traffic which 
typically shows higher throughput or standard handshake patterns."

Key Features: dst_port=80, in_packets<=5, in_bytes<1000, 
src_to_dst_iat_avg>200ms, tcp_flags=18

Confidence: 0.65

✓ Rule is actionable and specific
✓ Confidence score valid
✓ All validations passed
```

## Quality Checks

✅ **Prompt Structure**
- Clear task definition
- Comprehensive feature descriptions
- Good/bad rule examples
- Confidence scoring guidelines

✅ **Output Validation**
- Pydantic model enforces schema
- Confidence bounded to [0.0, 1.0]
- Non-empty rule and key features
- JSON format validated

✅ **Integration**
- Works with LLMClient.chat_json()
- Groq API tested successfully
- Output format correct
- Validation passed

## Next Steps

**Phase 4 Task #3:** Implement Phase 1 build loop in `src/pipeline.py`
- Stream build flows
- Retrieve top-1 similar error from Experience Library
- Classify with rule injection
- Call Error Analysis Agent on mistakes
- Add new rules to library

## Cost Analysis

Test run: 1 API call
- Input: ~1200 tokens (prompt + flow)
- Output: ~150 tokens (rule generation)
- Cost: ~$0.001
- Model: qwen/qwen3.8-27b via Groq

Estimated cost for full E1 build (1000 flows):
- Assuming 30% error rate: 300 error analysis calls
- Total: ~$0.30 for error analysis
- Plus classification costs: ~$0.60 per 1000 flows
- Total E1 build: ~$0.90

## Notes

The error analysis prompt is designed to generate **specific, actionable rules** that can be stored in the Experience Library and retrieved for similar future errors. The confidence scoring helps prioritize high-quality rules during retrieval.

The prompt engineering focuses on:
1. Numeric thresholds (not vague descriptions)
2. Feature-specific patterns (not generic rules)
3. Distinguishing characteristics (true vs predicted)
4. Short, memorable rules (1-3 sentences)

This design enables the MA-IDS system to build a knowledge base of correction rules that improve classification accuracy over time.
