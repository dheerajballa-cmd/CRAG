"""
Prompts for CRAG-MAIDS LLM-based Classification

This module contains all prompts used for:
- Zero-shot classification (Phase 3)
- MA-IDS reimplementation (Phase 4)
- Error analysis agents (Phases 4-6)
"""

from typing import List, Dict
from pydantic import BaseModel, Field, field_validator


# =============================================================================
# Output Models (Pydantic)
# =============================================================================

class ClassificationOutput(BaseModel):
    """
    Structured output for network flow classification.
    
    Fields:
        label: Predicted attack class (must be in allowed classes)
        reason: Brief explanation of the prediction (1-2 sentences)
        evidence: Key features that support the decision
    """
    label: str = Field(..., description="Predicted attack class")
    reason: str = Field(..., description="Brief explanation of prediction")
    evidence: str = Field(..., description="Key features supporting the decision")
    
    @field_validator('label')
    @classmethod
    def validate_label(cls, v: str, info) -> str:
        """Validate that label is in allowed classes (set during initialization)."""
        # Note: Validation against specific class list happens in classify_flow()
        # This just ensures label is a non-empty string
        if not v or not v.strip():
            raise ValueError("Label cannot be empty")
        return v.strip()
    
    @field_validator('reason')
    @classmethod
    def validate_reason(cls, v: str) -> str:
        """Validate that reason is non-empty."""
        if not v or not v.strip():
            raise ValueError("Reason cannot be empty")
        return v.strip()
    
    @field_validator('evidence')
    @classmethod
    def validate_evidence(cls, v: str) -> str:
        """Validate that evidence is non-empty."""
        if not v or not v.strip():
            raise ValueError("Evidence cannot be empty")
        return v.strip()


# =============================================================================
# Feature Descriptions
# =============================================================================

FEATURE_DESCRIPTIONS = """
Feature Descriptions (all values are numeric):

Network Identifiers:
- src_ip: Source IP address (e.g., "192.168.1.10")
- dst_ip: Destination IP address (e.g., "192.168.1.1")
- dst_port: Destination port number (0-65535)
- protocol: Network protocol (TCP, UDP, ICMP, or other)

Traffic Volume:
- in_bytes: Total bytes received (integer)
- out_bytes: Total bytes sent (integer)
- in_packets: Total packets received (integer)
- out_packets: Total packets sent (integer)

Timing:
- duration_ms: Flow duration in milliseconds (float)
- src_to_dst_iat_avg: Average inter-arrival time source→destination in ms (float)
- dst_to_src_iat_avg: Average inter-arrival time destination→source in ms (float)

Throughput:
- src_to_dst_throughput: Average throughput source→destination in bytes/sec (float)
- dst_to_src_throughput: Average throughput destination→source in bytes/sec (float)

TCP Information:
- tcp_flags: TCP flags as integer (0 if not TCP)
"""


# =============================================================================
# Zero-Shot Classification Prompt (Phase 3)
# =============================================================================

