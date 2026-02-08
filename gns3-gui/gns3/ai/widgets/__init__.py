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
AI Chat UI Widgets

This package provides modern, Cursor-like UI components for the GNS3 AI chat interface:

- MessageBubble: Styled chat message bubbles with avatars and timestamps
- TypingIndicator: Animated bouncing dots indicator
- ToolPanel: Collapsible tool execution status panels
- TopologyPreviewWidget: Mini topology preview with Apply/Cancel
- NetworkConfigHighlighter: Cisco IOS syntax highlighting
- CodeBlockWidget: Code display with syntax highlighting
- MarkdownRenderer: Markdown to HTML conversion
- DeviceHoverCard: Device info popup on hover
- TerminalOutputWidget: Beautiful terminal output display with vendor detection
- ThinkingPanel: Cursor-style thinking indicator with summary overlay
- FileChangeBlock: File change display with green/red tints
- ExploringSection: Collapsible section with faded summary
- BuildHeader: Task/project title header
- AgentFlowWidget: Orchestrates complete agent UX flow
- FilesPanel: Bottom bar for file changes
- CompactTodoHeader: Single-line task progress display
"""

from .message_bubble import MessageBubble, MessageType
from .content_block import ContentBlock, UserInputBlock
from .typing_indicator import TypingIndicator
from .tool_panel import ToolPanel, ToolStatus
from .topology_preview import TopologyPreviewWidget, PreviewCanvas
from .syntax_highlighter import NetworkConfigHighlighter, CodeBlockWidget
from .markdown_renderer import MarkdownRenderer, MarkdownLabel, MarkdownTextEdit
from .device_hover_card import DeviceHoverCard, DeviceReferenceDetector
from .thinking_panel import ThinkingPanel
from .mention_popup import MentionPopup, MentionItem, MentionType
from .chat_tab_bar import ChatTabBar, ChatTab, ChatSession
from .command_block import CursorCommandBlock, RunEverythingButton, CommandStatus
from .changes_panel import ChangesPanel, ChangeItem, Change, ChangeType, FilesPanel, ProgressStatusBar
from .cursor_theme import (
    CURSOR_DARK, CURSOR_LIGHT, get_theme, get_color,
    get_scrollbar_style, get_button_style, get_input_style, get_menu_style
)
from .topology_diff import TopologyDiffWidget, DiffCanvas, DiffType
from .task_list import TaskListWidget, TaskItemWidget, TaskStatus, Task, CompactTodoHeader
from .inline_config_editor import InlineConfigEditor
from .terminal_output import (
    TerminalOutputWidget, TerminalPanel, CommandBlock,
    TerminalTheme, TerminalSyntaxHighlighter
)
from .command_bar import CommandBar, CommandItem, CommandType
from .ai_status import AIStatusIndicator, AIStatus, AIStatusManager
from .suggestion_overlay import SuggestionOverlay, SuggestionBubble, Suggestion, SuggestionType, SuggestionEngine
from .command_approval import CommandApprovalWidget, BatchApprovalWidget, ApprovalDecision
from .topology_result_card import TopologyResultCard, DeviceChip, FlowLayout

# New Cursor-style agent flow widgets
from .file_change_block import FileChangeBlock, FileChange, FileChangeType, FileChangesGroup
from .exploring_section import ExploringSection, StatusSection
from .build_header import BuildHeader, AgentModeHeader, ModeSelector
from .agent_flow_widget import AgentFlowWidget, AgentState, AgentFlowState, CompactAgentFlow

__all__ = [
    # Message widgets
    'MessageBubble',
    'MessageType',
    'ContentBlock',
    'UserInputBlock',
    'TypingIndicator',
    'ToolPanel',
    'ToolStatus',
    'ThinkingPanel',
    
    # Chat tabs
    'ChatTabBar',
    'ChatTab',
    'ChatSession',
    
    # Command execution blocks
    'CursorCommandBlock',
    'RunEverythingButton',
    'CommandStatus',
    
    # Changes panel
    'ChangesPanel',
    'ChangeItem',
    'Change',
    'ChangeType',
    'FilesPanel',
    'ProgressStatusBar',
    
    # Cursor theme
    'CURSOR_DARK',
    'CURSOR_LIGHT',
    'get_theme',
    'get_color',
    'get_scrollbar_style',
    'get_button_style',
    'get_input_style',
    'get_menu_style',
    
    # Preview widgets
    'TopologyPreviewWidget',
    'PreviewCanvas',
    
    # Code and markdown
    'NetworkConfigHighlighter',
    'CodeBlockWidget',
    'MarkdownRenderer',
    'MarkdownLabel',
    'MarkdownTextEdit',
    
    # Device reference
    'DeviceHoverCard',
    'DeviceReferenceDetector',
    
    # Mention autocomplete
    'MentionPopup',
    'MentionItem',
    'MentionType',
    
    # Topology diff preview
    'TopologyDiffWidget',
    'DiffCanvas',
    'DiffType',
    
    # Task planning
    'TaskListWidget',
    'TaskItemWidget',
    'TaskStatus',
    'Task',
    'CompactTodoHeader',
    
    # Inline configuration
    'InlineConfigEditor',
    
    # Terminal output display
    'TerminalOutputWidget',
    'TerminalPanel',
    'CommandBlock',
    'TerminalTheme',
    'TerminalSyntaxHighlighter',
    
    # Command bar (Ctrl+K)
    'CommandBar',
    'CommandItem',
    'CommandType',
    
    # AI Status indicator
    'AIStatusIndicator',
    'AIStatus',
    'AIStatusManager',
    
    # Canvas suggestions
    'SuggestionOverlay',
    'SuggestionBubble',
    'Suggestion',
    'SuggestionType',
    'SuggestionEngine',
    
    # Command approval (Cursor-style)
    'CommandApprovalWidget',
    'BatchApprovalWidget',
    'ApprovalDecision',
    
    # File change blocks (Cursor-style)
    'FileChangeBlock',
    'FileChange',
    'FileChangeType',
    'FileChangesGroup',
    
    # Exploring/collapsible sections
    'ExploringSection',
    'StatusSection',
    
    # Build header
    'BuildHeader',
    'AgentModeHeader',
    'ModeSelector',
    
    # Agent flow orchestrator
    'AgentFlowWidget',
    'AgentState',
    'AgentFlowState',
    'CompactAgentFlow',
    
    # Topology result display
    'TopologyResultCard',
    'DeviceChip',
    'FlowLayout',
]
