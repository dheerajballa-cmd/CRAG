"""
Manual smoke test for LLM client.

This script performs an end-to-end test of the LLM client:
1. Makes a simple API call
2. Verifies the response
3. Makes the same call again and verifies it comes from cache
4. Checks that cost logging works

Run this after setting up your .env file with OPENAI_API_KEY.

Usage:
    python tests/smoke_test_llm.py
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.llm import get_client, LLMConfig
from pydantic import BaseModel, Field


class SmokeTestResponse(BaseModel):
    """Expected response format."""
    greeting: str = Field(description="A greeting message")
    success: bool = Field(description="Whether the test succeeded")


def main():
    print("=" * 60)
    print("LLM Client Smoke Test")
    print("=" * 60)
    
    try:
        # Initialize client
        print("\n[1/5] Initializing LLM client...")
        client = get_client(model="gpt-6-luna", temperature=0.0)
        print("✓ Client initialized successfully")
        
        # Test 1: Basic chat
        print("\n[2/5] Making first API call...")
        messages = [
            {"role": "system", "content": "You are a helpful assistant. Respond concisely."},
            {"role": "user", "content": "Say 'Hello, CRAG-MAIDS!' in exactly those words."}
        ]
        
        response1 = client.chat(messages)
        print(f"✓ Response received: {response1['content'][:50]}...")
        print(f"  - Input tokens: {response1['input_tokens']}")
        print(f"  - Output tokens: {response1['output_tokens']}")
        print(f"  - Cached: {response1['cached']}")
        
        if response1['cached']:
            print("✗ ERROR: First call should not be cached!")
            return False
        
        # Test 2: Cache hit
        print("\n[3/5] Making identical API call (should hit cache)...")
        response2 = client.chat(messages)
        print(f"✓ Response received: {response2['content'][:50]}...")
        print(f"  - Cached: {response2['cached']}")
        
        if not response2['cached']:
            print("✗ ERROR: Second call should be cached!")
            return False
        
        if response1['content'] != response2['content']:
            print("✗ ERROR: Cached response differs from original!")
            return False
        
        print("✓ Cache working correctly (zero additional cost)")
        
        # Test 3: JSON mode
        print("\n[4/5] Testing JSON output mode...")
        json_messages = [
            {"role": "user", "content": 
             'Respond with JSON: {"greeting": "Hello from JSON mode", "success": true}'}
        ]
        
        validated = client.chat_json(json_messages, response_model=SmokeTestResponse)
        
        if isinstance(validated, dict) and "error" in validated:
            print(f"✗ JSON validation failed: {validated}")
            return False
        
        print(f"✓ JSON response validated: greeting='{validated.greeting}', success={validated.success}")
        
        # Test 4: Cost logging
        print("\n[5/5] Verifying cost logging...")
        cost_log_path = Path(LLMConfig.COST_LOG)
        
        if not cost_log_path.exists():
            print(f"✗ ERROR: Cost log not found at {cost_log_path}")
            return False
        
        with open(cost_log_path, "r") as f:
            lines = f.readlines()
        
        if len(lines) < 2:  # Header + at least 1 entry
            print(f"✗ ERROR: Cost log appears empty (only {len(lines)} lines)")
            return False
        
        print(f"✓ Cost log exists with {len(lines) - 1} entries")
        
        # Show last few entries
        print("\n  Last 3 cost log entries:")
        for line in lines[-3:]:
            print(f"    {line.strip()}")
        
        # Success
        print("\n" + "=" * 60)
        print("✓ ALL TESTS PASSED")
        print("=" * 60)
        print("\nThe LLM client is working correctly:")
        print("  - API calls succeed")
        print("  - Responses are cached (second call = zero cost)")
        print("  - JSON mode with validation works")
        print("  - Cost logging is active")
        print(f"\nCache database: {LLMConfig.CACHE_DB}")
        print(f"Cost log: {LLMConfig.COST_LOG}")
        
        return True
        
    except Exception as e:
        print(f"\n✗ ERROR: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
