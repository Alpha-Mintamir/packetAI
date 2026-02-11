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
Integration code to connect AI agent with GNS3 main window
Enhanced with modern UX features:
- Staged execution with preview
- Thinking panel display
- Context with @ mentions and selection
"""

import logging
import os

from ..qt import QtCore
from .agent import NetworkAgent
from .effects.node_glow import apply_glow_to_node
from .effects.link_animation import apply_animation_to_link
from .staged_executor import StagedExecutor
from .context import ContextEngine
from .widgets.ai_status import AIStatusManager, AIStatus

log = logging.getLogger(__name__)


class AIIntegration(QtCore.QObject):
    """
    Handles integration between AI agent and GNS3 UI
    Enhanced with streaming responses, tool panels, and visual effects
    Supports both OpenAI and Anthropic APIs
    """
    
    def __init__(self, main_window):
        """
        Initialize AI integration
        
        :param main_window: Reference to MainWindow
        """
        super().__init__()
        self._main_window = main_window
        self._agent = None
        self._api_key = None
        self._provider = None
        self._tool_panel_queue = []  # Queue of tool panels for matching with results
        self._streaming_bubble = None
        self._response_buffer = ""
        self._tool_count = 0
        self._tools_completed = 0
        self._thinking_panel = None
        self._staged_executor = None
        self._context_engine = None
        self._preview_mode = False
        self._created_nodes = []  # Track nodes created in current batch
        
        # Try to get API key from environment - check OpenAI first, then Anthropic
        self._api_key = os.environ.get("OPENAI_API_KEY")
        if self._api_key:
            self._provider = "openai"
            log.info("Using OpenAI API")
        else:
            self._api_key = os.environ.get("ANTHROPIC_API_KEY")
            if self._api_key:
                self._provider = "anthropic"
                log.info("Using Anthropic API")
        
        # Apply theme from GNS3 settings
        self._apply_theme()
        
        if self._api_key:
            self._initialize_agent()
            # Update AI status to ready
            AIStatusManager.instance().set_ready()
        else:
            log.warning("No API key found. Set OPENAI_API_KEY or ANTHROPIC_API_KEY.")
            self._show_api_key_warning()
            # Update AI status to offline
            AIStatusManager.instance().set_offline()
    
    def _apply_theme(self):
        """Apply GNS3 theme to chat widget"""
        try:
            # Import style to get current theme
            from ..style import Style
            
            # Determine theme from GNS3 settings
            # GNS3 has Charcoal, Classic, and Legacy themes
            # We'll map Charcoal to 'dark', others to 'light'
            current_style = Style.current_style()
            theme = "dark" if current_style and "charcoal" in current_style.lower() else "light"
            
            self._main_window.uiChatDockWidget.set_theme(theme)
            
            # Connect to style changes
            if hasattr(Style, 'style_changed_signal'):
                Style.style_changed_signal.connect(self._on_style_changed)
        
        except Exception as e:
            log.debug(f"Could not apply theme: {e}")
    
    def _on_style_changed(self):
        """Handle GNS3 style change"""
        self._apply_theme()
    
    def _initialize_agent(self):
        """Initialize the AI agent and supporting components"""
        try:
            self._agent = NetworkAgent(self._main_window, self._api_key)
            
            # Initialize staged executor for preview mode
            self._staged_executor = StagedExecutor(self._main_window)
            
            # Initialize context engine for enhanced context
            self._context_engine = ContextEngine()
            
            self._connect_signals()
            self._connect_preview_signals()
            self._connect_canvas_signals()
            
            log.info("AI agent initialized successfully")
        
        except Exception as e:
            log.error(f"Failed to initialize AI agent: {e}")
            self._main_window.uiChatDockWidget.append_error_message(
                f"Error initializing AI agent: {str(e)}"
            )
    
    def _connect_signals(self):
        """Connect AI agent signals to UI"""
        if not self._agent:
            return
        
        from PyQt6.QtCore import Qt
        
        # Connect chat widget to agent (these are on main thread, no need for QueuedConnection)
        chat = self._main_window.uiChatDockWidget
        chat.message_sent.connect(self._on_user_message)
        chat.stop_requested.connect(self._on_stop_requested)
        
        # Connect agent responses to chat widget
        # Use Qt.QueuedConnection because agent signals may come from background threads
        self._agent.thinking.connect(self._on_thinking, Qt.ConnectionType.QueuedConnection)
        self._agent.response_chunk.connect(self._on_response_chunk, Qt.ConnectionType.QueuedConnection)
        self._agent.tool_executing.connect(self._on_tool_executing, Qt.ConnectionType.QueuedConnection)
        self._agent.tool_result.connect(self._on_tool_result, Qt.ConnectionType.QueuedConnection)
        self._agent.error.connect(self._on_error, Qt.ConnectionType.QueuedConnection)
        self._agent.status.connect(self._on_status, Qt.ConnectionType.QueuedConnection)
        self._agent.response_complete.connect(self._on_response_complete, Qt.ConnectionType.QueuedConnection)
    
    def _connect_preview_signals(self):
        """Connect staged executor and preview signals"""
        if not self._staged_executor:
            return
        
        # Connect staged executor signals
        self._staged_executor.preview_ready.connect(self._on_preview_ready)
        self._staged_executor.all_applied.connect(self._on_all_changes_applied)
        self._staged_executor.changes_cancelled.connect(self._on_changes_cancelled)
        
        # Connect topology diff widget signals
        chat = self._main_window.uiChatDockWidget
        diff_widget = chat.get_topology_diff_widget()
        diff_widget.apply_clicked.connect(self._on_preview_apply)
        diff_widget.cancel_clicked.connect(self._on_preview_cancel)
    
    def _on_preview_ready(self, preview_data: dict):
        """Handle preview ready from staged executor"""
        chat = self._main_window.uiChatDockWidget
        
        # Get current topology state for comparison
        existing_nodes = []
        existing_links = []
        
        try:
            from ..topology import Topology
            topology = Topology.instance()
            
            for node in topology.nodes():
                existing_nodes.append({
                    "name": node.name(),
                    "x": node.x() if hasattr(node, 'x') else 0,
                    "y": node.y() if hasattr(node, 'y') else 0,
                    "type": node.node_type() if hasattr(node, 'node_type') else "unknown"
                })
            
            for link in topology.links():
                existing_links.append({
                    "source": link.sourceNode().name(),
                    "dest": link.destinationNode().name()
                })
        except Exception as e:
            log.debug(f"Could not get existing topology: {e}")
        
        # Show preview
        self._preview_mode = True
        chat.show_topology_preview(preview_data, existing_nodes, existing_links)
        chat.append_status_message("Review the proposed changes and click Apply or Cancel.")
    
    def _on_preview_apply(self):
        """Handle apply button from preview widget"""
        chat = self._main_window.uiChatDockWidget
        chat.hide_topology_preview()
        
        if self._staged_executor:
            chat.append_status_message("Applying changes...")
            results = self._staged_executor.apply_all()
            
            # Apply visual effects for created items
            for result in results:
                if result.get("success"):
                    self._apply_visual_effects(result.get("type"), result.get("result", {}))
        
        self._preview_mode = False
    
    def _on_preview_cancel(self):
        """Handle cancel button from preview widget"""
        chat = self._main_window.uiChatDockWidget
        chat.hide_topology_preview()
        
        if self._staged_executor:
            self._staged_executor.cancel_all()
        
        chat.append_status_message("Changes cancelled.")
        self._preview_mode = False
    
    def _on_all_changes_applied(self, results: list):
        """Handle all changes applied"""
        chat = self._main_window.uiChatDockWidget
        
        success_count = sum(1 for r in results if r.get("success"))
        fail_count = len(results) - success_count
        
        if fail_count == 0:
            chat.append_status_message(f"Successfully applied {success_count} change(s).")
        else:
            chat.append_status_message(
                f"Applied {success_count} change(s), {fail_count} failed."
            )
    
    def _on_changes_cancelled(self):
        """Handle changes cancelled"""
        self._preview_mode = False
    
    def _connect_canvas_signals(self):
        """Connect to canvas selection changes"""
        try:
            # Get the graphics view and connect to scene selection changes
            graphics_view = self._main_window.uiGraphicsView
            if graphics_view and graphics_view.scene():
                graphics_view.scene().selectionChanged.connect(self._on_canvas_selection_changed)
                log.debug("Connected to canvas selection changes")
        except Exception as e:
            log.debug(f"Could not connect to canvas selection: {e}")
        
        # Connect selection cleared from chat widget
        chat = self._main_window.uiChatDockWidget
        chat.selection_cleared.connect(self._on_selection_cleared)
    
    def _on_canvas_selection_changed(self):
        """Handle canvas selection changes"""
        try:
            graphics_view = self._main_window.uiGraphicsView
            if not graphics_view or not graphics_view.scene():
                return
            
            # Get selected node items
            from ..items.node_item import NodeItem
            
            selected_nodes = []
            for item in graphics_view.scene().selectedItems():
                if isinstance(item, NodeItem):
                    selected_nodes.append(item.node().name())
            
            # Update context engine
            if self._context_engine:
                self._context_engine.set_selected_nodes(selected_nodes)
            
            # Update chat widget badge
            chat = self._main_window.uiChatDockWidget
            chat.set_selection_context(selected_nodes)
            
            # Update mention popup with current topology
            if selected_nodes:
                from ..topology import Topology
                chat.update_mention_items_from_topology(Topology.instance())
        
        except Exception as e:
            log.debug(f"Error handling selection change: {e}")
    
    def _on_selection_cleared(self):
        """Handle selection cleared from chat widget"""
        if self._context_engine:
            self._context_engine.set_selected_nodes([])
    
    def set_selection_context(self, selected_nodes: list):
        """Set the currently selected nodes for context"""
        if self._context_engine:
            self._context_engine.set_selected_nodes(selected_nodes)
    
    def _on_user_message(self, message: str):
        """Handle user message from chat widget"""
        chat = self._main_window.uiChatDockWidget
        
        if not self._agent:
            chat.append_error_message(
                "AI agent is not available. Please set ANTHROPIC_API_KEY environment variable."
            )
            return
        
        if self._agent.is_processing():
            chat.append_status_message("Agent is still processing previous message...")
            return
        
        # Reset state
        self._response_buffer = ""
        self._streaming_bubble = None
        self._tool_panel_queue = []  # Clear the queue
        self._tool_count = 0
        self._tools_completed = 0
        self._created_nodes = []  # Reset created nodes for new request
        
        # Show typing indicator
        chat.show_typing_indicator()
        
        # Disable input while processing
        chat.set_input_enabled(False)
        
        # Update AI status to thinking
        AIStatusManager.instance().set_thinking("Processing...")
        
        # Process message (runs LLM call in background thread)
        self._agent.process_message(message)
    
    def _on_stop_requested(self):
        """Handle stop request from user"""
        if self._agent and self._agent.is_processing():
            self._agent.stop_processing()
            self._main_window.uiChatDockWidget.append_status_message("Generation stopped")
    
    def _on_thinking(self, thinking_text: str):
        """Handle AI thinking/reasoning"""
        # Could optionally display thinking in a collapsible section
        log.debug(f"AI thinking: {thinking_text[:100]}...")
    
    def _on_response_chunk(self, chunk: str):
        """Handle streaming response chunk"""
        chat = self._main_window.uiChatDockWidget
        
        # Hide typing indicator on first chunk
        chat.hide_typing_indicator()
        
        # Start or continue streaming bubble
        if not self._streaming_bubble:
            self._streaming_bubble = chat.start_ai_message()
        
        # Append chunk with typewriter effect timing
        chat.append_ai_chunk(chunk)
        self._response_buffer += chunk
    
    def _on_tool_executing(self, tool_name: str, params_str: str):
        """Handle tool execution notification"""
        chat = self._main_window.uiChatDockWidget
        
        # Hide typing indicator
        chat.hide_typing_indicator()
        
        # Finish any streaming response
        if self._streaming_bubble:
            chat.finish_ai_message()
            self._streaming_bubble = None
            self._response_buffer = ""
        
        # Parse params if possible
        try:
            import json
            params = json.loads(params_str) if params_str else {}
        except:
            params = {}
        
        # Create tool panel and add to queue
        tool_panel = chat.add_tool_panel(tool_name, params)
        tool_panel.start()
        self._tool_panel_queue.append(tool_panel)
        self._tool_count += 1
        
        # Update AI status
        AIStatusManager.instance().set_thinking(f"Running {tool_name}...")
        
        # Update progress
        if self._tool_count > 1:
            chat.show_progress(f"Executing tools...", self._tools_completed, self._tool_count)
    
    def _on_tool_result(self, tool_name: str, result_str: str):
        """Handle tool result"""
        chat = self._main_window.uiChatDockWidget
        
        # Parse result
        try:
            import json
            result = json.loads(result_str) if result_str else {}
        except:
            result = {"message": result_str}
        
        # Update tool panel - pop from queue (FIFO order)
        if self._tool_panel_queue:
            tool_panel = self._tool_panel_queue.pop(0)
            if result.get("success", True) and "error" not in result:
                tool_panel.complete(result)
            else:
                tool_panel.fail(result.get("error", "Unknown error"))
        
        # Track created nodes for result card
        if tool_name == "create_node" and result.get("success"):
            self._created_nodes.append({
                'name': result.get('node_name', 'Unknown'),
                'type': result.get('template_name', 'generic'),
                'x': result.get('x', 0),
                'y': result.get('y', 0)
            })
        
        self._tools_completed += 1
        
        # Update progress
        if self._tool_count > 1:
            chat.update_progress(self._tools_completed, f"Step {self._tools_completed}/{self._tool_count}")
        
        # Apply visual effects for node/link creation
        self._apply_visual_effects(tool_name, result)
    
    def _apply_visual_effects(self, tool_name: str, result: dict):
        """Apply visual effects for created nodes/links and ensure visibility"""
        if not result.get("success"):
            return
        
        try:
            from ..topology import Topology
            from ..items.node_item import NodeItem
            from ..items.link_item import LinkItem
            
            topology = Topology.instance()
            view = self._main_window.uiGraphicsView
            scene = view.scene()
            
            if tool_name == "create_node":
                # Find the newly created node, apply glow, and center view on it
                node_name = result.get("node_name")
                if node_name:
                    for item in scene.items():
                        if isinstance(item, NodeItem) and item.node().name() == node_name:
                            apply_glow_to_node(item)
                            view.centerOn(item)
                            break
            
            elif tool_name == "create_link":
                # Find the most recently created link (last in topology) and apply animation
                links = list(topology.links())
                if links:
                    last_link = links[-1]
                    for item in scene.items():
                        if isinstance(item, LinkItem) and item.link() == last_link:
                            apply_animation_to_link(item)
                            break
        
        except Exception as e:
            log.debug(f"Could not apply visual effect: {e}")
    
    def _on_error(self, error_msg: str):
        """Handle error"""
        chat = self._main_window.uiChatDockWidget
        
        # Hide indicators
        chat.hide_typing_indicator()
        chat.hide_progress()
        
        # Finish streaming if active
        if self._streaming_bubble:
            chat.finish_ai_message()
            self._streaming_bubble = None
        
        # Complete all pending tool panels with error
        for tool_panel in self._tool_panel_queue:
            tool_panel.fail(error_msg)
        self._tool_panel_queue = []
        
        chat.append_error_message(error_msg)
        chat.set_input_enabled(True)
        
        # Update AI status to error (briefly, then back to ready)
        AIStatusManager.instance().set_error(error_msg[:50])
        QtCore.QTimer.singleShot(3000, lambda: AIStatusManager.instance().set_ready())
    
    def _on_status(self, status_msg: str):
        """Handle status update"""
        self._main_window.uiChatDockWidget.append_status_message(status_msg)
    
    def _on_response_complete(self):
        """Handle response completion"""
        chat = self._main_window.uiChatDockWidget
        
        # Hide indicators
        chat.hide_typing_indicator()
        chat.hide_progress()
        
        # Finish streaming bubble
        if self._streaming_bubble:
            chat.finish_ai_message()
            self._streaming_bubble = None
        
        # Get final response if we haven't shown it via streaming
        if not self._response_buffer and self._agent:
            conversation = self._agent.get_conversation_history()
            if conversation:
                for msg in reversed(conversation):
                    if msg.get("role") == "assistant":
                        content = msg.get("content", "")
                        # Handle both OpenAI (string) and Anthropic (list of blocks) formats
                        if isinstance(content, str):
                            if content.strip():
                                chat.append_ai_message(content)
                        elif isinstance(content, list):
                            for block in content:
                                if isinstance(block, dict) and block.get("type") == "text":
                                    text = block.get("text", "")
                                    if text.strip():
                                        chat.append_ai_message(text)
                                        break
                        break
        
        # Show topology result card if nodes were created
        if self._created_nodes and len(self._created_nodes) >= 2:
            # Multiple nodes created - show compact result card instead of verbose text
            chat.add_topology_result(
                title=f"Topology Created ({len(self._created_nodes)} devices)",
                devices=self._created_nodes
            )
        
        # Re-enable input
        chat.set_input_enabled(True)
        
        # Reset state
        self._response_buffer = ""
        self._tool_panel_queue = []  # Clear the queue
        self._created_nodes = []  # Clear created nodes list
        
        # Update AI status back to ready
        AIStatusManager.instance().set_ready()
    
    def _show_api_key_warning(self):
        """Show warning about missing API key"""
        chat = self._main_window.uiChatDockWidget
        chat.append_error_message(
            "AI Agent is not configured.\n\n"
            "To use the AI agent, set your API key:\n\n"
            "For OpenAI (GPT-4):\n"
            "export OPENAI_API_KEY='your-openai-key'\n\n"
            "For Anthropic (Claude):\n"
            "export ANTHROPIC_API_KEY='your-anthropic-key'\n\n"
            "Then restart GNS3."
        )
        chat.set_input_enabled(False)
    
    def is_available(self) -> bool:
        """Check if AI agent is available"""
        return self._agent is not None