def get_zeroshot_classification_prompt(
    flow_json: str,
    classes: List[str],
    dataset_name: str = "unknown"
) -> str:
    """
    Generate zero-shot classification prompt for a network flow.
    
    Args:
        flow_json: JSON string representing the flow
        classes: List of valid class names
        dataset_name: Name of the dataset (for context)
    
    Returns:
        Formatted prompt string
    """
    
    classes_str = ", ".join(classes)
    
    prompt = f"""You are an expert network security analyst specializing in IoT intrusion detection. Your task is to classify network flows as attacks or benign traffic based on statistical patterns.

{FEATURE_DESCRIPTIONS}

ATTACK SIGNATURES - Pay close attention to these patterns:

**Benign Traffic:**
- HIGH volume: typically 1000+ packets and 500KB+ bytes
- LONG duration: often 30+ seconds (30,000+ ms)
- Balanced throughput in both directions
- Normal ports (80, 443, 1883, etc.)

**DDoS/DoS (Denial of Service):**
- LOW volume: typically 2-10 packets, under 1KB total bytes
- SHORT flows: usually under 30 seconds
- LOW throughput per flow: under 1000 bytes/sec
- Often targeting common ports (80, 443)
- Key indicator: Many small flows overwhelming the target

**Reconnaissance (Scanning/Probing):**
- VERY LOW volume: 1-5 packets, under 500 bytes
- VERY SHORT duration: often under 100ms
- Symmetric packet counts (e.g., 2 in / 2 out)
- TCP SYN flags (22) common
- Testing ports/services without establishing full connection

**Backdoor:**
- Persistent connections to unusual ports
- Moderate duration (10+ seconds)
- Low but steady traffic

**Other Attacks (Injection, XSS, Password, MITM):**
- Low-to-moderate volume
- Application-layer indicators in timing patterns
- Unusual port combinations

TASK:
Classify this flow into ONE category: {classes_str}

NETWORK FLOW:
{flow_json}

ANALYSIS STEPS:
1. Check packet count: Is it very low (<10)? → Likely attack
2. Check bytes: Is it very low (<5KB)? → Likely attack  
3. Check duration: Very short (<100ms)? → Likely Reconnaissance
4. Check if HIGH volume (>1000 pkts, >500KB)? → Likely Benign
5. If low volume + moderate duration (1-30s) → Likely DoS/DDoS
6. Consider port and protocol context

CRITICAL RULES:
- Benign traffic typically has HIGH volume (1000+ packets OR 500KB+ bytes)
- Attack traffic typically has LOW volume (under 100 packets AND under 10KB)
- When in doubt between attack types, prefer the most specific match
- Your label MUST be EXACTLY one of: {classes_str}

Respond with JSON in this exact format:
{{
    "label": "<exact class name from list above>",
    "reason": "<1-2 sentences explaining why based on volume/timing patterns>",
    "evidence": "<specific numeric values: packets, bytes, duration, throughput>"
}}"""
    
    return prompt


# =============================================================================
# Error Analysis Agent Prompt (Phase 4)
# =============================================================================

class ErrorAnalysisOutput(BaseModel):
    """
    Structured output for error analysis (Phase 4: free-text rules).
    
    Fields:
        rule: Plain-English correction rule (1-3 sentences)
        key_features: Specific feature values that distinguish true class from wrong prediction
        confidence: How confident the agent is in this rule (0.0-1.0)
    """
    rule: str = Field(..., description="Plain-English rule for avoiding this error")
    key_features: str = Field(..., description="Key features distinguishing true from predicted class")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence in this rule (0.0-1.0)")
    
    @field_validator('rule')
    @classmethod
    def validate_rule(cls, v: str) -> str:
        """Validate that rule is non-empty."""
        if not v or not v.strip():
            raise ValueError("Rule cannot be empty")
        return v.strip()
    
    @field_validator('key_features')
    @classmethod
    def validate_key_features(cls, v: str) -> str:
        """Validate that key_features is non-empty."""
        if not v or not v.strip():
            raise ValueError("Key features cannot be empty")
        return v.strip()


class StructuredRuleCondition(BaseModel):
    """A single condition in a structured rule."""
    feature: str = Field(..., description="Feature name (e.g., 'IN_BYTES', 'L4_DST_PORT')")
    operator: str = Field(..., description="Comparison operator: <, <=, >, >=, ==, !=")
    value: float = Field(..., description="Threshold value in raw units")


class StructuredErrorAnalysisOutput(BaseModel):
    """
    Structured output for error analysis (Phase 5: JSON rules).
    
    The rule consists of 1-4 conditions that must ALL be satisfied.
    Each condition specifies a feature, operator, and threshold value.
    """
    predicts: str = Field(..., description="The class this rule predicts (must be the TRUE label)")
    confused_with: str = Field(..., description="The class initially predicted (the WRONG label)")
    conditions: List[StructuredRuleCondition] = Field(
        ..., 
        min_length=1, 
        max_length=4,
        description="1-4 conditions (all must be satisfied)"
    )
    explanation: str = Field(
        ..., 
        min_length=10,
        description="Human-readable explanation of why this rule works"
    )
    
    @field_validator('conditions')
    @classmethod
    def validate_conditions(cls, v: List[StructuredRuleCondition]) -> List[StructuredRuleCondition]:
        """Validate condition count."""
        if not (1 <= len(v) <= 4):
            raise ValueError(f"Must have 1-4 conditions, got {len(v)}")
        return v


