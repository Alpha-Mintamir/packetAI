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
LLM Client supporting both OpenAI and Anthropic APIs
Uses synchronous requests library for thread safety with Qt
Includes automatic retry with exponential backoff for rate limits

Enhanced with:
- Token counting and budget management via TokenManager
- Conversation persistence and summarization via MemoryManager
- Automatic context window management
"""

import json
import logging
import time
import requests
from typing import List, Dict, Any, Optional, TYPE_CHECKING

from ..qt import QtCore
from .token_manager import TokenManager, Provider as TokenProvider, TokenBudget

# Avoid circular imports
if TYPE_CHECKING:
    from .memory_manager import MemoryManager

log = logging.getLogger(__name__)

# Retry configuration
MAX_RETRIES = 3
INITIAL_BACKOFF_SECONDS = 5
MAX_BACKOFF_SECONDS = 60


class LLMProvider:
    """LLM Provider constants (using class instead of Enum for easier comparison)"""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"


class LLMClient(QtCore.QObject):
    """
    Synchronous LLM client supporting OpenAI and Anthropic APIs with Qt signal integration.
    Uses requests library for thread-safe HTTP calls.
    
    Enhanced with:
    - Token counting and budget management
    - Memory manager integration for persistence and summarization
    - Automatic context window management
    """
    
    # Signals for UI updates (thread-safe with QueuedConnection)
    response_chunk = QtCore.Signal(str)          # Streaming text chunks
    tool_call_received = QtCore.Signal(dict)     # Tool call from LLM
    response_complete = QtCore.Signal()          # Response finished
    error_occurred = QtCore.Signal(str)          # Error message
    status_update = QtCore.Signal(str)           # Status messages (e.g., "Waiting for rate limit...")
    context_warning = QtCore.Signal(int, int)    # (used_tokens, max_tokens) - approaching limit
    
    # Default models
    OPENAI_DEFAULT_MODEL = "gpt-4o"
    ANTHROPIC_DEFAULT_MODEL = "claude-sonnet-4-20250514"
    
    # Context warning threshold (percentage of max tokens)
    CONTEXT_WARNING_THRESHOLD = 70
    
    def __init__(
        self,
        api_key: str,
        provider: str = None,
        model: str = None,
        memory_manager: "MemoryManager" = None
    ):
        """
        Initialize the LLM client.
        
        :param api_key: API key for the provider
        :param provider: Provider string (auto-detected from key if not specified)
        :param model: Model name (uses default if not specified)
        :param memory_manager: Optional MemoryManager for persistence/summarization
        """
        super().__init__()
        
        self._api_key = api_key
        
        # Auto-detect provider from API key format
        if provider is None:
            if api_key.startswith("sk-ant-"):
                provider = LLMProvider.ANTHROPIC
            else:
                provider = LLMProvider.OPENAI
        
        self._provider = provider
        
        # Set model based on provider
        if model:
            self._model = model
        elif provider == LLMProvider.OPENAI:
            self._model = self.OPENAI_DEFAULT_MODEL
        else:
            self._model = self.ANTHROPIC_DEFAULT_MODEL
        
        # Provider-specific configuration
        if provider == LLMProvider.OPENAI:
            self._api_url = "https://api.openai.com/v1/chat/completions"
        else:
            self._api_url = "https://api.anthropic.com/v1/messages"
            self._api_version = "2023-06-01"
        
        # Initialize token manager
        token_provider = TokenProvider.OPENAI if provider == LLMProvider.OPENAI else TokenProvider.ANTHROPIC
        self._token_manager = TokenManager(token_provider, self._model)
        
        # Memory manager (optional)
        self._memory_manager = memory_manager
        
        # Conversation storage (used if no memory manager)
        self._conversation: List[Dict] = []
        
        # Wire up token counter if memory manager provided
        if self._memory_manager:
            self._memory_manager.set_token_counter(self._token_manager.count_tokens)
        
        log.info(f"LLM client initialized with {provider} provider, model: {self._model}")
    
    def add_user_message(self, content: str):
        """Add a user message to the conversation history"""
        self._conversation.append({
            "role": "user",
            "content": content
        })
    
    def add_assistant_message(self, content):
        """Add an assistant message to the conversation history"""
        if self._provider == LLMProvider.OPENAI:
            if isinstance(content, str):
                self._conversation.append({
                    "role": "assistant",
                    "content": content
                })
            elif isinstance(content, dict):
                self._conversation.append({
                    "role": "assistant",
                    **content
                })
            else:
                self._conversation.append({
                    "role": "assistant",
                    "content": content
                })
        else:
            # Anthropic format
            self._conversation.append({
                "role": "assistant",
                "content": content if isinstance(content, list) else [{"type": "text", "text": content}]
            })
    
    def add_tool_result(self, tool_call_id: str, result: Any):
        """Add a tool result to the conversation"""
        result_str = json.dumps(result) if not isinstance(result, str) else result
        
        if self._provider == LLMProvider.OPENAI:
            self._conversation.append({
                "role": "tool",
                "tool_call_id": tool_call_id,
                "content": result_str
            })
        else:
            # Anthropic format
            self._conversation.append({
                "role": "user",
                "content": [{
                    "type": "tool_result",
                    "tool_use_id": tool_call_id,
                    "content": result_str
                }]
            })
    
    def _convert_tools_for_openai(self, tools: List[Dict]) -> List[Dict]:
        """Convert Anthropic-style tool definitions to OpenAI format"""
        openai_tools = []
        for tool in tools:
            openai_tool = {
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool.get("description", ""),
                    "parameters": tool.get("input_schema", {})
                }
            }
            openai_tools.append(openai_tool)
        return openai_tools
    
    def send_message(self, message: Optional[str], tools: List[Dict], system: str):
        """
        Send message to LLM (synchronous, call from thread)
        
        :param message: User message (None for continuation after tool)
        :param tools: List of tool definitions
        :param system: System prompt
        """
        if self._provider == LLMProvider.OPENAI:
            self._send_openai_message(message, tools, system)
        else:
            self._send_anthropic_message(message, tools, system)
    
    def _send_openai_message(self, message: Optional[str], tools: List[Dict], system: str):
        """Send message using OpenAI API (synchronous with streaming and retry)"""
        # Add user message if provided (only once, before retries)
        if message:
            self.add_user_message(message)
        
        # Build messages with system prompt
        messages = [{"role": "system", "content": system}] + self._conversation
        
        # Prepare request payload
        payload = {
            "model": self._model,
            "messages": messages,
            "stream": True
        }
        
        # Add tools if provided
        if tools:
            payload["tools"] = self._convert_tools_for_openai(tools)
            payload["tool_choice"] = "auto"
        
        # Retry loop with exponential backoff
        last_error = None
        for attempt in range(MAX_RETRIES + 1):
            try:
                # Make streaming request
                response = requests.post(
                    self._api_url,
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json"
                    },
                    json=payload,
                    stream=True,
                    timeout=120
                )
                
                # Check for rate limit (429) or server errors (5xx)
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt < MAX_RETRIES:
                        wait_time = self._calculate_backoff(attempt, response)
                        self._wait_with_countdown(wait_time, attempt + 1, response.status_code)
                        continue
                    else:
                        response.raise_for_status()
                
                response.raise_for_status()
                
                # Success - process the response
                self._process_openai_stream(response)
                return
                
            except requests.exceptions.HTTPError as e:
                last_error = e
                if e.response.status_code == 429 or e.response.status_code >= 500:
                    if attempt < MAX_RETRIES:
                        wait_time = self._calculate_backoff(attempt, e.response)
                        self._wait_with_countdown(wait_time, attempt + 1, e.response.status_code)
                        continue
                # Non-retryable error
                error_msg = f"HTTP error: {e.response.status_code}"
                self.error_occurred.emit(error_msg)
                return
                
            except requests.exceptions.Timeout:
                last_error = "timeout"
                if attempt < MAX_RETRIES:
                    wait_time = INITIAL_BACKOFF_SECONDS * (2 ** attempt)
                    self._wait_with_countdown(wait_time, attempt + 1, "timeout")
                    continue
                self.error_occurred.emit("Request timed out after multiple retries")
                return
                
            except Exception as e:
                error_msg = f"Error communicating with OpenAI API: {str(e)}"
                self.error_occurred.emit(error_msg)
                return
        
        # All retries exhausted
        self.error_occurred.emit(f"Failed after {MAX_RETRIES + 1} attempts. Last error: {last_error}")
    
    def _calculate_backoff(self, attempt: int, response) -> int:
        """Calculate wait time, respecting Retry-After header if present"""
        # Check for Retry-After header
        if hasattr(response, 'headers'):
            retry_after = response.headers.get('Retry-After')
            if retry_after:
                try:
                    return min(int(retry_after), MAX_BACKOFF_SECONDS)
                except ValueError:
                    pass
        
        # Exponential backoff: 5, 10, 20, 40... seconds
        wait_time = INITIAL_BACKOFF_SECONDS * (2 ** attempt)
        return min(wait_time, MAX_BACKOFF_SECONDS)
    
    def _wait_with_countdown(self, total_seconds: int, attempt: int, error_code):
        """Wait with countdown, emitting status updates for good UX"""
        friendly_messages = [
            "Taking a quick breather",
            "Catching my breath",
            "Just a moment",
            "Almost ready to continue",
            "Preparing to retry"
        ]
        
        if error_code == 429:
            reason = "Rate limit reached"
        elif error_code == "timeout":
            reason = "Request timed out"
        elif isinstance(error_code, int) and error_code >= 500:
            reason = "Server temporarily unavailable"
        else:
            reason = "Temporary issue"
        
        log.info(f"{reason}. Waiting {total_seconds}s before retry {attempt}/{MAX_RETRIES}")
        
        # Countdown with friendly messages
        remaining = total_seconds
        while remaining > 0:
            if remaining > 30:
                msg = f"⏳ {reason}. Retrying in {remaining}s... (attempt {attempt}/{MAX_RETRIES})"
            elif remaining > 10:
                msg = f"⏳ {friendly_messages[0]}... {remaining}s remaining"
            elif remaining > 5:
                msg = f"⏳ {friendly_messages[1]}... {remaining}s"
            else:
                msg = f"⏳ {friendly_messages[3]}... {remaining}s"
            
            self.status_update.emit(msg)
            
            # Sleep in 1-second increments for responsive countdown
            time.sleep(1)
            remaining -= 1
        
        self.status_update.emit(f"🔄 Retrying... (attempt {attempt}/{MAX_RETRIES})")
    
    def _process_openai_stream(self, response):
        """Process the OpenAI streaming response"""
        try:
            
            # Parse streaming response
            current_text = ""
            tool_calls = []
            current_tool_call = None
            
            for line in response.iter_lines():
                if not line:
                    continue
                
                line_str = line.decode('utf-8')
                if not line_str.startswith("data: "):
                    continue
                
                data_str = line_str[6:]
                
                if data_str == "[DONE]":
                    break
                
                try:
                    data = json.loads(data_str)
                    delta = data.get("choices", [{}])[0].get("delta", {})
                    
                    # Handle text content
                    if "content" in delta and delta["content"]:
                        chunk = delta["content"]
                        current_text += chunk
                        self.response_chunk.emit(chunk)
                    
                    # Handle tool calls
                    if "tool_calls" in delta:
                        for tc in delta["tool_calls"]:
                            idx = tc.get("index", 0)
                            
                            # Start new tool call
                            if "id" in tc:
                                current_tool_call = {
                                    "id": tc["id"],
                                    "name": tc.get("function", {}).get("name", ""),
                                    "arguments": ""
                                }
                                while len(tool_calls) <= idx:
                                    tool_calls.append(None)
                                tool_calls[idx] = current_tool_call
                            
                            # Append arguments
                            if "function" in tc and "arguments" in tc["function"]:
                                if tool_calls[idx]:
                                    tool_calls[idx]["arguments"] += tc["function"]["arguments"]
                
                except json.JSONDecodeError:
                    continue
            
            # Process completed tool calls
            for tc in tool_calls:
                if tc:
                    try:
                        tool_input = json.loads(tc["arguments"]) if tc["arguments"] else {}
                    except json.JSONDecodeError:
                        tool_input = {}
                    
                    tool_call = {
                        "id": tc["id"],
                        "name": tc["name"],
                        "input": tool_input
                    }
                    self.tool_call_received.emit(tool_call)
            
            # Add assistant message to conversation
            if current_text or tool_calls:
                if tool_calls:
                    openai_tool_calls = []
                    for tc in tool_calls:
                        if tc:
                            openai_tool_calls.append({
                                "id": tc["id"],
                                "type": "function",
                                "function": {
                                    "name": tc["name"],
                                    "arguments": tc["arguments"]
                                }
                            })
                    self.add_assistant_message({
                        "content": current_text if current_text else None,
                        "tool_calls": openai_tool_calls
                    })
                else:
                    self.add_assistant_message(current_text)
            
            self.response_complete.emit()
        
        except Exception as e:
            error_msg = f"Error processing OpenAI response: {str(e)}"
            log.error(error_msg)
            self.error_occurred.emit(error_msg)
    
    def _send_anthropic_message(self, message: Optional[str], tools: List[Dict], system: str):
        """Send message using Anthropic API (synchronous with streaming and retry)"""
        # Add user message if provided (only once, before retries)
        if message:
            self.add_user_message(message)
        
        # Prepare request payload
        payload = {
            "model": self._model,
            "max_tokens": 4096,
            "system": system,
            "messages": self._conversation,
            "stream": True
        }
        
        # Add tools if provided
        if tools:
            payload["tools"] = tools
        
        # Retry loop with exponential backoff
        last_error = None
        for attempt in range(MAX_RETRIES + 1):
            try:
                # Make streaming request
                response = requests.post(
                    self._api_url,
                    headers={
                        "x-api-key": self._api_key,
                        "anthropic-version": self._api_version,
                        "Content-Type": "application/json"
                    },
                    json=payload,
                    stream=True,
                    timeout=120
                )
                
                # Check for rate limit (429) or server errors (5xx)
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt < MAX_RETRIES:
                        wait_time = self._calculate_backoff(attempt, response)
                        self._wait_with_countdown(wait_time, attempt + 1, response.status_code)
                        continue
                    else:
                        response.raise_for_status()
                
                response.raise_for_status()
                
                # Success - process the response
                self._process_anthropic_stream(response)
                return
                
            except requests.exceptions.HTTPError as e:
                last_error = e
                if e.response.status_code == 429 or e.response.status_code >= 500:
                    if attempt < MAX_RETRIES:
                        wait_time = self._calculate_backoff(attempt, e.response)
                        self._wait_with_countdown(wait_time, attempt + 1, e.response.status_code)
                        continue
                # Non-retryable error
                error_msg = f"HTTP error: {e.response.status_code}"
                self.error_occurred.emit(error_msg)
                return
                
            except requests.exceptions.Timeout:
                last_error = "timeout"
                if attempt < MAX_RETRIES:
                    wait_time = INITIAL_BACKOFF_SECONDS * (2 ** attempt)
                    self._wait_with_countdown(wait_time, attempt + 1, "timeout")
                    continue
                self.error_occurred.emit("Request timed out after multiple retries")
                return
                
            except Exception as e:
                error_msg = f"Error communicating with Anthropic API: {str(e)}"
                self.error_occurred.emit(error_msg)
                return
        
        # All retries exhausted
        self.error_occurred.emit(f"Failed after {MAX_RETRIES + 1} attempts. Last error: {last_error}")
    
    def _process_anthropic_stream(self, response):
        """Process the Anthropic streaming response"""
        try:
            current_text = ""
            assistant_content = []
            
            for line in response.iter_lines():
                if not line:
                    continue
                
                line_str = line.decode('utf-8')
                if not line_str.startswith("data: "):
                    continue
                
                data_str = line_str[6:]
                
                try:
                    data = json.loads(data_str)
                    event_type = data.get("type")
                    
                    if event_type == "content_block_delta":
                        delta = data.get("delta", {})
                        if delta.get("type") == "text_delta":
                            chunk = delta.get("text", "")
                            current_text += chunk
                            self.response_chunk.emit(chunk)
                    
                    elif event_type == "content_block_start":
                        block = data.get("content_block", {})
                        if block.get("type") == "tool_use":
                            tool_call = {
                                "id": block.get("id"),
                                "name": block.get("name"),
                                "input": block.get("input", {})
                            }
                            assistant_content.append(block)
                            self.tool_call_received.emit(tool_call)
                
                except json.JSONDecodeError:
                    continue
            
            # Add assistant message to conversation
            if current_text or assistant_content:
                if not assistant_content and current_text:
                    assistant_content = [{"type": "text", "text": current_text}]
                self.add_assistant_message(assistant_content)
            
            self.response_complete.emit()
        
        except Exception as e:
            error_msg = f"Error processing Anthropic response: {str(e)}"
            log.error(error_msg)
            self.error_occurred.emit(error_msg)
    
    def clear_conversation(self):
        """Clear conversation history"""
        self._conversation = []
        if self._memory_manager:
            self._memory_manager.clear_conversation()
    
    def get_conversation(self) -> List[Dict]:
        """Get current conversation history"""
        return self._conversation.copy()
    
    @property
    def provider(self) -> str:
        """Get current provider"""
        return self._provider
    
    @property
    def model(self) -> str:
        """Get current model"""
        return self._model
    
    @property
    def token_manager(self) -> TokenManager:
        """Get the token manager instance"""
        return self._token_manager
    
    @property
    def memory_manager(self) -> Optional["MemoryManager"]:
        """Get the memory manager instance"""
        return self._memory_manager
    
    def set_memory_manager(self, manager: "MemoryManager"):
        """
        Set or replace the memory manager.
        
        :param manager: MemoryManager instance
        """
        self._memory_manager = manager
        if manager:
            manager.set_token_counter(self._token_manager.count_tokens)
    
    # ========== Token Management Methods ==========
    
    def count_tokens(self, text: str) -> int:
        """
        Count tokens in text using the appropriate tokenizer.
        
        :param text: Text to count tokens for
        :return: Token count
        """
        return self._token_manager.count_tokens(text)
    
    def get_model_limit(self) -> int:
        """
        Get the context window limit for the current model.
        
        :return: Maximum tokens
        """
        return self._token_manager.get_model_limit()
    
    def calculate_budget(
        self,
        system_prompt: str,
        context: str,
        tools: List[Dict] = None,
        response_reserve: int = None
    ) -> TokenBudget:
        """
        Calculate token budget for a request.
        
        :param system_prompt: System prompt text
        :param context: Context text
        :param tools: Tool definitions
        :param response_reserve: Response reserve (default: 10% of limit)
        :return: TokenBudget with allocation details
        """
        return self._token_manager.calculate_budget(
            system_prompt=system_prompt,
            context=context,
            messages=self._conversation,
            tools=tools,
            response_reserve=response_reserve
        )
    
    def get_conversation_tokens(self) -> int:
        """
        Get token count for current conversation.
        
        :return: Token count
        """
        return self._token_manager.count_messages_tokens(self._conversation)
    
    def should_summarize(self, threshold_percent: float = 70.0) -> bool:
        """
        Check if conversation should be summarized.
        
        :param threshold_percent: Trigger threshold
        :return: True if summarization recommended
        """
        return self._token_manager.should_summarize(
            self._conversation,
            threshold_percent
        )
    
    def get_prepared_messages(
        self,
        system_prompt: str,
        max_tokens: Optional[int] = None
    ) -> List[Dict]:
        """
        Get token-managed conversation for API call.
        
        If a memory manager is configured, uses its summarization.
        Otherwise, truncates messages to fit.
        
        :param system_prompt: System prompt (to account for its tokens)
        :param max_tokens: Maximum tokens for conversation (auto-calculated if None)
        :return: List of messages ready for API
        """
        if max_tokens is None:
            # Calculate available tokens
            model_limit = self._token_manager.get_model_limit()
            system_tokens = self._token_manager.count_tokens(system_prompt)
            response_reserve = int(model_limit * 0.1)  # 10% for response
            max_tokens = model_limit - system_tokens - response_reserve
        
        if self._memory_manager:
            # Use memory manager's token-aware retrieval
            return self._memory_manager.get_conversation_for_llm(max_tokens)
        else:
            # Simple truncation
            return self._token_manager.truncate_to_budget(
                self._conversation,
                max_tokens
            )
    
    def maybe_auto_summarize(self) -> bool:
        """
        Check and perform auto-summarization if needed.
        
        Only works if memory manager is configured.
        
        :return: True if summarization was performed
        """
        if not self._memory_manager:
            return False
        
        if self.should_summarize():
            log.info("Auto-summarizing conversation due to token threshold")
            self._memory_manager.summarize_old_turns()
            # Emit warning signal
            used = self.get_conversation_tokens()
            limit = self.get_model_limit()
            self.context_warning.emit(used, limit)
            return True
        
        return False
    
    def get_context_stats(self) -> Dict[str, Any]:
        """
        Get current context usage statistics.
        
        :return: Dictionary with token usage stats
        """
        model_limit = self.get_model_limit()
        conversation_tokens = self.get_conversation_tokens()
        
        return {
            "model": self._model,
            "model_limit": model_limit,
            "conversation_tokens": conversation_tokens,
            "conversation_messages": len(self._conversation),
            "utilization_percent": (conversation_tokens / model_limit) * 100,
            "has_memory_manager": self._memory_manager is not None
        }
    
    def save_session(self):
        """Save current session to persistent storage (if memory manager configured)"""
        if self._memory_manager:
            self._memory_manager.save_session()
    
    def load_session(self, session_id: Optional[str] = None) -> bool:
        """
        Load a previous session (if memory manager configured).
        
        :param session_id: Session to load (most recent if None)
        :return: True if session was loaded
        """
        if self._memory_manager:
            return self._memory_manager.load_session(session_id)
        return False
