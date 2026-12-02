"""
Multi-Provider LLM Client (Gemini + Groq)

Load balances between Gemini (free tier) and Groq (paid) to minimize costs.
Strategy:
1. Try Gemini first (1,500 free requests/day, 1M tokens/day)
2. Fall back to Groq on rate limit or failure
3. Distribute load based on availability

This module wraps the existing LLMClient to add multi-provider support.
"""

import os
import time
import random
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv

# Try importing new google.genai (Gemini 2.0+ SDK)
try:
    from google import genai
    GEMINI_AVAILABLE = True
    GEMINI_SDK = "new"  # New SDK
except ImportError:
    # Try old google.generativeai
    try:
        import google.generativeai as genai
        GEMINI_AVAILABLE = True
        GEMINI_SDK = "old"  # Old SDK
    except ImportError:
        GEMINI_AVAILABLE = False
        GEMINI_SDK = None
        print("⚠️  google-generativeai not installed. Run: pip install google-generativeai")

from src.llm import LLMClient

load_dotenv()


class MultiProviderClient:
    """
    Load-balancing LLM client that uses Gemini (free) and Groq (paid).
    
    Usage:
        client = MultiProviderClient(
            gemini_key=os.getenv("GEMINI_API_KEY"),
            groq_key=os.getenv("GROQ_API_KEY")
        )
        
        response = client.chat(
            messages=[{"role": "user", "content": "Hello"}],
            response_format={"type": "json_object"}
        )
    """
    
    def __init__(
        self,
        gemini_key: Optional[str] = None,
        groq_key: Optional[str] = None,
        gemini_model: str = "gemini-1.5-flash",
        groq_model: str = "qwen/qwen3.8-27b",
        prefer_gemini: bool = True
    ):
        """
        Initialize multi-provider client.
        
        Args:
            gemini_key: Gemini API key (free tier: 1,500 req/day)
            groq_key: Groq API key (paid)
            gemini_model: Gemini model name
            groq_model: Groq model name
            prefer_gemini: Try Gemini first to maximize free tier usage
        """
        self.prefer_gemini = prefer_gemini
        self.gemini_key = gemini_key or os.getenv("GEMINI_API_KEY")
        self.groq_key = groq_key or os.getenv("GROQ_API_KEY")
        
        # Initialize Gemini if available
        self.gemini_enabled = False
        if GEMINI_AVAILABLE and self.gemini_key:
            try:
                if GEMINI_SDK == "new":
                    # New SDK: google.genai
                    self.gemini_client = genai.Client(api_key=self.gemini_key)
                    self.gemini_model_name = gemini_model
                    self.gemini_enabled = True
                    print(f"✅ Gemini initialized (new SDK): {gemini_model}")
                else:
                    # Old SDK: google.generativeai
                    genai.configure(api_key=self.gemini_key)
                    self.gemini_model = genai.GenerativeModel(gemini_model)
                    self.gemini_enabled = True
                    print(f"✅ Gemini initialized (old SDK): {gemini_model}")
            except Exception as e:
                print(f"⚠️  Gemini initialization failed: {e}")
        
        # Initialize Groq
        self.groq_enabled = False
        if self.groq_key:
            try:
                self.groq_client = LLMClient(
                    model=groq_model,
                    provider="groq"
                )
                self.groq_enabled = True
                print(f"✅ Groq initialized: {groq_model}")
            except Exception as e:
                print(f"⚠️  Groq initialization failed: {e}")
        
        # Stats
        self.stats = {
            "gemini_calls": 0,
            "groq_calls": 0,
            "gemini_failures": 0,
            "groq_failures": 0,
            "total_calls": 0
        }
    
    def chat(
        self,
        messages: List[Dict[str, str]],
        response_format: Optional[Dict] = None,
        temperature: float = 0.0,
        max_tokens: Optional[int] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Call LLM with automatic provider selection and fallback.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            response_format: {"type": "json_object"} for JSON mode
            temperature: Sampling temperature
            max_tokens: Max output tokens
        
        Returns:
            Dict with 'content', 'input_tokens', 'output_tokens', 'cached', 'provider'
        """
        self.stats["total_calls"] += 1
        
        # Determine provider order
        if self.prefer_gemini and self.gemini_enabled:
            providers = ["gemini", "groq"]
        else:
            providers = ["groq", "gemini"]
        
        # Try providers in order
        last_error = None
        for provider in providers:
            if provider == "gemini" and self.gemini_enabled:
                try:
                    result = self._call_gemini(messages, response_format, temperature, max_tokens)
                    self.stats["gemini_calls"] += 1
                    result["provider"] = "gemini"
                    return result
                except Exception as e:
                    self.stats["gemini_failures"] += 1
                    last_error = e
                    print(f"⚠️  Gemini failed: {str(e)[:100]}... Trying Groq")
                    continue
            
            elif provider == "groq" and self.groq_enabled:
                try:
                    result = self._call_groq(messages, response_format, temperature, max_tokens, **kwargs)
                    self.stats["groq_calls"] += 1
                    result["provider"] = "groq"
                    return result
                except Exception as e:
                    self.stats["groq_failures"] += 1
                    last_error = e
                    print(f"⚠️  Groq failed: {str(e)[:100]}")
                    continue
        
        # Both failed
        raise Exception(f"All providers failed. Last error: {last_error}")
    
    def _call_gemini(
        self,
        messages: List[Dict[str, str]],
        response_format: Optional[Dict],
        temperature: float,
        max_tokens: Optional[int]
    ) -> Dict[str, Any]:
        """Call Gemini API (supports both old and new SDK)."""
        # Convert OpenAI-style messages to Gemini format
        if len(messages) == 1 and messages[0]["role"] == "user":
            prompt = messages[0]["content"]
        else:
            # Build conversation history
            prompt_parts = []
            for msg in messages:
                role = msg["role"]
                content = msg["content"]
                if role == "system":
                    prompt_parts.append(f"System: {content}")
                elif role == "user":
                    prompt_parts.append(f"User: {content}")
                elif role == "assistant":
                    prompt_parts.append(f"Assistant: {content}")
            prompt = "\n\n".join(prompt_parts)
        
        # Add JSON instruction if needed
        if response_format and response_format.get("type") == "json_object":
            prompt += "\n\nRespond ONLY with valid JSON. No other text."
        
        if GEMINI_SDK == "new":
            # New SDK (google.genai.Client)
            generation_config = {
                "temperature": temperature,
            }
            if max_tokens:
                generation_config["max_output_tokens"] = max_tokens
            
            if response_format and response_format.get("type") == "json_object":
                generation_config["response_mime_type"] = "application/json"
            
            # Generate using new SDK
            response = self.gemini_client.models.generate_content(
                model=self.gemini_model_name,
                contents=prompt,
                config=generation_config
            )
            
            content = response.text
            
        else:
            # Old SDK (google.generativeai.GenerativeModel)
            generation_config = {
                "temperature": temperature,
            }
            if max_tokens:
                generation_config["max_output_tokens"] = max_tokens
            
            if response_format and response_format.get("type") == "json_object":
                generation_config["response_mime_type"] = "application/json"
            
            # Generate using old SDK
            response = self.gemini_model.generate_content(
                prompt,
                generation_config=generation_config
            )
            
            content = response.text
        
        # Estimate tokens (Gemini doesn't always provide exact counts)
        # Rough estimate: 1 token ≈ 4 characters
        input_tokens = len(prompt) // 4
        output_tokens = len(content) // 4
        
        return {
            "content": content,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cached": False
        }
    
    def _call_groq(
        self,
        messages: List[Dict[str, str]],
        response_format: Optional[Dict],
        temperature: float,
        max_tokens: Optional[int],
        **kwargs
    ) -> Dict[str, Any]:
        """Call Groq API via existing LLMClient."""
        # Build kwargs for Groq
        groq_kwargs = {"temperature": temperature}
        if response_format:
            groq_kwargs["response_format"] = response_format
        
        # Call Groq
        result = self.groq_client.chat(
            messages=messages,
            max_tokens=max_tokens,
            **groq_kwargs
        )
        
        return result
    
    def get_stats(self) -> Dict[str, Any]:
        """Get usage statistics."""
        return {
            **self.stats,
            "gemini_success_rate": (
                self.stats["gemini_calls"] / max(self.stats["gemini_calls"] + self.stats["gemini_failures"], 1)
            ),
            "groq_success_rate": (
                self.stats["groq_calls"] / max(self.stats["groq_calls"] + self.stats["groq_failures"], 1)
            ),
            "gemini_percentage": (
                self.stats["gemini_calls"] / max(self.stats["total_calls"], 1) * 100
            ),
            "groq_percentage": (
                self.stats["groq_calls"] / max(self.stats["total_calls"], 1) * 100
            )
        }
    
    def print_stats(self):
        """Print usage statistics."""
        stats = self.get_stats()
        print("\n" + "="*60)
        print("Multi-Provider Usage Statistics")
        print("="*60)
        print(f"Total calls: {stats['total_calls']}")
        print(f"Gemini calls: {stats['gemini_calls']} ({stats['gemini_percentage']:.1f}%)")
        print(f"Groq calls: {stats['groq_calls']} ({stats['groq_percentage']:.1f}%)")
        print(f"Gemini failures: {stats['gemini_failures']}")
        print(f"Groq failures: {stats['groq_failures']}")
        print(f"Gemini success rate: {stats['gemini_success_rate']*100:.1f}%")
        print(f"Groq success rate: {stats['groq_success_rate']*100:.1f}%")
        print("="*60)


# Example usage
if __name__ == "__main__":
    # Test multi-provider client
    client = MultiProviderClient()
    
    response = client.chat(
        messages=[{"role": "user", "content": "Say hello in 5 words"}]
    )
    
    print(f"Response: {response['content']}")
    print(f"Provider: {response['provider']}")
    print(f"Tokens: {response['input_tokens']} in, {response['output_tokens']} out")
    
    client.print_stats()