def get_error_analysis_prompt(
    flow_json: str,
    predicted_label: str,
    true_label: str,
    existing_rule: str = None,
    dataset_name: str = "unknown"
) -> str:
    """
    Generate error analysis prompt for a misclassified network flow.
    
    This prompt helps the LLM understand WHY a mistake was made and generate
    a plain-English correction rule for the Experience Library.
    
    Args:
        flow_json: JSON string representing the flow
        predicted_label: What the model predicted (WRONG)
        true_label: What the correct label should be
        existing_rule: Previous rule for similar errors (if any)
        dataset_name: Name of the dataset (for context)
    
    Returns:
        Formatted prompt string for error analysis
    """
    
    existing_rule_section = ""
    if existing_rule:
        existing_rule_section = f"""
EXISTING RULE (if retrieved from library):
{existing_rule}

Your new rule should refine or replace this if the pattern is different.
"""
    
    prompt = f"""You are an expert network security analyst performing ERROR ANALYSIS on a misclassified network flow.

{FEATURE_DESCRIPTIONS}

CONTEXT:
- Dataset: {dataset_name}
- Model predicted: {predicted_label} (WRONG)
- Correct label: {true_label}

MISCLASSIFIED FLOW:
{flow_json}
{existing_rule_section}

YOUR TASK:
Analyze WHY the model made this mistake and create a plain-English correction rule that explains:
1. What specific features distinguish {true_label} from {predicted_label}
2. What pattern the model missed or misunderstood
3. How to correctly identify {true_label} in similar cases

GUIDELINES:
- Focus on NUMERIC thresholds and patterns (e.g., "flows with <5 packets AND <500 bytes")
- Be SPECIFIC: mention actual feature values from this flow
- Keep rules SHORT (1-3 sentences max)
- Make rules ACTIONABLE: someone should be able to apply it to future flows
- If an existing rule is provided, refine it or explain why this case is different

EXAMPLE GOOD RULES:
- "DDoS flows in BoT-IoT have 2-10 packets with <1KB bytes and <30s duration, NOT high-volume like Benign (1000+ packets)"
- "Reconnaissance has symmetric low packets (2 in/2 out) with TCP flags 22 (SYN), duration <100ms, distinguishing it from DoS"
- "Backdoor maintains longer connections (10+ seconds) with steady low traffic, unlike DoS burst patterns"

EXAMPLE BAD RULES:
- "This is an attack" (not specific enough)
- "Look at the packets" (no actionable threshold)
- "It's complicated" (not useful)

Respond with JSON in this exact format:
{{
    "rule": "<plain-English correction rule (1-3 sentences)>",
    "key_features": "<specific numeric values that distinguish {true_label} from {predicted_label}>",
    "confidence": <0.0-1.0 confidence score>
}}

CONFIDENCE SCORING:
- 0.9-1.0: Very clear pattern, strong numeric thresholds
- 0.7-0.9: Good pattern, some ambiguity
- 0.5-0.7: Weak pattern, needs more examples
- <0.5: Very ambiguous case"""
    
    return prompt


