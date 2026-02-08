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
Network AI Agent - ReAct loop implementation

Uses QThread for safe Qt integration with background LLM calls.
All signals use QueuedConnection for thread-safe UI updates.

Enhanced with:
- Memory manager for conversation persistence and summarization
- Token-aware context building
- Project-level memory and session management
"""

import logging
import os
import sys
from typing import Optional, Dict, Any

from ..qt import QtCore
from .llm_client import LLMClient
from .executor import ToolExecutor
from .context import ContextEngine, DetailLevel
from .memory_manager import MemoryManager
from .tools import ALL_TOOLS
from .prompts.system import build_system_prompt

log = logging.getLogger(__name__)


class LLMWorker(QtCore.QObject):
    """
    Worker object that runs LLM operations in a QThread.
    
    This is the proper Qt way to do background work - create a worker
    that lives in a QThread and communicates via signals/slots.
    """
    
    # Signals to communicate with main thread
    finished = QtCore.Signal()
    error = QtCore.Signal(str)
    
    def __init__(self, llm_client: LLMClient):
        super().__init__()
        self._llm = llm_client
        self._message = None
        self._tools = None
        self._system_prompt = None
    
    def setup(self, message: Optional[str], tools: list, system_prompt: str):
        """Set up parameters for the next LLM call"""
        self._message = message
        self._tools = tools
        self._system_prompt = system_prompt
    
    def run(self):
        """Execute the LLM call - called in the worker thread"""
        try:
            self._llm.send_message(self._message, self._tools, self._system_prompt)
        except Exception as e:
            # Emit error signal instead of logging (thread-safe)
            self.error.emit(f"LLM call failed: {str(e)}")
        finally:
            self.finished.emit()


class NetworkAgent(QtCore.QObject):
    """
    Main AI agent implementing ReAct pattern: Reason → Act → Observe → Repeat
    
    Uses QThread for proper Qt integration with background LLM operations.
    All signal connections use QueuedConnection for thread-safe UI updates.
    
    Enhanced with:
    - Memory manager for conversation persistence and summarization
    - Token-aware context building
    - Project-level memory
    """
    
    # Signals for UI updates (will be connected with QueuedConnection)
    thinking = QtCore.Signal(str)             # AI reasoning/thinking text
    response_chunk = QtCore.Signal(str)       # Streaming response text
    tool_executing = QtCore.Signal(str, str)  # (tool_name, tool_params_str)
    tool_result = QtCore.Signal(str, str)     # (tool_name, result_str)
    response_complete = QtCore.Signal()       # Agent finished processing
    error = QtCore.Signal(str)                # Error message
    status = QtCore.Signal(str)               # Status message
    context_warning = QtCore.Signal(int, int) # (used_tokens, max_tokens)
    
    # Approval workflow signals (Cursor-style command approval)
    approval_required = QtCore.Signal(dict)   # Approval data dict for UI to show widget
    approval_mode_changed = QtCore.Signal(str)  # New mode string
    
    # Internal signal for triggering continuation on main thread
    _continue_requested = QtCore.Signal()
    
    def __init__(self, main_window, api_key: str, provider: str = None):
        """
        Initialize the network AI agent.
        
        :param main_window: Reference to MainWindow
        :param api_key: API key (OpenAI or Anthropic)
        :param provider: 'openai' or 'anthropic' (auto-detected if None)
        """
        super().__init__()
        
        self._main_window = main_window
        self._api_key = api_key
        self._is_processing = False
        
        # Get project ID if available
        project_id = self._get_project_id()
        
        # Initialize memory manager for persistence and summarization
        self._memory = MemoryManager(
            project_id=project_id,
            storage_path=self._get_storage_path()
        )
        
        # Initialize LLM client with memory manager
        self._llm = LLMClient(api_key, memory_manager=self._memory)
        
        # Initialize other components
        self._executor = ToolExecutor(main_window)
        self._context = ContextEngine(
            token_counter=self._llm.count_tokens
        )
        self._tools = ALL_TOOLS
        
        # Set up worker thread for LLM operations
        self._worker_thread = None
        self._worker = None
        
        # Connect LLM signals with QueuedConnection for thread safety
        # This ensures signals from background thread are processed on main thread
        self._llm.response_chunk.connect(
            self._on_response_chunk, 
            QtCore.Qt.ConnectionType.QueuedConnection
        )
        self._llm.tool_call_received.connect(
            self._on_tool_call, 
            QtCore.Qt.ConnectionType.QueuedConnection
        )
        self._llm.response_complete.connect(
            self._on_llm_complete, 
            QtCore.Qt.ConnectionType.QueuedConnection
        )
        self._llm.error_occurred.connect(
            self._on_llm_error, 
            QtCore.Qt.ConnectionType.QueuedConnection
        )
        self._llm.status_update.connect(
            self._on_llm_status, 
            QtCore.Qt.ConnectionType.QueuedConnection
        )
        self._llm.context_warning.connect(
            self._on_context_warning,
            QtCore.Qt.ConnectionType.QueuedConnection
        )
        
        # Connect executor signals (these run on main thread, so no QueuedConnection needed)
        self._executor.tool_started.connect(self._on_tool_started)
        self._executor.tool_completed.connect(self._on_tool_completed)
        self._executor.tool_failed.connect(self._on_tool_failed)
        
        # Connect internal continuation signal
        self._continue_requested.connect(
            self._do_continue_after_tool, 
            QtCore.Qt.ConnectionType.QueuedConnection
        )
        
        # Track tool execution
        self._pending_tool_calls = []
        self._completed_tool_calls = 0
        self._current_tool_call = None
        self._tool_was_called = False  # Track if tool was called in current response
        self._llm_response_complete = False  # Track if LLM has finished streaming
        
        # Approval workflow tracking
        self._awaiting_approval = {}  # tool_id -> tool_call dict
        self._approval_manager = self._executor.get_approval_manager()
        
        # Connect approval manager signals
        self._approval_manager.approval_completed.connect(self._on_approval_decision)
        self._approval_manager.approval_mode_changed.connect(self._on_approval_mode_changed)
        
        log.info(f"NetworkAgent initialized with memory manager (project: {project_id})")
    
    def _get_project_id(self) -> Optional[str]:
        """Get current project ID from topology"""
        try:
            from ..topology import Topology
            topology = Topology.instance()
            project = topology.project()
            if project:
                return project.id() if hasattr(project, 'id') else project.name()
        except Exception as e:
            log.debug(f"Could not get project ID: {e}")
        return None
    
    def _get_storage_path(self) -> Optional[str]:
        """Get storage path for memory database"""
        # Use GNS3's data directory if available
        try:
            from ..local_config import LocalConfig
            config = LocalConfig.instance()
            config_dir = config.configDirectory()
            if config_dir:
                return os.path.join(config_dir, "ai_memory")
        except Exception as e:
            log.debug(f"Could not get config directory: {e}")
        return None  # Use default path
    
    def _on_context_warning(self, used_tokens: int, max_tokens: int):
        """Handle context window warning from LLM client"""
        self.context_warning.emit(used_tokens, max_tokens)
        percent = (used_tokens / max_tokens) * 100
        self.status.emit(f"Context usage: {percent:.0f}% ({used_tokens}/{max_tokens} tokens)")
    
    def is_processing(self) -> bool:
        """Check if agent is currently processing a message"""
        return self._is_processing
    
    def process_message(self, user_message: str):
        """
        Main entry point for processing user messages.
        
        Uses token-aware context building to stay within budget.
        
        :param user_message: Message from the user
        """
        if self._is_processing:
            self.error.emit("Agent is already processing a message")
            return
        
        self._is_processing = True
        self._tool_was_called = False  # Reset for new message
        self._pending_tool_calls = []  # Clear any pending tools
        self._completed_tool_calls = 0  # Reset completed count
        self._llm_response_complete = False  # Reset LLM complete flag
        self.status.emit("Processing...")
        
        # Check if auto-summarization is needed
        self._llm.maybe_auto_summarize()
        
        # Calculate context budget based on available tokens
        context_budget = self._llm.token_manager.get_context_budget(
            system_prompt="",  # Will be added later
            tools=self._tools
        )
        
        # Build context-aware system prompt within token budget
        context = self._context.get_context_within_budget(
            max_tokens=context_budget,
            include_templates=True,
            include_semantic=True
        )
        system_prompt = build_system_prompt(context)
        
        log.info(f"Processing user message: {user_message} (context budget: {context_budget} tokens)")
        
        # Run LLM call using QThread for proper Qt integration
        self._run_llm_in_thread(user_message, self._tools, system_prompt)
    
    def _run_llm_in_thread(self, message: Optional[str], tools: list, system_prompt: str):
        """
        Run LLM call in a QThread for proper Qt integration.
        
        Using QThread with worker objects is the recommended Qt pattern for
        background work that needs to communicate with the UI.
        """
        # Clean up any previous thread
        if self._worker_thread is not None and self._worker_thread.isRunning():
            self._worker_thread.quit()
            self._worker_thread.wait(1000)
        
        # Create new thread and worker
        self._worker_thread = QtCore.QThread()
        self._worker = LLMWorker(self._llm)
        
        # Move worker to thread
        self._worker.moveToThread(self._worker_thread)
        
        # Set up the call parameters
        self._worker.setup(message, tools, system_prompt)
        
        # Connect thread started to worker run
        self._worker_thread.started.connect(self._worker.run)
        
        # Connect worker signals (with QueuedConnection since worker is in different thread)
        self._worker.error.connect(
            self._on_worker_error, 
            QtCore.Qt.ConnectionType.QueuedConnection
        )
        self._worker.finished.connect(
            self._on_worker_finished, 
            QtCore.Qt.ConnectionType.QueuedConnection
        )
        
        # Start the thread
        self._worker_thread.start()
    
    def _on_worker_finished(self):
        """Handle worker thread completion"""
        # Clean up thread
        if self._worker_thread is not None:
            self._worker_thread.quit()
            # Don't wait here - it will be cleaned up on next call
    
    def _on_worker_error(self, error_msg: str):
        """Handle worker thread error"""
        self.error.emit(error_msg)
        self._is_processing = False
        self.response_complete.emit()
    
    def _do_continue_after_tool(self):
        """
        Continue the agent loop after all tools have been executed.
        This is called on the main thread via signal.
        """
        log.info("Continuing conversation after tool execution...")
        
        # Reset tracking for next round of tool calls
        self._llm_response_complete = False
        
        # Invalidate context cache since topology may have changed
        self._context.invalidate_cache()
        
        # Check if auto-summarization is needed
        self._llm.maybe_auto_summarize()
        
        # Calculate context budget
        context_budget = self._llm.token_manager.get_context_budget(
            system_prompt="",
            tools=self._tools
        )
        
        # Build fresh context within token budget (topology may have changed)
        context = self._context.get_context_within_budget(
            max_tokens=context_budget,
            include_templates=True,
            include_semantic=True
        )
        system_prompt = build_system_prompt(context)
        
        # Send to LLM with no new user message (just the tool result already in conversation)
        self._run_llm_in_thread(None, self._tools, system_prompt)
    
    def _on_response_chunk(self, chunk: str):
        """Handle streaming text from LLM - runs on main thread via QueuedConnection"""
        self.response_chunk.emit(chunk)
    
    def _on_tool_call(self, tool_call: dict):
        """
        Handle tool call from LLM - runs on main thread via QueuedConnection
        
        :param tool_call: Dict with {id, name, input}
        """
        tool_name = tool_call["name"]
        tool_params = tool_call["input"]
        tool_id = tool_call["id"]
        
        log.info(f"Tool call received: {tool_name} with params: {tool_params}")
        
        # Store for tracking - queue the tool call
        self._pending_tool_calls.append(tool_call)
        self._tool_was_called = True
        
        # Check if approval is required (Cursor-style workflow)
        if self._executor.check_approval_required(tool_id, tool_name, tool_params):
            log.info(f"Tool {tool_name} requires approval")
            
            # Queue for approval and wait for user decision
            approval_data = self._executor.queue_for_approval(tool_id, tool_name, tool_params)
            self._awaiting_approval[tool_id] = tool_call
            
            # Emit signal for UI to show approval widget
            self.approval_required.emit(approval_data)
            self.status.emit(f"Awaiting approval for: {tool_name}")
            
            # Don't execute yet - will be continued in _on_approval_decision
            return
        
        # No approval needed - execute directly
        self._execute_tool_call(tool_call)
    
    def _execute_tool_call(self, tool_call: dict):
        """
        Execute a tool call (after approval if needed).
        
        :param tool_call: Dict with {id, name, input}
        """
        tool_name = tool_call["name"]
        tool_params = tool_call["input"]
        tool_id = tool_call["id"]
        
        # Emit for UI
        params_str = str(tool_params)
        self.tool_executing.emit(tool_name, params_str)
        
        # Execute the tool (runs on main thread - uses QEventLoop internally for waiting)
        result = self._executor.execute(tool_name, tool_params, tool_id)
        
        # Add result to LLM conversation
        self._llm.add_tool_result(tool_id, result)
        
        # Emit result for UI
        result_str = str(result)
        self.tool_result.emit(tool_name, result_str)
        
        # Track completion
        self._completed_tool_calls += 1
        log.info(f"Tool {tool_name} completed ({self._completed_tool_calls}/{len(self._pending_tool_calls)})")
        
        # Check if all tools are done AND LLM has finished
        # This handles the race condition where _on_llm_complete fires before tools finish
        self._check_ready_to_continue()
    
    def _on_approval_decision(self, tool_id: str, decision: str):
        """
        Handle user's approval decision from UI.
        
        :param tool_id: Tool call ID
        :param decision: "accepted", "skipped", or "blocked"
        """
        tool_call = self._awaiting_approval.pop(tool_id, None)
        if not tool_call:
            log.warning(f"Approval decision for unknown tool: {tool_id}")
            return
        
        tool_name = tool_call["name"]
        log.info(f"Approval decision for {tool_name}: {decision}")
        
        if decision == "accepted":
            # Execute the tool
            self._execute_tool_call(tool_call)
        
        elif decision == "skipped":
            # Skip execution, return a skip result to LLM
            result = {
                "success": False,
                "skipped": True,
                "message": f"User skipped execution of {tool_name}"
            }
            self._llm.add_tool_result(tool_id, result)
            self.tool_result.emit(tool_name, str(result))
            
            # Track completion
            self._completed_tool_calls += 1
            log.info(f"Tool {tool_name} skipped ({self._completed_tool_calls}/{len(self._pending_tool_calls)})")
            self._check_ready_to_continue()
        
        elif decision == "blocked":
            # Block execution, return a blocked result to LLM
            result = {
                "success": False,
                "blocked": True,
                "message": f"User blocked execution of {tool_name}"
            }
            self._llm.add_tool_result(tool_id, result)
            self.tool_result.emit(tool_name, str(result))
            
            # Track completion
            self._completed_tool_calls += 1
            log.info(f"Tool {tool_name} blocked ({self._completed_tool_calls}/{len(self._pending_tool_calls)})")
            self._check_ready_to_continue()
        
        # Clean up from approval manager
        self._approval_manager.remove_pending(tool_id)
    
    def _on_approval_mode_changed(self, mode: str):
        """Handle approval mode change"""
        self.approval_mode_changed.emit(mode)
        self.status.emit(f"Approval mode: {mode}")
    
    def _on_tool_started(self, tool_name: str, params: dict):
        """Handle tool execution start"""
        self.status.emit(f"Executing: {tool_name}...")
    
    def _on_tool_completed(self, tool_name: str, result: dict):
        """Handle tool execution completion"""
        self.status.emit(f"Completed: {tool_name}")
    
    def _on_tool_failed(self, tool_name: str, error_msg: str):
        """Handle tool execution failure"""
        self.error.emit(f"Tool {tool_name} failed: {error_msg}")
    
    def _on_llm_complete(self):
        """
        Handle LLM response completion - runs on main thread via QueuedConnection
        
        If there are tool calls, they will be handled via _on_tool_call
        and the conversation will continue automatically.
        If no tool calls, the response is complete.
        """
        log.info(f"LLM streaming complete (tool_was_called={self._tool_was_called}, pending={len(self._pending_tool_calls)}, completed={self._completed_tool_calls})")
        
        # Mark LLM as finished streaming
        self._llm_response_complete = True
        
        if self._tool_was_called:
            # Tool(s) were called - check if we're ready to continue
            self._check_ready_to_continue()
        else:
            # No tool call - this is the final response
            log.info("LLM response complete (final)")
            self._is_processing = False
            self.response_complete.emit()
    
    def _check_ready_to_continue(self):
        """
        Check if we're ready to continue the conversation.
        
        We need BOTH conditions to be true:
        1. LLM has finished streaming (all tool_calls received)
        2. All tool calls have been executed and results added
        
        This prevents race conditions where we continue before all tools are done.
        """
        expected_tools = len(self._pending_tool_calls)
        completed_tools = self._completed_tool_calls
        
        log.info(f"Check ready to continue: llm_complete={self._llm_response_complete}, tools={completed_tools}/{expected_tools}")
        
        if self._llm_response_complete and completed_tools >= expected_tools and expected_tools > 0:
            # All conditions met - continue the conversation
            log.info(f"All {expected_tools} tool(s) completed, continuing conversation...")
            
            # Reset for next round
            self._tool_was_called = False
            self._pending_tool_calls = []
            self._completed_tool_calls = 0
            self._llm_response_complete = False
            
            # Request continuation via signal (will be processed on main thread)
            # Using a small delay to ensure UI updates complete first
            QtCore.QTimer.singleShot(100, self._continue_requested.emit)
    
    def _on_llm_error(self, error_msg: str):
        """Handle LLM error - runs on main thread via QueuedConnection"""
        self.error.emit(f"LLM error: {error_msg}")
        self._is_processing = False
        self.response_complete.emit()
    
    def _on_llm_status(self, status_msg: str):
        """Handle LLM status updates (e.g., rate limit countdown) - runs on main thread"""
        self.status.emit(status_msg)
    
    def stop_processing(self):
        """Stop current processing"""
        # Stop the worker thread if running
        if self._worker_thread is not None and self._worker_thread.isRunning():
            self._worker_thread.quit()
            self._worker_thread.wait(1000)
        
        self._is_processing = False
        self.status.emit("Stopped")
        self.response_complete.emit()
    
    def clear_conversation(self):
        """Clear conversation history"""
        self._llm.clear_conversation()
        self._context.invalidate_cache()
        self.status.emit("Conversation cleared")
    
    def get_conversation_history(self) -> list:
        """Get conversation history"""
        return self._llm.get_conversation()
    
    # ========== Session and Project Management ==========
    
    def save_session(self):
        """Save current session to persistent storage"""
        self._llm.save_session()
        self.status.emit("Session saved")
    
    def load_session(self, session_id: Optional[str] = None) -> bool:
        """
        Load a previous session.
        
        :param session_id: Session to load (most recent if None)
        :return: True if session was loaded
        """
        if self._llm.load_session(session_id):
            self.status.emit("Session loaded")
            return True
        return False
    
    def on_project_changed(self, project):
        """
        Handle project change event.
        
        Saves current session and loads memory for new project.
        
        :param project: New project object
        """
        # Save current session first
        self.save_session()
        
        # Get new project ID
        project_id = None
        if project:
            project_id = project.id() if hasattr(project, 'id') else project.name()
        
        # Update memory manager for new project
        self._memory.set_project(project_id)
        
        # Invalidate context cache
        self._context.invalidate_cache()
        
        self.status.emit(f"Switched to project: {project_id or 'None'}")
        log.info(f"Project changed to: {project_id}")
    
    def add_learning(self, learning: str):
        """
        Add a learning/preference to project memory.
        
        :param learning: Learning to remember (e.g., "User prefers OSPF")
        """
        self._memory.add_learning(learning)
    
    def get_learnings(self) -> list:
        """Get all learnings for current project"""
        return self._memory.get_learnings()
    
    def get_recent_sessions(self, limit: int = 10) -> list:
        """
        Get list of recent sessions for current project.
        
        :param limit: Maximum sessions to return
        :return: List of session metadata
        """
        return self._memory.get_recent_sessions(limit)
    
    def get_context_stats(self) -> Dict[str, Any]:
        """
        Get current context usage statistics.
        
        :return: Dictionary with token usage stats
        """
        return self._llm.get_context_stats()
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """
        Get memory manager statistics.
        
        :return: Dictionary with memory stats
        """
        return self._memory.get_stats()
    
    @property
    def memory_manager(self) -> MemoryManager:
        """Get the memory manager instance"""
        return self._memory
    
    @property
    def context_engine(self) -> ContextEngine:
        """Get the context engine instance"""
        return self._context
    
    # ========== Approval Workflow API (Cursor-style) ==========
    
    def set_approval_mode(self, mode: str):
        """
        Set the approval mode for command execution.
        
        :param mode: "auto" (no approval), "always" (always approve), or "dangerous" (only dangerous commands)
        """
        self._executor.set_approval_mode(mode)
    
    def is_approval_enabled(self) -> bool:
        """Check if approval workflow is enabled"""
        return self._executor.is_approval_enabled()
    
    def approve_tool(self, tool_id: str):
        """
        Approve a pending tool call.
        
        :param tool_id: Tool call ID to approve
        """
        self._approval_manager.approve(tool_id)
    
    def skip_tool(self, tool_id: str):
        """
        Skip a pending tool call.
        
        :param tool_id: Tool call ID to skip
        """
        self._approval_manager.skip(tool_id)
    
    def block_tool(self, tool_id: str, scope: str = "once"):
        """
        Block a pending tool call.
        
        :param tool_id: Tool call ID to block
        :param scope: "once", "device", or "type"
        """
        self._approval_manager.block(tool_id, scope)
    
    def allow_device(self, tool_id: str, device_name: str):
        """
        Allow all commands for a device and approve current tool.
        
        :param tool_id: Current tool call ID
        :param device_name: Device name to allow
        """
        self._approval_manager.allow_device(tool_id, device_name)
    
    def approve_all_pending(self):
        """Approve all pending tool calls"""
        self._approval_manager.approve_all()
    
    def skip_all_pending(self):
        """Skip all pending tool calls"""
        self._approval_manager.skip_all()
    
    def get_pending_approvals(self) -> list:
        """Get all pending approvals"""
        return [p.to_dict() for p in self._approval_manager.get_all_pending()]
    
    def get_approval_status(self) -> Dict[str, Any]:
        """Get approval workflow status"""
        return self._approval_manager.get_status()
    
    @property
    def approval_manager(self):
        """Get the approval manager instance"""
        return self._approval_manager
