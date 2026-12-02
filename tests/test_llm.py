"""
Smoke tests for LLM client functionality.

Tests:
- Basic chat completion
- Response caching (second call returns cached with zero cost)
- JSON output mode with Pydantic validation
- Cost logging
- Cache key computation
- Retry logic (mocked)
"""

import json
import os
import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from pydantic import BaseModel, Field

# Add src to path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.llm import LLMClient, LLMConfig, get_client


class TestResponse(BaseModel):
    """Test Pydantic model for JSON validation."""
    message: str = Field(description="A test message")
    count: int = Field(description="A test count", ge=0)


@pytest.fixture
def temp_dirs(tmp_path):
    """Create temporary directories for cache and logs."""
    cache_db = tmp_path / "llm_cache.db"
    cost_log = tmp_path / "cost_log.csv"
    
    # Temporarily override paths
    original_cache = LLMConfig.CACHE_DB
    original_cost = LLMConfig.COST_LOG
    
    LLMConfig.CACHE_DB = str(cache_db)
    LLMConfig.COST_LOG = str(cost_log)
    
    yield tmp_path
    
    # Restore original paths
    LLMConfig.CACHE_DB = original_cache
    LLMConfig.COST_LOG = original_cost


@pytest.fixture
def mock_openai_response():
    """Create a mock OpenAI API response."""
    mock_response = Mock()
    mock_response.choices = [Mock()]
    mock_response.choices[0].message.content = "Test response"
    mock_response.usage.prompt_tokens = 10
    mock_response.usage.completion_tokens = 5
    return mock_response


def test_client_initialization_without_api_key(temp_dirs):
    """Test that client raises error without API key."""
    # Clear any existing API key
    original_key = os.environ.get("OPENAI_API_KEY")
    if "OPENAI_API_KEY" in os.environ:
        del os.environ["OPENAI_API_KEY"]
    
    try:
        with pytest.raises(ValueError, match="OpenAI API key not found"):
            LLMClient()
    finally:
        # Restore original key
        if original_key:
            os.environ["OPENAI_API_KEY"] = original_key


def test_cache_db_initialization(temp_dirs):
    """Test that cache database is created with correct schema."""
    with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
        client = LLMClient()
    
    # Check database exists
    assert Path(LLMConfig.CACHE_DB).exists()
    
    # Check schema
    conn = sqlite3.connect(LLMConfig.CACHE_DB)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='cache'")
    assert cursor.fetchone() is not None
    
    # Check columns
    cursor.execute("PRAGMA table_info(cache)")
    columns = {row[1] for row in cursor.fetchall()}
    expected_columns = {"cache_key", "model", "response", "input_tokens", "output_tokens", "created_at"}
    assert expected_columns.issubset(columns)
    
    conn.close()


def test_cost_log_initialization(temp_dirs):
    """Test that cost log is created with headers."""
    with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
        client = LLMClient()
    
    # Check log exists with headers
    assert Path(LLMConfig.COST_LOG).exists()
    
    with open(LLMConfig.COST_LOG, "r") as f:
        header = f.readline().strip()
    
    expected_header = "timestamp,model,cache_hit,input_tokens,output_tokens,input_cost_usd,output_cost_usd,total_cost_usd"
    assert header == expected_header


def test_cache_key_computation(temp_dirs):
    """Test that cache keys are computed consistently."""
    with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
        client = LLMClient(model="gpt-6-luna", temperature=0.0)
    
    messages = [{"role": "user", "content": "test"}]
    
    # Same inputs should produce same key
    key1 = client._compute_cache_key(messages)
    key2 = client._compute_cache_key(messages)
    assert key1 == key2
    
    # Different messages should produce different key
    messages2 = [{"role": "user", "content": "different"}]
    key3 = client._compute_cache_key(messages2)
    assert key1 != key3
    
    # Different temperature should produce different key
    key4 = client._compute_cache_key(messages, temperature=0.5)
    assert key1 != key4
    
    # Cache salt should produce different key
    client_with_salt = LLMClient(model="gpt-6-luna", cache_salt="test_salt")
    key5 = client_with_salt._compute_cache_key(messages)
    assert key1 != key5


def test_chat_basic(temp_dirs, mock_openai_response):
    """Test basic chat completion."""
    with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
        client = LLMClient()
    
    messages = [{"role": "user", "content": "Hello"}]
    
    with patch.object(client.client.chat.completions, "create", return_value=mock_openai_response):
        response = client.chat(messages)
    
    assert response["content"] == "Test response"
    assert response["input_tokens"] == 10
    assert response["output_tokens"] == 5
    assert response["cached"] is False


