"""
LLM Client with SQLite Caching, Cost Logging, and Retry Logic

This is the ONLY path any LLM call may take in the CRAG-MAIDS system.
Supports both OpenAI and Groq APIs.

Provides:
- SQLite response cache keyed by hash(model + messages + params)
- Token and USD cost logging per call to runs/cost_log.csv
- Retry with exponential backoff on rate-limit errors
- JSON output mode and parsing with validation
"""

import hashlib
import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import openai
from openai import OpenAI
from pydantic import BaseModel, ValidationError
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class LLMConfig:
    """Configuration for LLM client."""
    
    # Pricing per 1M tokens (as of model deployment)
    # Groq pricing: https://groq.com/pricing/
    PRICING = {
        # OpenAI models
        "gpt-6-luna": {"input": 0.10, "output": 0.50},
        "gpt-4o": {"input": 2.50, "output": 10.00},
        "gpt-4o-mini": {"input": 0.15, "output": 0.60},
        # Groq models (much cheaper!)
        "qwen/qwen3.8-27b": {"input": 0.80, "output": 4.00},  # Current default (Nov 2026)
        "openai/gpt-oss-120b": {"input": 0.15, "output": 0.60},
        "openai/gpt-oss-20b": {"input": 0.075, "output": 0.30},
        # Legacy Groq models (deprecated/unavailable as of Nov 2026)
        "llama-3.1-70b-versatile": {"input": 0.59, "output": 0.79},
        "llama-3.1-8b-instant": {"input": 0.05, "output": 0.08},
        "llama3-70b-8192": {"input": 0.59, "output": 0.79},
        "llama3-8b-8192": {"input": 0.05, "output": 0.08},
        "mixtral-8x7b-32768": {"input": 0.24, "output": 0.24},
        "gemma-7b-it": {"input": 0.07, "output": 0.07},
    }
    
    # API endpoints
    GROQ_BASE_URL = "https://api.groq.com/openai/v1"
    
    # Retry configuration
    MAX_RETRIES = 5
    INITIAL_BACKOFF = 1.0  # seconds
    MAX_BACKOFF = 60.0
    
    # Paths
    CACHE_DB = "runs/llm_cache.db"
    COST_LOG = "runs/cost_log.csv"


