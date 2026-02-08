#!/usr/bin/env python
#
# Copyright (C) 2026 GNS3 Technologies Inc.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.

"""
Token Manager for accurate token counting and budget allocation.

Supports both OpenAI and Anthropic providers with accurate token counting
using tiktoken (OpenAI) and character-based estimation (Anthropic).
"""

import json
import logging
from dataclasses import dataclass
from typing import List, Dict, Any, Optional
from enum import Enum

log = logging.getLogger(__name__)

# Try to import tiktoken for OpenAI token counting
try:
    import tiktoken
    TIKTOKEN_AVAILABLE = True
except ImportError:
    TIKTOKEN_AVAILABLE = False
    log.warning("tiktoken not available, using character-based estimation for OpenAI")


class Provider(Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"


@dataclass
class TokenBudget:
    """Token budget allocation for a request"""
    total_limit: int
    system_tokens: int
    context_tokens: int
    conversation_tokens: int
    response_reserve: int
    available_for_conversation: int
    
    @property
    def used_tokens(self) -> int:
        return self.system_tokens + self.context_tokens + self.conversation_tokens
    
    @property
    def remaining_tokens(self) -> int:
        return self.total_limit - self.used_tokens - self.response_reserve
    
    @property
    def utilization_percent(self) -> float:
        return (self.used_tokens / self.total_limit) * 100


# Model context limits (in tokens)
MODEL_LIMITS = {
    # OpenAI models
    "gpt-4": 8192,
    "gpt-4-32k": 32768,
    "gpt-4-turbo": 128000,
    "gpt-4-turbo-preview": 128000,
    "gpt-4o": 128000,
    "gpt-4o-mini": 128000,
    "gpt-4-1106-preview": 128000,
    "gpt-3.5-turbo": 16385,
    "gpt-3.5-turbo-16k": 16385,
    
    # Anthropic models
    "claude-3-opus-20240229": 200000,
    "claude-3-sonnet-20240229": 200000,
    "claude-3-haiku-20240307": 200000,
    "claude-sonnet-4-20250514": 200000,
    "claude-3-5-sonnet-20240620": 200000,
    "claude-3-5-sonnet-20241022": 200000,
    "claude-2.1": 200000,
    "claude-2.0": 100000,
    "claude-instant-1.2": 100000,
}

# Default limits if model not found
DEFAULT_OPENAI_LIMIT = 128000
DEFAULT_ANTHROPIC_LIMIT = 200000

# Tiktoken encoding mappings
TIKTOKEN_ENCODINGS = {
    "gpt-4": "cl100k_base",
    "gpt-4-32k": "cl100k_base",
    "gpt-4-turbo": "cl100k_base",
    "gpt-4-turbo-preview": "cl100k_base",
    "gpt-4o": "o200k_base",
    "gpt-4o-mini": "o200k_base",
    "gpt-3.5-turbo": "cl100k_base",
    "gpt-3.5-turbo-16k": "cl100k_base",
}


class TokenManager:
    """
    Manages token counting and budget allocation for LLM requests.
    
    Provides accurate token counting for both OpenAI and Anthropic,
    with fallback to character-based estimation when libraries unavailable.
    """
    
    # Token overhead for message formatting
    TOKENS_PER_MESSAGE_OPENAI = 4  # <|im_start|>{role}\n{content}<|im_end|>\n
    TOKENS_PER_NAME_OPENAI = -1  # If there's a name, role is omitted
    REPLY_OVERHEAD_OPENAI = 3  # <|im_start|>assistant<|im_sep|>
    
    # Default budget allocation percentages
    DEFAULT_SYSTEM_BUDGET_PERCENT = 5  # ~5% for system prompt
    DEFAULT_CONTEXT_BUDGET_PERCENT = 10  # ~10% for topology context
    DEFAULT_RESPONSE_RESERVE_PERCENT = 10  # ~10% reserved for response
    
    def __init__(self, provider: Provider, model: str = None):
        """
        Initialize token manager.
        
        :param provider: LLM provider (OpenAI or Anthropic)
        :param model: Model name for accurate limits and encoding
        """
        self._provider = provider
        self._model = model
        self._encoding = None
        
        # Initialize tiktoken encoder if available and using OpenAI
        if TIKTOKEN_AVAILABLE and provider == Provider.OPENAI:
            self._init_tiktoken_encoder()
        
        log.info(f"TokenManager initialized for {provider.value}, model: {model}")
    
    def _init_tiktoken_encoder(self):
        """Initialize tiktoken encoder for OpenAI models"""
        try:
            if self._model and self._model in TIKTOKEN_ENCODINGS:
                encoding_name = TIKTOKEN_ENCODINGS[self._model]
                self._encoding = tiktoken.get_encoding(encoding_name)
            else:
                # Default to cl100k_base for unknown models
                self._encoding = tiktoken.get_encoding("cl100k_base")
            log.debug(f"Tiktoken encoder initialized: {self._encoding.name}")
        except Exception as e:
            log.warning(f"Failed to initialize tiktoken: {e}")
            self._encoding = None
    
    def get_model_limit(self) -> int:
        """
        Get the context window limit for the current model.
        
        :return: Maximum tokens for the model
        """
        if self._model and self._model in MODEL_LIMITS:
            return MODEL_LIMITS[self._model]
        
        # Return default based on provider
        if self._provider == Provider.OPENAI:
            return DEFAULT_OPENAI_LIMIT
        else:
            return DEFAULT_ANTHROPIC_LIMIT
    
    def count_tokens(self, text: str) -> int:
        """
        Count tokens in a text string.
        
        :param text: Text to count tokens for
        :return: Number of tokens
        """
        if not text:
            return 0
        
        if self._provider == Provider.OPENAI and self._encoding:
            return len(self._encoding.encode(text))
        else:
            # Character-based estimation
            # Anthropic and fallback: ~4 characters per token on average
            return self._estimate_tokens(text)
    
    def _estimate_tokens(self, text: str) -> int:
        """
        Estimate tokens using character count.
        
        Average ratios:
        - English text: ~4 characters per token
        - Code/technical: ~3.5 characters per token
        - We use 3.5 to be conservative (slightly overestimate)
        
        :param text: Text to estimate
        :return: Estimated token count
        """
        if not text:
            return 0
        return int(len(text) / 3.5) + 1
    
    def count_message_tokens(self, message: Dict[str, Any]) -> int:
        """
        Count tokens in a single message.
        
        Accounts for message structure overhead.
        
        :param message: Message dict with role, content, etc.
        :return: Token count including overhead
        """
        tokens = 0
        
        # Add message structure overhead
        if self._provider == Provider.OPENAI:
            tokens += self.TOKENS_PER_MESSAGE_OPENAI
        else:
            tokens += 3  # Anthropic has similar overhead
        
        # Count content tokens
        content = message.get("content", "")
        if isinstance(content, str):
            tokens += self.count_tokens(content)
        elif isinstance(content, list):
            # Anthropic-style content blocks
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text":
                        tokens += self.count_tokens(block.get("text", ""))
                    elif block.get("type") == "tool_result":
                        tokens += self.count_tokens(block.get("content", ""))
                    elif block.get("type") == "tool_use":
                        tokens += self.count_tokens(block.get("name", ""))
                        tokens += self.count_tokens(json.dumps(block.get("input", {})))
        
        # Count tool calls (OpenAI format)
        tool_calls = message.get("tool_calls", [])
        for tc in tool_calls:
            if isinstance(tc, dict):
                func = tc.get("function", {})
                tokens += self.count_tokens(func.get("name", ""))
                tokens += self.count_tokens(func.get("arguments", ""))
                tokens += 5  # Overhead for tool call structure
        
        return tokens
    
    def count_messages_tokens(self, messages: List[Dict[str, Any]]) -> int:
        """
        Count total tokens in a list of messages.
        
        :param messages: List of message dicts
        :return: Total token count
        """
        total = 0
        for message in messages:
            total += self.count_message_tokens(message)
        
        # Add reply overhead
        if self._provider == Provider.OPENAI:
            total += self.REPLY_OVERHEAD_OPENAI
        
        return total
    
    def count_tools_tokens(self, tools: List[Dict[str, Any]]) -> int:
        """
        Count tokens used by tool definitions.
        
        :param tools: List of tool definitions
        :return: Token count for tools
        """
        if not tools:
            return 0
        
        # Convert tools to string representation for counting
        tools_str = json.dumps(tools)
        return self.count_tokens(tools_str)
    
    def calculate_budget(
        self,
        system_prompt: str,
        context: str,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]] = None,
        response_reserve: int = None
    ) -> TokenBudget:
        """
        Calculate token budget allocation for a request.
        
        :param system_prompt: System prompt text
        :param context: Topology/project context
        :param messages: Conversation messages
        :param tools: Tool definitions
        :param response_reserve: Tokens to reserve for response (default: 10% of limit)
        :return: TokenBudget with allocation details
        """
        model_limit = self.get_model_limit()
        
        # Calculate response reserve
        if response_reserve is None:
            response_reserve = int(model_limit * self.DEFAULT_RESPONSE_RESERVE_PERCENT / 100)
        
        # Count each component
        system_tokens = self.count_tokens(system_prompt)
        context_tokens = self.count_tokens(context)
        conversation_tokens = self.count_messages_tokens(messages)
        tools_tokens = self.count_tools_tokens(tools) if tools else 0
        
        # Add tools to system tokens (they're sent with the request)
        system_tokens += tools_tokens
        
        # Calculate available for conversation
        used = system_tokens + context_tokens + conversation_tokens
        available = model_limit - system_tokens - context_tokens - response_reserve
        
        return TokenBudget(
            total_limit=model_limit,
            system_tokens=system_tokens,
            context_tokens=context_tokens,
            conversation_tokens=conversation_tokens,
            response_reserve=response_reserve,
            available_for_conversation=max(0, available)
        )
    
    def get_context_budget(self, system_prompt: str = "", tools: List[Dict] = None) -> int:
        """
        Calculate how many tokens are available for context.
        
        Useful when building context to know the budget beforehand.
        
        :param system_prompt: Current system prompt
        :param tools: Tool definitions
        :return: Available tokens for context
        """
        model_limit = self.get_model_limit()
        
        # Reserve for system, response, and conversation
        system_tokens = self.count_tokens(system_prompt)
        tools_tokens = self.count_tools_tokens(tools) if tools else 0
        response_reserve = int(model_limit * self.DEFAULT_RESPONSE_RESERVE_PERCENT / 100)
        
        # Reserve a good chunk for conversation (at least 50% of model limit)
        conversation_reserve = int(model_limit * 0.5)
        
        available = model_limit - system_tokens - tools_tokens - response_reserve - conversation_reserve
        
        # Context should get at least 4000 tokens, up to 20% of model limit
        min_context = 4000
        max_context = int(model_limit * 0.2)
        
        return max(min_context, min(available, max_context))
    
    def get_conversation_budget(
        self,
        system_prompt: str,
        context: str,
        tools: List[Dict] = None,
        response_reserve: int = None
    ) -> int:
        """
        Calculate how many tokens are available for conversation.
        
        :param system_prompt: System prompt text
        :param context: Context text
        :param tools: Tool definitions
        :param response_reserve: Response reserve (default: 10% of limit)
        :return: Available tokens for conversation
        """
        model_limit = self.get_model_limit()
        
        if response_reserve is None:
            response_reserve = int(model_limit * self.DEFAULT_RESPONSE_RESERVE_PERCENT / 100)
        
        system_tokens = self.count_tokens(system_prompt)
        context_tokens = self.count_tokens(context)
        tools_tokens = self.count_tools_tokens(tools) if tools else 0
        
        available = model_limit - system_tokens - context_tokens - tools_tokens - response_reserve
        
        return max(0, available)
    
    def should_summarize(
        self,
        messages: List[Dict[str, Any]],
        threshold_percent: float = 70.0
    ) -> bool:
        """
        Check if conversation should be summarized.
        
        Triggers summarization when conversation exceeds threshold of budget.
        
        :param messages: Current conversation messages
        :param threshold_percent: Trigger threshold (default: 70%)
        :return: True if summarization recommended
        """
        model_limit = self.get_model_limit()
        conversation_tokens = self.count_messages_tokens(messages)
        
        # Calculate what percentage of model limit is used by conversation
        # (leaving room for system, context, and response)
        max_conversation = int(model_limit * 0.6)  # Max 60% for conversation
        
        usage_percent = (conversation_tokens / max_conversation) * 100
        
        return usage_percent >= threshold_percent
    
    def get_summarization_split(
        self,
        messages: List[Dict[str, Any]],
        keep_recent_percent: float = 50.0
    ) -> tuple:
        """
        Determine which messages to summarize and which to keep.
        
        :param messages: All conversation messages
        :param keep_recent_percent: Percentage of recent messages to keep
        :return: Tuple of (messages_to_summarize, messages_to_keep)
        """
        if not messages:
            return [], []
        
        # Calculate split point
        keep_count = max(2, int(len(messages) * keep_recent_percent / 100))
        
        # Find a good split point (after a complete exchange)
        split_index = len(messages) - keep_count
        
        # Adjust to not split in the middle of a tool exchange
        while split_index > 0:
            msg = messages[split_index]
            # Don't split after a tool result or in the middle of tool calls
            if msg.get("role") == "tool" or msg.get("role") == "user" and isinstance(msg.get("content"), list):
                split_index += 1
            else:
                break
        
        if split_index <= 0:
            return [], messages
        
        return messages[:split_index], messages[split_index:]
    
    def truncate_to_budget(
        self,
        messages: List[Dict[str, Any]],
        max_tokens: int
    ) -> List[Dict[str, Any]]:
        """
        Truncate messages to fit within token budget.
        
        Keeps most recent messages, removing oldest first.
        
        :param messages: Messages to potentially truncate
        :param max_tokens: Maximum tokens allowed
        :return: Truncated message list
        """
        if not messages:
            return []
        
        total_tokens = self.count_messages_tokens(messages)
        
        if total_tokens <= max_tokens:
            return messages
        
        # Remove oldest messages until we fit
        truncated = list(messages)
        
        while truncated and self.count_messages_tokens(truncated) > max_tokens:
            # Try to remove from the start, but keep at least the last exchange
            if len(truncated) > 2:
                truncated.pop(0)
            else:
                break
        
        log.info(f"Truncated conversation from {len(messages)} to {len(truncated)} messages")
        return truncated
    
    def set_model(self, model: str):
        """
        Update the model for this token manager.
        
        :param model: New model name
        """
        self._model = model
        if TIKTOKEN_AVAILABLE and self._provider == Provider.OPENAI:
            self._init_tiktoken_encoder()
    
    def set_provider(self, provider: Provider):
        """
        Update the provider for this token manager.
        
        :param provider: New provider
        """
        self._provider = provider
        if TIKTOKEN_AVAILABLE and provider == Provider.OPENAI:
            self._init_tiktoken_encoder()
        else:
            self._encoding = None