def test_chat_caching(temp_dirs, mock_openai_response):
    """Test that second identical call returns from cache with zero cost."""
    with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
        client = LLMClient()
    
    messages = [{"role": "user", "content": "Hello"}]
    
    with patch.object(client.client.chat.completions, "create", return_value=mock_openai_response) as mock_create:
        # First call
        response1 = client.chat(messages)
        assert response1["cached"] is False
        assert mock_create.call_count == 1
        
        # Second call should hit cache
        response2 = client.chat(messages)
        assert response2["cached"] is True
        assert mock_create.call_count == 1  # No additional API call
        
        # Content should be identical
        assert response1["content"] == response2["content"]


def test_cost_logging(temp_dirs, mock_openai_response):
    """Test that costs are logged correctly."""
    with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
        client = LLMClient(model="gpt-6-luna")
    
    messages = [{"role": "user", "content": "Hello"}]
    
    with patch.object(client.client.chat.completions, "create", return_value=mock_openai_response):
        # First call (not cached)
        client.chat(messages)
        
        # Second call (cached)
        client.chat(messages)
    
    # Check cost log
    with open(LLMConfig.COST_LOG, "r") as f:
        lines = f.readlines()
    
    # Header + 2 entries
    assert len(lines) == 3
    
    # Parse first entry (not cached)
    fields1 = lines[1].strip().split(",")
    assert fields1[1] == "gpt-6-luna"  # model
    assert fields1[2] == "False"  # cache_hit
    assert fields1[3] == "10"  # input_tokens
    assert fields1[4] == "5"  # output_tokens
    
    # Parse second entry (cached)
    fields2 = lines[2].strip().split(",")
    assert fields2[2] == "True"  # cache_hit
    assert fields2[3] == "0"  # input_tokens (no API call)
    assert fields2[4] == "0"  # output_tokens (no API call)
    assert float(fields2[7]) == 0.0  # total_cost_usd should be zero


def test_json_mode_success(temp_dirs):
    """Test JSON output mode with valid response."""
    with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
        client = LLMClient()
    
    messages = [{"role": "user", "content": "Generate test data"}]
    
    # Mock response with valid JSON
    mock_response = Mock()
    mock_response.choices = [Mock()]
    mock_response.choices[0].message.content = json.dumps({"message": "Hello", "count": 42})
    mock_response.usage.prompt_tokens = 10
    mock_response.usage.completion_tokens = 5
    
    with patch.object(client.client.chat.completions, "create", return_value=mock_response):
        result = client.chat_json(messages, response_model=TestResponse)
    
    assert isinstance(result, TestResponse)
    assert result.message == "Hello"
    assert result.count == 42


def test_json_mode_invalid_json(temp_dirs):
    """Test JSON mode handles invalid JSON."""
    with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
        client = LLMClient()
    
    messages = [{"role": "user", "content": "Generate test data"}]
    
    # Mock response with invalid JSON
    mock_response = Mock()
    mock_response.choices = [Mock()]
    mock_response.choices[0].message.content = "Not valid JSON"
    mock_response.usage.prompt_tokens = 10
    mock_response.usage.completion_tokens = 5
    
    with patch.object(client.client.chat.completions, "create", return_value=mock_response):
        result = client.chat_json(messages, response_model=TestResponse, max_retries_on_validation_error=0)
    
    # Should return error dict
    assert isinstance(result, dict)
    assert result["error"] == "validation_failed"
    assert "raw_content" in result


def test_json_mode_validation_error(temp_dirs):
    """Test JSON mode handles Pydantic validation errors."""
    with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
        client = LLMClient()
    
    messages = [{"role": "user", "content": "Generate test data"}]
    
    # Mock response with valid JSON but invalid data
    mock_response = Mock()
    mock_response.choices = [Mock()]
    mock_response.choices[0].message.content = json.dumps({"message": "Hello", "count": -1})  # count must be >= 0
    mock_response.usage.prompt_tokens = 10
    mock_response.usage.completion_tokens = 5
    
    with patch.object(client.client.chat.completions, "create", return_value=mock_response):
        result = client.chat_json(messages, response_model=TestResponse, max_retries_on_validation_error=0)
    
    # Should return error dict
    assert isinstance(result, dict)
    assert result["error"] == "validation_failed"


def test_cache_disabled(temp_dirs, mock_openai_response):
    """Test that caching can be disabled."""
    with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
        client = LLMClient(cache_enabled=False)
    
    messages = [{"role": "user", "content": "Hello"}]
    
    with patch.object(client.client.chat.completions, "create", return_value=mock_openai_response) as mock_create:
        # First call
        response1 = client.chat(messages)
        assert response1["cached"] is False
        
        # Second call should also hit API (not cached)
        response2 = client.chat(messages)
        assert response2["cached"] is False
        assert mock_create.call_count == 2  # Two API calls


def test_get_client_factory(temp_dirs):
    """Test factory function."""
    with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
        client = get_client(model="gpt-6-luna", temperature=0.5)
    
    assert client.model == "gpt-6-luna"
    assert client.temperature == 0.5


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