class LLMClient:
    """
    LLM client supporting both OpenAI and Groq APIs with caching, cost tracking, and retry logic.
    
    Usage:
        # Using Groq (recommended for cost)
        client = LLMClient(
            model="llama-3.1-70b-versatile",
            provider="groq",
            api_key=os.getenv("GROQ_API_KEY")
        )
        
        # Using OpenAI
        client = LLMClient(
            model="gpt-6-luna",
            provider="openai",
            api_key=os.getenv("OPENAI_API_KEY")
        )
        
        response = client.chat(messages=[{"role": "user", "content": "Hello"}])
    """
    
    def __init__(
        self,
        model: str = "llama-3.1-70b-versatile",
        provider: str = "groq",
        temperature: float = 0.0,
        api_key: Optional[str] = None,
        cache_enabled: bool = True,
        cost_logging: bool = True,
        cache_salt: Optional[str] = None,
    ):
        """
        Initialize LLM client.
        
        Args:
            model: Model name (default: llama-3.1-70b-versatile for Groq)
            provider: API provider: "groq" or "openai" (default: groq)
            temperature: Sampling temperature (default: 0.0 for determinism)
            api_key: API key (defaults to GROQ_API_KEY or OPENAI_API_KEY env var)
            cache_enabled: Enable SQLite response caching
            cost_logging: Enable cost logging to CSV
            cache_salt: Optional salt for cache key (for variance checks)
        """
        self.model = model
        self.provider = provider.lower()
        self.temperature = temperature
        self.cache_enabled = cache_enabled
        self.cost_logging = cost_logging
        self.cache_salt = cache_salt or ""
        
        # Initialize API client based on provider
        if self.provider == "groq":
            api_key = api_key or os.getenv("GROQ_API_KEY")
            if not api_key:
                raise ValueError(
                    "Groq API key not found. Set GROQ_API_KEY environment variable "
                    "or pass api_key parameter."
                )
            self.client = OpenAI(
                api_key=api_key,
                base_url=LLMConfig.GROQ_BASE_URL
            )
        elif self.provider == "openai":
            api_key = api_key or os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError(
                    "OpenAI API key not found. Set OPENAI_API_KEY environment variable "
                    "or pass api_key parameter."
                )
            self.client = OpenAI(api_key=api_key)
        else:
            raise ValueError(f"Unknown provider: {provider}. Use 'groq' or 'openai'.")
        
        # Initialize cache database
        if self.cache_enabled:
            self._init_cache_db()
        
        # Initialize cost log
        if self.cost_logging:
            self._init_cost_log()
    
    def _init_cache_db(self):
        """Initialize SQLite cache database."""
        Path(LLMConfig.CACHE_DB).parent.mkdir(parents=True, exist_ok=True)
        
        conn = sqlite3.connect(LLMConfig.CACHE_DB)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cache (
                cache_key TEXT PRIMARY KEY,
                model TEXT NOT NULL,
                response TEXT NOT NULL,
                input_tokens INTEGER,
                output_tokens INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        conn.close()
    
    def _init_cost_log(self):
        """Initialize CSV cost log with headers."""
        Path(LLMConfig.COST_LOG).parent.mkdir(parents=True, exist_ok=True)
        
        if not Path(LLMConfig.COST_LOG).exists():
            with open(LLMConfig.COST_LOG, "w") as f:
                f.write("timestamp,model,cache_hit,input_tokens,output_tokens,"
                       "input_cost_usd,output_cost_usd,total_cost_usd\n")
    
    def _compute_cache_key(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> str:
        """
        Compute cache key from model, messages, and parameters.
        
        Args:
            messages: Chat messages
            **kwargs: Additional parameters (temperature, max_tokens, etc.)
        
        Returns:
            SHA256 hash as hex string
        """
        # Build canonical representation
        cache_data = {
            "model": self.model,
            "messages": messages,
            "temperature": kwargs.get("temperature", self.temperature),
            "max_tokens": kwargs.get("max_tokens"),
            "response_format": kwargs.get("response_format"),
            "salt": self.cache_salt,
        }
        
        # Serialize and hash
        canonical = json.dumps(cache_data, sort_keys=True)
        return hashlib.sha256(canonical.encode()).hexdigest()
    
    def _get_cached_response(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve cached response if available.
        
        Args:
            cache_key: Cache key
        
        Returns:
            Cached response dict or None
        """
        if not self.cache_enabled:
            return None
        
        conn = sqlite3.connect(LLMConfig.CACHE_DB)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT response, input_tokens, output_tokens FROM cache WHERE cache_key = ?",
            (cache_key,)
        )
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                "content": row[0],  # Content string directly from DB
                "input_tokens": row[1],
                "output_tokens": row[2],
                "cached": True,
            }
        return None
    
    def _save_to_cache(
        self,
        cache_key: str,
        content: str,
        input_tokens: int,
        output_tokens: int
    ):
        """Save response to cache."""
        if not self.cache_enabled:
            return
        
        conn = sqlite3.connect(LLMConfig.CACHE_DB)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO cache (cache_key, model, response, input_tokens, output_tokens) "
            "VALUES (?, ?, ?, ?, ?)",
            (cache_key, self.model, content, input_tokens, output_tokens)
        )
        conn.commit()
        conn.close()
    
    def _log_cost(
        self,
        cache_hit: bool,
        input_tokens: int,
        output_tokens: int
    ):
        """Log token usage and cost to CSV."""
        if not self.cost_logging:
            return
        
        # Calculate costs
        pricing = LLMConfig.PRICING.get(self.model, {"input": 0.0, "output": 0.0})
        input_cost = (input_tokens / 1_000_000) * pricing["input"]
        output_cost = (output_tokens / 1_000_000) * pricing["output"]
        total_cost = input_cost + output_cost
        
        # Append to log
        with open(LLMConfig.COST_LOG, "a") as f:
            timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
            f.write(
                f"{timestamp},{self.model},{cache_hit},{input_tokens},{output_tokens},"
                f"{input_cost:.6f},{output_cost:.6f},{total_cost:.6f}\n"
            )
    
    def chat(
        self,
        messages: List[Dict[str, str]],
        max_tokens: Optional[int] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Call OpenAI Chat API with caching and retry logic.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            max_tokens: Maximum tokens to generate
            **kwargs: Additional OpenAI API parameters
        
        Returns:
            Dict with 'content', 'input_tokens', 'output_tokens', 'cached'
        """
        # Compute cache key
        cache_key = self._compute_cache_key(messages, max_tokens=max_tokens, **kwargs)
        
        # Check cache
        cached = self._get_cached_response(cache_key)
        if cached:
            self._log_cost(
                cache_hit=True,
                input_tokens=0,  # No API call made
                output_tokens=0
            )
            return cached
        
        # Make API call with retry logic
        backoff = LLMConfig.INITIAL_BACKOFF
        last_exception = None
        
        for attempt in range(LLMConfig.MAX_RETRIES):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=kwargs.get("temperature", self.temperature),
                    max_tokens=max_tokens,
                    **{k: v for k, v in kwargs.items() if k != "temperature"}
                )
                
                # Extract response
                content = response.choices[0].message.content
                input_tokens = response.usage.prompt_tokens
                output_tokens = response.usage.completion_tokens
                
                # Build result
                result = {
                    "content": content,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "cached": False,
                }
                
                # Save to cache
                self._save_to_cache(cache_key, content, input_tokens, output_tokens)
                
                # Log cost
                self._log_cost(
                    cache_hit=False,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens
                )
                
                return result
                
            except openai.RateLimitError as e:
                last_exception = e
                if attempt < LLMConfig.MAX_RETRIES - 1:
                    sleep_time = min(backoff, LLMConfig.MAX_BACKOFF)
                    print(f"Rate limit hit. Retrying in {sleep_time:.1f}s... (attempt {attempt + 1}/{LLMConfig.MAX_RETRIES})")
                    time.sleep(sleep_time)
                    backoff *= 2
                else:
                    raise
            
            except openai.APIError as e:
                # Retry on server errors
                last_exception = e
                if attempt < LLMConfig.MAX_RETRIES - 1 and e.status_code >= 500:
                    sleep_time = min(backoff, LLMConfig.MAX_BACKOFF)
                    print(f"API error {e.status_code}. Retrying in {sleep_time:.1f}s...")
                    time.sleep(sleep_time)
                    backoff *= 2
                else:
                    raise
        
        # All retries exhausted
        raise last_exception
    
    def chat_json(
        self,
        messages: List[Dict[str, str]],
        response_model: type[BaseModel],
        max_retries_on_validation_error: int = 1,
        **kwargs
    ) -> Union[BaseModel, Dict[str, Any]]:
        """
        Call OpenAI Chat API with JSON output mode and Pydantic validation.
        
        Args:
            messages: Chat messages
            response_model: Pydantic model for response validation
            max_retries_on_validation_error: Retries on invalid JSON/validation failure
            **kwargs: Additional parameters for chat()
        
        Returns:
            Validated Pydantic model instance, or dict with 'error' on final failure
        """
        # Request JSON output
        kwargs["response_format"] = {"type": "json_object"}
        
        for attempt in range(max_retries_on_validation_error + 1):
            # Get response
            response = self.chat(messages, **kwargs)
            content = response["content"]
            
            try:
                # Parse JSON
                data = json.loads(content)
                
                # Validate with Pydantic
                validated = response_model(**data)
                return validated
                
            except (json.JSONDecodeError, ValidationError) as e:
                if attempt < max_retries_on_validation_error:
                    # Add error to messages and retry
                    error_msg = f"Invalid response: {str(e)}\n\nPlease provide a valid JSON response matching the schema."
                    messages.append({"role": "assistant", "content": content})
                    messages.append({"role": "user", "content": error_msg})
                else:
                    # Final failure
                    return {
                        "error": "validation_failed",
                        "raw_content": content,
                        "exception": str(e)
                    }
        
        return {"error": "max_retries_exceeded"}
    
    def get_cost_summary(self) -> Dict[str, Any]:
        """
        Get cost summary from the cost log.
        
        Returns:
            Dict with total calls, tokens, and cost
        """
        if not Path(LLMConfig.COST_LOG).exists():
            return {
                "total_calls": 0,
                "total_tokens": 0,
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "total_cost": 0.0,
                "model": self.model,
                "provider": self.provider
            }
        
        import pandas as pd
        df = pd.read_csv(LLMConfig.COST_LOG)
        
        # Filter to this model
        model_df = df[df['model'] == self.model]
        
        return {
            "total_calls": len(model_df),
            "total_tokens": int(model_df['input_tokens'].sum() + model_df['output_tokens'].sum()),
            "total_input_tokens": int(model_df['input_tokens'].sum()),
            "total_output_tokens": int(model_df['output_tokens'].sum()),
            "total_cost": float(model_df['total_cost_usd'].sum()),
            "model": self.model,
            "provider": self.provider
        }


def get_client(
    model: str = "llama-3.1-70b-versatile",
    provider: str = "groq",
    temperature: float = 0.0,
    **kwargs
) -> LLMClient:
    """
    Factory function to get an LLM client instance.
    
    Args:
        model: Model name (default: llama-3.1-70b-versatile for Groq)
        provider: API provider: "groq" or "openai" (default: groq)
        temperature: Sampling temperature
        **kwargs: Additional LLMClient parameters
    
    Returns:
        Configured LLMClient instance
    """
    return LLMClient(model=model, provider=provider, temperature=temperature, **kwargs)


# Example usage and testing
if __name__ == "__main__":
    # Basic usage
    client = get_client()
    
    # Simple chat
    response = client.chat(
        messages=[
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": "Say 'Hello, World!' in JSON format."}
        ]
    )
    print("Response:", response["content"])
    print(f"Tokens: {response['input_tokens']} in, {response['output_tokens']} out")
    print(f"Cached: {response['cached']}")
    
    # Second call should hit cache
    response2 = client.chat(
        messages=[
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": "Say 'Hello, World!' in JSON format."}
        ]
    )
    print(f"\nSecond call cached: {response2['cached']}")
    
    # JSON mode with validation
    from pydantic import Field
    
    class GreetingResponse(BaseModel):
        message: str = Field(description="The greeting message")
        language: str = Field(description="The language used")
    
    validated = client.chat_json(
        messages=[
            {"role": "user", "content": "Say hello in JSON with 'message' and 'language' fields."}
        ],
        response_model=GreetingResponse
    )
    
    if isinstance(validated, GreetingResponse):
        print(f"\nValidated response: {validated.message} ({validated.language})")
    else:
        print(f"\nValidation error: {validated}")
