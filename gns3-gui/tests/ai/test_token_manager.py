#!/usr/bin/env python
#
# Copyright (C) 2026 GNS3 Technologies Inc.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

"""
Unit tests for TokenManager
"""

import pytest
import json
from gns3.ai.token_manager import TokenManager, Provider, TokenBudget, MODEL_LIMITS


class TestTokenManager:
    """Tests for TokenManager class"""
    
    def test_init_openai(self):
        """Test initialization with OpenAI provider"""
        manager = TokenManager(Provider.OPENAI, "gpt-4o")
        assert manager._provider == Provider.OPENAI
        assert manager._model == "gpt-4o"
    
    def test_init_anthropic(self):
        """Test initialization with Anthropic provider"""
        manager = TokenManager(Provider.ANTHROPIC, "claude-sonnet-4-20250514")
        assert manager._provider == Provider.ANTHROPIC
        assert manager._model == "claude-sonnet-4-20250514"
    
    def test_get_model_limit_known_model(self):
        """Test getting model limit for known model"""
        manager = TokenManager(Provider.OPENAI, "gpt-4o")
        limit = manager.get_model_limit()
        assert limit == 128000
    
    def test_get_model_limit_unknown_model(self):
        """Test getting model limit for unknown model falls back to default"""
        manager = TokenManager(Provider.OPENAI, "unknown-model")
        limit = manager.get_model_limit()
        assert limit == 128000  # Default OpenAI limit
    
    def test_get_model_limit_anthropic_default(self):
        """Test getting default limit for Anthropic"""
        manager = TokenManager(Provider.ANTHROPIC, "unknown-model")
        limit = manager.get_model_limit()
        assert limit == 200000  # Default Anthropic limit
    
    def test_count_tokens_empty(self):
        """Test counting tokens for empty string"""
        manager = TokenManager(Provider.ANTHROPIC)
        count = manager.count_tokens("")
        assert count == 0
    
    def test_count_tokens_simple_text(self):
        """Test counting tokens for simple text"""
        manager = TokenManager(Provider.ANTHROPIC)
        count = manager.count_tokens("Hello, world!")
        # With 3.5 chars per token estimate: 13/3.5 + 1 ≈ 5
        assert count > 0
        assert count < 20
    
    def test_count_tokens_long_text(self):
        """Test counting tokens for longer text"""
        manager = TokenManager(Provider.ANTHROPIC)
        text = "This is a longer piece of text that should result in more tokens. " * 10
        count = manager.count_tokens(text)
        assert count > 100
    
    def test_count_message_tokens_simple(self):
        """Test counting tokens for a simple message"""
        manager = TokenManager(Provider.ANTHROPIC)
        message = {"role": "user", "content": "Hello, how are you?"}
        count = manager.count_message_tokens(message)
        assert count > 0
    
    def test_count_message_tokens_with_tool_calls(self):
        """Test counting tokens for message with tool calls"""
        manager = TokenManager(Provider.OPENAI)
        message = {
            "role": "assistant",
            "content": "Let me help you with that.",
            "tool_calls": [
                {
                    "id": "call_123",
                    "type": "function",
                    "function": {
                        "name": "create_node",
                        "arguments": '{"name": "R1", "template": "Cisco"}'
                    }
                }
            ]
        }
        count = manager.count_message_tokens(message)
        assert count > 10  # Should include overhead for tool calls
    
    def test_count_messages_tokens_multiple(self):
        """Test counting tokens for multiple messages"""
        manager = TokenManager(Provider.ANTHROPIC)
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!"},
            {"role": "user", "content": "How are you?"}
        ]
        count = manager.count_messages_tokens(messages)
        assert count > 0
    
    def test_count_tools_tokens(self):
        """Test counting tokens for tool definitions"""
        manager = TokenManager(Provider.OPENAI)
        tools = [
            {
                "name": "create_node",
                "description": "Create a new node in the topology",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "template": {"type": "string"}
                    }
                }
            }
        ]
        count = manager.count_tools_tokens(tools)
        assert count > 0
    
    def test_count_tools_tokens_empty(self):
        """Test counting tokens for empty tools list"""
        manager = TokenManager(Provider.OPENAI)
        count = manager.count_tools_tokens([])
        assert count == 0
    
    def test_calculate_budget(self):
        """Test calculating token budget"""
        manager = TokenManager(Provider.OPENAI, "gpt-4o")
        
        system_prompt = "You are a helpful assistant."
        context = "The topology has 3 routers."
        messages = [
            {"role": "user", "content": "Create a router"},
            {"role": "assistant", "content": "I'll create a router for you."}
        ]
        
        budget = manager.calculate_budget(system_prompt, context, messages)
        
        assert isinstance(budget, TokenBudget)
        assert budget.total_limit == 128000
        assert budget.system_tokens > 0
        assert budget.context_tokens > 0
        assert budget.conversation_tokens > 0
        assert budget.response_reserve > 0
        assert budget.available_for_conversation > 0
    
    def test_token_budget_properties(self):
        """Test TokenBudget computed properties"""
        budget = TokenBudget(
            total_limit=10000,
            system_tokens=500,
            context_tokens=1000,
            conversation_tokens=2000,
            response_reserve=1000,
            available_for_conversation=5500
        )
        
        assert budget.used_tokens == 3500
        assert budget.remaining_tokens == 5500
        assert budget.utilization_percent == 35.0
    
    def test_get_context_budget(self):
        """Test getting available context budget"""
        manager = TokenManager(Provider.OPENAI, "gpt-4o")
        budget = manager.get_context_budget("You are a helpful assistant.")
        
        # Should be between min (4000) and max (20% of 128k = 25600)
        assert budget >= 4000
        assert budget <= 25600
    
    def test_get_conversation_budget(self):
        """Test getting available conversation budget"""
        manager = TokenManager(Provider.OPENAI, "gpt-4o")
        budget = manager.get_conversation_budget(
            system_prompt="You are a helpful assistant.",
            context="Small topology context."
        )
        
        # Should leave room after system and context
        assert budget > 0
        assert budget < 128000
    
    def test_should_summarize_below_threshold(self):
        """Test should_summarize returns False when below threshold"""
        manager = TokenManager(Provider.OPENAI, "gpt-4o")
        messages = [{"role": "user", "content": "Hello"}]
        
        assert manager.should_summarize(messages) is False
    
    def test_should_summarize_above_threshold(self):
        """Test should_summarize returns True when above threshold"""
        manager = TokenManager(Provider.ANTHROPIC)
        # Create many messages to exceed threshold
        messages = [
            {"role": "user", "content": "x" * 10000}
            for _ in range(100)
        ]
        
        # This should exceed 70% of max conversation budget
        result = manager.should_summarize(messages, threshold_percent=1.0)  # Very low threshold
        assert result is True
    
    def test_get_summarization_split(self):
        """Test getting summarization split point"""
        manager = TokenManager(Provider.ANTHROPIC)
        messages = [
            {"role": "user", "content": f"Message {i}"}
            for i in range(10)
        ]
        
        to_summarize, to_keep = manager.get_summarization_split(messages, keep_recent_percent=50.0)
        
        assert len(to_summarize) == 5
        assert len(to_keep) == 5
    
    def test_get_summarization_split_empty(self):
        """Test summarization split with empty messages"""
        manager = TokenManager(Provider.ANTHROPIC)
        to_summarize, to_keep = manager.get_summarization_split([])
        
        assert to_summarize == []
        assert to_keep == []
    
    def test_truncate_to_budget_within_limit(self):
        """Test truncation when messages are within budget"""
        manager = TokenManager(Provider.ANTHROPIC)
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi!"}
        ]
        
        result = manager.truncate_to_budget(messages, max_tokens=10000)
        assert len(result) == len(messages)
    
    def test_truncate_to_budget_over_limit(self):
        """Test truncation when messages exceed budget"""
        manager = TokenManager(Provider.ANTHROPIC)
        messages = [
            {"role": "user", "content": "x" * 1000}
            for _ in range(20)
        ]
        
        result = manager.truncate_to_budget(messages, max_tokens=1000)
        assert len(result) < len(messages)
    
    def test_set_model(self):
        """Test changing the model"""
        manager = TokenManager(Provider.OPENAI, "gpt-4o")
        manager.set_model("gpt-4")
        assert manager._model == "gpt-4"
    
    def test_set_provider(self):
        """Test changing the provider"""
        manager = TokenManager(Provider.OPENAI, "gpt-4o")
        manager.set_provider(Provider.ANTHROPIC)
        assert manager._provider == Provider.ANTHROPIC


class TestModelLimits:
    """Tests for model limits configuration"""
    
    def test_openai_models_have_limits(self):
        """Test that OpenAI models have defined limits"""
        openai_models = ["gpt-4", "gpt-4o", "gpt-3.5-turbo"]
        for model in openai_models:
            assert model in MODEL_LIMITS
    
    def test_anthropic_models_have_limits(self):
        """Test that Anthropic models have defined limits"""
        anthropic_models = ["claude-sonnet-4-20250514", "claude-3-opus-20240229"]
        for model in anthropic_models:
            assert model in MODEL_LIMITS
    
    def test_all_limits_are_positive(self):
        """Test that all model limits are positive integers"""
        for model, limit in MODEL_LIMITS.items():
            assert isinstance(limit, int)
            assert limit > 0