def get_structured_error_analysis_prompt(
    flow_json: str,
    predicted_label: str,
    true_label: str,
    existing_rule: str = None,
    dataset_name: str = "unknown"
) -> str:
    """
    Generate structured error analysis prompt for Phase 5 (JSON rules).
    
    This prompt instructs the LLM to generate a STRUCTURED rule with:
    - 1-4 conditions (feature, operator, value)
    - Each condition must be satisfied (AND logic)
    - Validation against allowed features and operators
    
    Args:
        flow_json: JSON string representing the flow
        predicted_label: What the model predicted (WRONG)
        true_label: What the correct label should be
        existing_rule: Previous rule for similar errors (if any)
        dataset_name: Name of the dataset (for context)
    
    Returns:
        Formatted prompt string for structured error analysis
    """
    
    existing_rule_section = ""
    if existing_rule:
        existing_rule_section = f"""
EXISTING RULE (if retrieved from library):
{existing_rule}

Your new rule should refine or replace this if the pattern is different.
"""
    
    prompt = f"""You are an expert network security analyst creating STRUCTURED DETECTION RULES for intrusion detection.

{FEATURE_DESCRIPTIONS}

CONTEXT:
- Dataset: {dataset_name}
- Model predicted: {predicted_label} (WRONG)
- Correct label: {true_label}

MISCLASSIFIED FLOW:
{flow_json}
{existing_rule_section}

YOUR TASK:
Create a STRUCTURED rule that correctly identifies {true_label} and distinguishes it from {predicted_label}.

RULE FORMAT - JSON with these fields:
{{
    "predicts": "{true_label}",           // Must be the TRUE label
    "confused_with": "{predicted_label}",  // Must be the WRONG label  
    "conditions": [                        // 1-4 conditions (ALL must be satisfied)
        {{
            "feature": "<feature_name>",   // From allowed features list
            "operator": "<op>",            // One of: <, <=, >, >=, ==, !=
            "value": <number>              // Threshold in RAW units (not scaled)
        }}
    ],
    "explanation": "<human-readable explanation>"
}}

ALLOWED FEATURES (12 features, NO IP addresses):
- L4_DST_PORT (1-65535)
- PROTOCOL (1=ICMP, 6=TCP, 17=UDP, 47=GRE, 50=ESP, 51=AH, 58=ICMPv6)
- IN_BYTES (bytes received, non-negative)
- OUT_BYTES (bytes sent, non-negative)
- IN_PKTS (packets received, non-negative)
- OUT_PKTS (packets sent, non-negative)
- FLOW_DURATION_MILLISECONDS (non-negative)
- SRC_TO_DST_IAT_AVG (inter-arrival time, non-negative)
- DST_TO_SRC_IAT_AVG (inter-arrival time, non-negative)
- SRC_TO_DST_AVG_THROUGHPUT (bytes/sec, non-negative)
- DST_TO_SRC_AVG_THROUGHPUT (bytes/sec, non-negative)
- TCP_FLAGS (0-255, bit flags: FIN=1, SYN=2, RST=4, PSH=8, ACK=16, URG=32, ECE=64, CWR=128)

ALLOWED OPERATORS:
<, <=, >, >=, ==, !=

RULE DESIGN GUIDELINES:
1. Use 1-4 conditions (prefer 2-3 for best balance)
2. Each condition must be satisfied by the MISCLASSIFIED FLOW above
3. Focus on features that DISTINGUISH {true_label} from {predicted_label}
4. Use RAW values (not log-transformed or scaled)
5. Be SPECIFIC: use actual thresholds from the flow
6. All conditions are AND'd together (all must be true)

WORKED EXAMPLE:
Flow: IN_PKTS=5, OUT_PKTS=3, IN_BYTES=400, FLOW_DURATION_MILLISECONDS=50, PROTOCOL=6
True label: Reconnaissance
Predicted: Benign

Good rule:
{{
    "predicts": "Reconnaissance",
    "confused_with": "Benign",
    "conditions": [
        {{"feature": "IN_PKTS", "operator": "<=", "value": 10}},
        {{"feature": "OUT_PKTS", "operator": "<=", "value": 10}},
        {{"feature": "IN_BYTES", "operator": "<", "value": 1000}},
        {{"feature": "FLOW_DURATION_MILLISECONDS", "operator": "<", "value": 100}}
    ],
    "explanation": "Reconnaissance flows have very low packet counts (<=10 in/out), small payloads (<1KB), and short durations (<100ms), distinguishing them from benign high-volume traffic"
}}

VALIDATION RULES (your rule MUST pass these):
1. predicts == "{true_label}" (the CORRECT label)
2. confused_with == "{predicted_label}" (the WRONG label)
3. 1-4 conditions only
4. Each condition uses an allowed feature
5. Each condition uses an allowed operator
6. Each condition's value is in valid range for that feature
7. ALL conditions must be satisfied by the flow above (check the numbers!)

COMMON MISTAKES TO AVOID:
❌ Using features not in the allowed list
❌ Using wrong operators (e.g., "greater than" instead of ">")
❌ Setting thresholds that DON'T match the flow (rule must apply to source flow)
❌ Swapping predicts and confused_with
❌ More than 4 conditions
❌ Using scaled/transformed values instead of raw values

Now create your structured rule:"""
    
    return prompt


# =============================================================================
# Utility Functions
# =============================================================================

def format_flow_to_json(row: Dict) -> str:
    """
    Format a flow row into JSON string for the prompt.
    
    Args:
        row: Dictionary with flow features
    
    Returns:
        Formatted JSON string
    """
    import json
    
    # Use the JSON text representation from features.py if available
    if 'json_text' in row:
        return row['json_text']
    
    # Otherwise construct it
    flow_dict = {
        'src_ip': str(row.get('IPV4_SRC_ADDR', 'unknown')),
        'dst_ip': str(row.get('IPV4_DST_ADDR', 'unknown')),
        'dst_port': int(row.get('L4_DST_PORT', 0)),
        'protocol': str(row.get('PROTOCOL', 'unknown')),
        'in_bytes': int(row.get('IN_BYTES', 0)),
        'out_bytes': int(row.get('OUT_BYTES', 0)),
        'in_packets': int(row.get('IN_PKTS', 0)),
        'out_packets': int(row.get('OUT_PKTS', 0)),
        'duration_ms': float(row.get('FLOW_DURATION_MILLISECONDS', 0.0)),
        'src_to_dst_iat_avg': float(row.get('SRC_TO_DST_IAT_AVG', 0.0)),
        'dst_to_src_iat_avg': float(row.get('DST_TO_SRC_IAT_AVG', 0.0)),
        'src_to_dst_throughput': float(row.get('SRC_TO_DST_AVG_THROUGHPUT', 0.0)),
        'dst_to_src_throughput': float(row.get('DST_TO_SRC_AVG_THROUGHPUT', 0.0)),
        'tcp_flags': int(row.get('TCP_FLAGS', 0))
    }
    
    return json.dumps(flow_dict, indent=2)


def validate_classification_output(
    output: ClassificationOutput,
    allowed_classes: List[str]
) -> tuple[bool, str]:
    """
    Validate that the classification output has a valid label.
    
    Args:
        output: ClassificationOutput instance
        allowed_classes: List of valid class names
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if output.label not in allowed_classes:
        return False, f"Invalid label '{output.label}'. Must be one of: {', '.join(allowed_classes)}"
    
    return True, ""


# =============================================================================
# Example Usage
# =============================================================================

if __name__ == "__main__":
    # Example flow
    example_flow = {
        'IPV4_SRC_ADDR': '192.168.100.5',
        'IPV4_DST_ADDR': '192.168.100.1',
        'L4_DST_PORT': 80,
        'PROTOCOL': 'TCP',
        'IN_BYTES': 1500,
        'OUT_BYTES': 500,
        'IN_PKTS': 10,
        'OUT_PKTS': 8,
        'FLOW_DURATION_MILLISECONDS': 1000.0,
        'SRC_TO_DST_IAT_AVG': 100.0,
        'DST_TO_SRC_IAT_AVG': 120.0,
        'SRC_TO_DST_AVG_THROUGHPUT': 1500.0,
        'DST_TO_SRC_AVG_THROUGHPUT': 500.0,
        'TCP_FLAGS': 18  # SYN + ACK
    }
    
    classes = ['Benign', 'DDoS', 'DoS', 'Reconnaissance']
    
    flow_json = format_flow_to_json(example_flow)
    
    # Test zero-shot classification prompt
    print("=" * 80)
    print("EXAMPLE 1: ZERO-SHOT CLASSIFICATION PROMPT")
    print("=" * 80)
    prompt = get_zeroshot_classification_prompt(flow_json, classes, 'BoT-IoT')
    print(prompt)
    print("\n" + "=" * 80)
    print("Flow JSON:")
    print(flow_json)
    
    # Test error analysis prompt
    print("\n\n" + "=" * 80)
    print("EXAMPLE 2: ERROR ANALYSIS PROMPT")
    print("=" * 80)
    error_prompt = get_error_analysis_prompt(
        flow_json=flow_json,
        predicted_label='Benign',
        true_label='DDoS',
        existing_rule="DDoS flows typically have very low volume (<10 packets)",
        dataset_name='BoT-IoT'
    )
    print(error_prompt)
