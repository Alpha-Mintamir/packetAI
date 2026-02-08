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
Cursor-style AI Chat dock widget - minimal flowing text design.

NO message bubbles, NO avatars, NO complex headers.
Just clean flowing text like Cursor IDE.
"""

from datetime import datetime
import re
from .qt import QtWidgets, QtCore, QtGui
from .ai.widgets.content_block import ContentBlock, UserInputBlock
from .ai.widgets.typing_indicator import TypingIndicator
from .ai.widgets.tool_panel import ToolPanel
from .ai.widgets.thinking_panel import ThinkingPanel
from .ai.widgets.mention_popup import MentionPopup, MentionItem, MentionType
from .ai.widgets.topology_diff import TopologyDiffWidget
from .ai.widgets.chat_tab_bar import ChatTabBar, ChatSession
from .ai.widgets.command_block import CursorCommandBlock, RunEverythingButton
from .ai.widgets.changes_panel import ChangesPanel, Change, ChangeType, FilesPanel, ProgressStatusBar
from .ai.widgets.cursor_theme import get_theme, get_scrollbar_style
from .ai.widgets.command_approval import CommandApprovalWidget, BatchApprovalWidget

# New Cursor-style agent flow widgets
from .ai.widgets.agent_flow_widget import AgentFlowWidget, AgentState
from .ai.widgets.file_change_block import FileChangeBlock, FileChange, FileChangeType
from .ai.widgets.exploring_section import ExploringSection
from .ai.widgets.build_header import BuildHeader, ModeSelector
from .ai.widgets.task_list import Task, TaskStatus, CompactTodoHeader


class AutoResizeTextEdit(QtWidgets.QTextEdit):
    """
    Text edit that auto-resizes based on content.
    
    Enhanced with @ mention detection for autocomplete.
    """
    
    return_pressed = QtCore.Signal()
    mention_triggered = QtCore.Signal(str, QtCore.QPoint)  # (query, cursor_position)
    mention_query_changed = QtCore.Signal(str)  # query text after @
    mention_cancelled = QtCore.Signal()
    
    # Pattern to detect @ mentions
    MENTION_PATTERN = re.compile(r'@([\w:/-]*)$')
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._min_height = 32
        self._max_height = 100
        self.setMinimumHeight(self._min_height)
        self.setMaximumHeight(self._min_height)
        self.document().contentsChanged.connect(self._adjust_height)
        self.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        # Mention tracking
        self._mention_active = False
        self._mention_start_pos = -1
        
        # Connect text changed for mention detection
        self.textChanged.connect(self._check_for_mention)
    
    def _adjust_height(self):
        """Adjust height based on content"""
        doc_height = int(self.document().size().height())
        new_height = max(self._min_height, min(doc_height + 10, self._max_height))
        self.setMinimumHeight(new_height)
        self.setMaximumHeight(new_height)
    
    def _check_for_mention(self):
        """Check if we're in a mention context and update accordingly"""
        cursor = self.textCursor()
        text_before_cursor = self.toPlainText()[:cursor.position()]
        
        # Look for @ pattern
        match = self.MENTION_PATTERN.search(text_before_cursor)
        
        if match:
            query = match.group(1)
            
            if not self._mention_active:
                # Start new mention
                self._mention_active = True
                self._mention_start_pos = match.start()
                
                # Get cursor screen position for popup
                cursor_rect = self.cursorRect()
                global_pos = self.mapToGlobal(cursor_rect.bottomLeft())
                self.mention_triggered.emit(query, global_pos)
            else:
                # Update existing mention query
                self.mention_query_changed.emit(query)
        else:
            if self._mention_active:
                # Cancel mention
                self._mention_active = False
                self._mention_start_pos = -1
                self.mention_cancelled.emit()
    
    def insert_mention(self, mention_text: str):
        """
        Insert a mention at the current mention position.
        Replaces the @query with the full mention.
        """
        if self._mention_start_pos >= 0:
            cursor = self.textCursor()
            current_pos = cursor.position()
            
            # Select from @ to current position
            cursor.setPosition(self._mention_start_pos)
            cursor.setPosition(current_pos, QtGui.QTextCursor.MoveMode.KeepAnchor)
            
            # Replace with mention
            cursor.insertText(mention_text + " ")
            
            self.setTextCursor(cursor)
            
            # Reset mention state
            self._mention_active = False
            self._mention_start_pos = -1
    
    def cancel_mention(self):
        """Cancel current mention without inserting"""
        self._mention_active = False
        self._mention_start_pos = -1
        self.mention_cancelled.emit()
    
    def is_mention_active(self) -> bool:
        """Check if a mention is currently being typed"""
        return self._mention_active
    
    def keyPressEvent(self, event):
        """Handle key presses"""
        key = event.key()
        
        # Handle mention popup navigation
        if self._mention_active:
            if key == QtCore.Qt.Key.Key_Escape:
                self.cancel_mention()
                event.accept()
                return
            elif key in (QtCore.Qt.Key.Key_Up, QtCore.Qt.Key.Key_Down, 
                        QtCore.Qt.Key.Key_Tab):
                # Let popup handle these
                # They will be forwarded by the parent widget
                pass
        
        # Enter sends, Shift+Enter for newline
        if key == QtCore.Qt.Key.Key_Return:
            if self._mention_active:
                # Don't send if mention is active (let popup handle it)
                event.ignore()
                return
            if event.modifiers() == QtCore.Qt.KeyboardModifier.ShiftModifier:
                super().keyPressEvent(event)
            else:
                self.return_pressed.emit()
        else:
            super().keyPressEvent(event)


class ChatDockWidget(QtWidgets.QDockWidget):
    """
    Cursor-style AI Chat dock widget.
    
    Ultra-minimal design:
    - NO message bubbles - just flowing text
    - NO avatars
    - NO complex headers - just tabs
    - Clean, flowing content like Cursor IDE
    """
    
    message_sent = QtCore.Signal(str)
    stop_requested = QtCore.Signal()
    selection_cleared = QtCore.Signal()
    
    # Approval workflow signals (Cursor-style command approval)
    approval_accepted = QtCore.Signal(str)      # tool_id
    approval_skipped = QtCore.Signal(str)       # tool_id
    approval_blocked = QtCore.Signal(str, str)  # tool_id, scope
    approval_allowed = QtCore.Signal(str, str)  # tool_id, device_name
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._theme = "dark"  # Default to dark theme like Cursor
        self._is_streaming = False
        self._current_content_block = None
        self._tool_panels = []
        self._auto_scroll = True
        self._scroll_threshold = 50
        self._thinking_panel = None
        self._approval_widgets = {}  # Track pending approval widgets by tool_id
        
        self._setup_ui()
        self._connect_signals()
        self._setup_shortcuts()
        self._apply_theme()
    
    def _setup_ui(self):
        """Setup Cursor-style minimal chat interface - NO header bar"""
        # Main container
        container = QtWidgets.QWidget()
        main_layout = QtWidgets.QVBoxLayout(container)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Tab bar ONLY - no header bar (Cursor style)
        self._tab_bar = ChatTabBar(theme=self._theme)
        self._tab_bar.tab_selected.connect(self._on_tab_selected)
        self._tab_bar.tab_closed.connect(self._on_tab_closed)
        self._tab_bar.new_tab_requested.connect(self._on_new_tab)
        main_layout.addWidget(self._tab_bar)
        
        # Create first session
        self._sessions = {}
        first_session = self._tab_bar.new_session("AI Assistant")
        self._sessions[first_session.id] = {"messages": []}
        
        # NO HEADER BAR - Cursor doesn't have one, just tabs
        
        # Scrollable message area
        self._scroll_area = QtWidgets.QScrollArea()
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll_area.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self._scroll_area.verticalScrollBar().valueChanged.connect(self._on_scroll_changed)
        self._scroll_area.setObjectName("messageScrollArea")
        
        # Message container - Cursor-style compact margins
        self._message_container = QtWidgets.QWidget()
        self._message_container.setObjectName("messageContainer")
        self._message_layout = QtWidgets.QVBoxLayout(self._message_container)
        self._message_layout.setContentsMargins(12, 12, 12, 12)
        self._message_layout.setSpacing(8)
        self._message_layout.addStretch()
        
        self._scroll_area.setWidget(self._message_container)
        
        # Force dark background on scroll area viewport
        self._scroll_area.viewport().setAutoFillBackground(True)
        self._message_container.setAutoFillBackground(True)
        
        # Set dark background immediately (will be updated by _apply_theme)
        dark_bg = "#1e1e1e"
        self._scroll_area.setStyleSheet(f"background-color: {dark_bg}; border: none;")
        self._message_container.setStyleSheet(f"background-color: {dark_bg};")
        
        main_layout.addWidget(self._scroll_area, stretch=1)
        
        # Typing indicator (hidden by default) - minimal
        self._typing_indicator = TypingIndicator(theme=self._theme)
        self._typing_indicator.setVisible(False)
        main_layout.addWidget(self._typing_indicator)
        
        # Progress bar (hidden by default)
        self._progress_bar = self._create_progress_bar()
        main_layout.addWidget(self._progress_bar)
        
        # Selection badge (hidden by default)
        self._selection_badge = self._create_selection_badge()
        main_layout.addWidget(self._selection_badge)
        
        # Changes panel - bottom bar style (hidden by default)
        self._changes_panel = ChangesPanel(theme=self._theme)
        self._changes_panel.setVisible(False)
        self._changes_panel.undo_all.connect(self._on_undo_all_changes)
        self._changes_panel.keep_all.connect(self._on_keep_all_changes)
        self._changes_panel.review_requested.connect(self._on_review_changes)
        main_layout.addWidget(self._changes_panel)
        
        # Topology diff (hidden by default)
        self._topology_diff = TopologyDiffWidget(theme=self._theme)
        self._topology_diff.setVisible(False)
        
        # Input area - Cursor style
        input_area = self._create_input_area()
        main_layout.addWidget(input_area)
        
        self.setWidget(container)
        
        # No welcome message - keep it minimal like Cursor
    
    def _on_tab_selected(self, session_id: str):
        """Handle tab selection"""
        # Switch to the selected session's messages
        # For now, just log - full implementation would switch message views
        pass
    
    def _on_tab_closed(self, session_id: str):
        """Handle tab close"""
        if session_id in self._sessions:
            del self._sessions[session_id]
        self._tab_bar.remove_session(session_id)
    
    def _on_new_tab(self):
        """Handle new tab request"""
        session = self._tab_bar.new_session("New Chat")
        self._sessions[session.id] = {"messages": []}
        self.clear_history()
    
    def _on_undo_all_changes(self):
        """Handle undo all changes"""
        self._changes_panel.clear()
        self._changes_panel.setVisible(False)
    
    def _on_keep_all_changes(self):
        """Handle keep all changes - apply them"""
        # Emit signal or call apply on topology diff
        if self._topology_diff.isVisible():
            self._topology_diff.apply_clicked.emit()
        self._changes_panel.clear()
        self._changes_panel.setVisible(False)
    
    def _on_review_changes(self):
        """Handle review changes - show detailed diff"""
        self._topology_diff.setVisible(True)
    
    # NO _create_header - Cursor doesn't have a header bar, just tabs
    
    def _create_progress_bar(self):
        """Create progress bar for multi-step operations"""
        container = QtWidgets.QWidget()
        container.setVisible(False)
        layout = QtWidgets.QHBoxLayout(container)
        layout.setContentsMargins(12, 4, 12, 4)
        
        self._progress_label = QtWidgets.QLabel("Processing...")
        layout.addWidget(self._progress_label)
        
        self._progress = QtWidgets.QProgressBar()
        self._progress.setMaximumHeight(8)
        self._progress.setTextVisible(False)
        layout.addWidget(self._progress, stretch=1)
        
        self._cancel_btn = QtWidgets.QPushButton("Cancel")
        self._cancel_btn.setFixedSize(60, 22)
        self._cancel_btn.clicked.connect(self._on_cancel)
        layout.addWidget(self._cancel_btn)
        
        return container
    
    def _create_selection_badge(self):
        """Create the selection context badge widget"""
        container = QtWidgets.QFrame()
        container.setVisible(False)
        layout = QtWidgets.QHBoxLayout(container)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(4)
        
        # Icon
        icon_label = QtWidgets.QLabel("📌")
        layout.addWidget(icon_label)
        
        # Selection text
        self._selection_text = QtWidgets.QLabel("No selection")
        self._selection_text.setFont(QtGui.QFont("", 9))
        layout.addWidget(self._selection_text)
        
        layout.addStretch()
        
        # Clear button
        clear_btn = QtWidgets.QPushButton("×")
        clear_btn.setFixedSize(20, 20)
        clear_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        clear_btn.clicked.connect(self._clear_selection_badge)
        layout.addWidget(clear_btn)
        
        return container
    
    def _clear_selection_badge(self):
        """Clear the selection badge"""
        self._selection_badge.setVisible(False)
        self.selection_cleared.emit()
    
    def _create_input_area(self):
        """
        Create Cursor-style compact input area - single clean row:
        [text input                    ] [∞ Agent ▾] [Opus 4.5 ▾]
        """
        container = QtWidgets.QFrame()
        container.setObjectName("inputArea")
        
        layout = QtWidgets.QHBoxLayout(container)
        layout.setContentsMargins(10, 8, 10, 10)
        layout.setSpacing(8)
        
        # Text input - Cursor-style compact
        self._input_field = AutoResizeTextEdit()
        self._input_field.setPlaceholderText("Plan, @ for context, / for commands")
        self._input_field._min_height = 34
        self._input_field._max_height = 100
        
        # Cursor-style compact font (12px)
        font = QtGui.QFont()
        font.setPointSize(12)
        self._input_field.setFont(font)
        
        layout.addWidget(self._input_field, stretch=1)
        
        # Mode selector - "∞ Agent ▾" style dropdown - Cursor compact
        self._mode_btn = QtWidgets.QPushButton("∞ Agent ▾")
        self._mode_btn.setFixedHeight(32)
        self._mode_btn.setMinimumWidth(85)
        self._mode_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        
        # Cursor-style compact font (12px)
        mode_font = QtGui.QFont()
        mode_font.setPointSize(12)
        mode_font.setBold(True)
        self._mode_btn.setFont(mode_font)
        
        # Mode menu
        self._mode_menu = QtWidgets.QMenu(self._mode_btn)
        self._mode_menu.setFont(mode_font)
        for mode in ["∞ Agent", "📋 Plan", "❓ Ask"]:
            action = self._mode_menu.addAction(mode)
            action.triggered.connect(lambda checked, m=mode: self._on_mode_selected(m))
        self._mode_btn.setMenu(self._mode_menu)
        layout.addWidget(self._mode_btn)
        
        # Model selector - "Opus 4.5 ▾" style - Cursor compact
        self._model_btn = QtWidgets.QPushButton("Opus 4.5 ▾")
        self._model_btn.setFixedHeight(32)
        self._model_btn.setMinimumWidth(90)
        self._model_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._model_btn.setFont(mode_font)
        
        # Model menu
        self._model_menu = QtWidgets.QMenu(self._model_btn)
        self._model_menu.setFont(mode_font)
        for model in ["Opus 4.5", "Sonnet 4", "GPT-4o", "Auto"]:
            action = self._model_menu.addAction(model)
            action.triggered.connect(lambda checked, m=model: self._on_model_selected(m))
        self._model_btn.setMenu(self._model_menu)
        layout.addWidget(self._model_btn)
        
        # Hidden send/stop buttons (Enter key sends)
        self._send_btn = QtWidgets.QPushButton()
        self._send_btn.setVisible(False)
        self._stop_btn = QtWidgets.QPushButton()
        self._stop_btn.setVisible(False)
        
        # Mention popup
        self._mention_popup = MentionPopup(theme=self._theme)
        
        return container
    
    def _on_mode_selected(self, mode: str):
        """Handle mode selection"""
        self._mode_btn.setText(f"{mode} ▾")
    
    def _on_input_text_changed(self):
        """Show send button when there's text"""
        has_text = bool(self._input_field.toPlainText().strip())
        if not self._is_streaming:
            self._send_btn.setVisible(has_text)
    
    def _toggle_mode(self):
        """Toggle between Agent and Plan mode"""
        if self._mode_btn.isChecked():
            self._mode_btn.setText("∞ Agent")
        else:
            self._mode_btn.setText("📋 Plan")
    
    def _on_model_selected(self, model: str):
        """Handle model selection"""
        self._model_btn.setText(f"{model} ▾")
    
    def _connect_signals(self):
        """Connect UI signals"""
        self._send_btn.clicked.connect(self._send_message)
        self._input_field.return_pressed.connect(self._send_message)
        self._stop_btn.clicked.connect(self._on_stop)
        
        # Mention popup signals
        self._input_field.mention_triggered.connect(self._on_mention_triggered)
        self._input_field.mention_query_changed.connect(self._on_mention_query_changed)
        self._input_field.mention_cancelled.connect(self._on_mention_cancelled)
        self._mention_popup.mention_selected.connect(self._on_mention_selected)
        self._mention_popup.popup_closed.connect(self._on_mention_popup_closed)
    
    def _setup_shortcuts(self):
        """Setup keyboard shortcuts"""
        # Ctrl+L to clear
        clear_shortcut = QtGui.QShortcut(QtGui.QKeySequence("Ctrl+L"), self)
        clear_shortcut.activated.connect(self.clear_history)
        
        # Escape to stop generation
        escape_shortcut = QtGui.QShortcut(QtGui.QKeySequence("Escape"), self)
        escape_shortcut.activated.connect(self._on_stop)
    
    # No welcome message - minimal UI like Cursor
    
    def _apply_theme(self):
        """Apply Cursor-style compact theme"""
        c = get_theme(self._theme)
        
        bg = c["background"]
        surface = c["surface"]
        text = c["text_primary"]
        text_dim = c["text_secondary"]
        border = c["border"]
        accent = c["accent_primary"]
        
        self.setStyleSheet(f"""
            ChatDockWidget {{
                background-color: {bg};
            }}
            ChatDockWidget QWidget {{
                background-color: {bg};
            }}
            QScrollArea {{
                background-color: {bg};
                border: none;
            }}
            QScrollArea QWidget {{
                background-color: {bg};
            }}
            QScrollArea QScrollBar {{
                background-color: {bg};
            }}
            QScrollArea#messageScrollArea {{
                background-color: {bg};
            }}
            QWidget#messageContainer {{
                background-color: {bg};
            }}
            QFrame {{
                background-color: {bg};
                border: none;
            }}
            QFrame#inputArea {{
                background-color: {surface};
                border-top: 1px solid {border};
            }}
            QLabel {{
                color: {text};
                background-color: transparent;
                font-size: 13px;
            }}
            AutoResizeTextEdit {{
                background-color: {surface};
                color: {text};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 6px 8px;
                font-size: 12px;
            }}
            AutoResizeTextEdit:focus {{
                border-color: {accent};
            }}
            QPushButton {{
                background-color: {surface};
                color: {text_dim};
                border: 1px solid {border};
                border-radius: 4px;
                padding: 4px 10px;
                font-size: 12px;
            }}
            QPushButton:hover {{
                color: {text};
                background-color: {c["button_hover"]};
            }}
            QPushButton::menu-indicator {{
                width: 0px;
            }}
            {get_scrollbar_style(self._theme)}
            QMenu {{
                background-color: {surface};
                border: 1px solid {border};
                border-radius: 6px;
                padding: 2px;
            }}
            QMenu::item {{
                color: {text};
                padding: 5px 16px;
                border-radius: 4px;
                font-size: 12px;
            }}
            QMenu::item:selected {{
                background-color: {accent};
                color: white;
            }}
        """)
        
        # Force background color on scroll area using palette
        palette = self._scroll_area.palette()
        bg_color = QtGui.QColor(bg)
        palette.setColor(QtGui.QPalette.ColorRole.Window, bg_color)
        palette.setColor(QtGui.QPalette.ColorRole.Base, bg_color)
        self._scroll_area.setPalette(palette)
        self._scroll_area.viewport().setPalette(palette)
        self._message_container.setPalette(palette)
        
        # Update child widgets
        self._typing_indicator.set_theme(self._theme)
        
        if hasattr(self, '_tab_bar'):
            self._tab_bar.set_theme(self._theme)
        
        # Update changes panel theme
        if hasattr(self, '_changes_panel'):
            self._changes_panel.set_theme(self._theme)
        
        # Update mention popup theme
        if hasattr(self, '_mention_popup'):
            self._mention_popup.set_theme(self._theme)
        
        # Update topology diff theme
        if hasattr(self, '_topology_diff'):
            self._topology_diff.set_theme(self._theme)
        
        # Update existing bubbles and widgets
        for i in range(self._message_layout.count() - 1):  # -1 for stretch
            item = self._message_layout.itemAt(i)
            if item and item.widget():
                widget = item.widget()
                if hasattr(widget, 'set_theme'):
                    widget.set_theme(self._theme)
    
    def set_theme(self, theme: str):
        """Set theme (light/dark)"""
        self._theme = theme
        self._apply_theme()
    
    def _add_message_widget(self, widget: QtWidgets.QWidget):
        """Add a widget to the message area"""
        # Insert before the stretch
        self._message_layout.insertWidget(self._message_layout.count() - 1, widget)
        
        # Scroll to bottom
        QtCore.QTimer.singleShot(50, self._scroll_to_bottom)
    
    def _scroll_to_bottom(self):
        """Scroll to bottom of messages if auto-scroll is enabled"""
        if self._auto_scroll:
            scrollbar = self._scroll_area.verticalScrollBar()
            scrollbar.setValue(scrollbar.maximum())
    
    def _on_scroll_changed(self, value):
        """Handle scroll position changes for scroll lock feature"""
        scrollbar = self._scroll_area.verticalScrollBar()
        max_value = scrollbar.maximum()
        
        # Check if user scrolled near the bottom
        if max_value - value <= self._scroll_threshold:
            self._auto_scroll = True
        else:
            # User scrolled up, disable auto-scroll
            self._auto_scroll = False
    
    def _force_scroll_to_bottom(self):
        """Force scroll to bottom regardless of scroll lock state"""
        scrollbar = self._scroll_area.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
        self._auto_scroll = True
    
    def _send_message(self):
        """Handle send - user input display is subtle, not a bubble"""
        message = self._input_field.toPlainText().strip()
        if message and not self._is_streaming:
            # Add user message with subtle styling
            user_block = UserInputBlock(message, theme=self._theme)
            self._add_message_widget(user_block)
            
            # Clear input and emit signal
            self._input_field.clear()
            self.message_sent.emit(message)
            
            # Show typing indicator
            self.show_typing_indicator()
    
    def _on_stop(self):
        """Handle stop button"""
        self.stop_requested.emit()
        self.hide_typing_indicator()
        self.set_input_enabled(True)
    
    def _on_cancel(self):
        """Handle cancel button on progress bar"""
        self._on_stop()
        self.hide_progress()
    
    # ========== Public API ==========
    
    def show_typing_indicator(self):
        """Show the typing indicator"""
        self._typing_indicator.setVisible(True)
        self._typing_indicator.start()
        self._is_streaming = True
        self._send_btn.setVisible(False)
        self._stop_btn.setVisible(True)
    
    def hide_typing_indicator(self):
        """Hide the typing indicator"""
        self._typing_indicator.stop()
        self._typing_indicator.setVisible(False)
        self._is_streaming = False
        self._send_btn.setVisible(True)
        self._stop_btn.setVisible(False)
    
    def append_ai_message(self, message: str):
        """Add an AI response - just flowing text, no bubble"""
        self.hide_typing_indicator()
        block = ContentBlock(message, theme=self._theme)
        self._add_message_widget(block)
        self._current_content_block = None
    
    def start_ai_message(self):
        """Start a new AI message for streaming - no bubble"""
        self.hide_typing_indicator()
        block = ContentBlock("", theme=self._theme)
        block.set_streaming(True)
        self._add_message_widget(block)
        self._current_content_block = block
        return block
    
    def append_ai_chunk(self, chunk: str):
        """Append text to the current streaming AI message"""
        if self._current_content_block:
            self._current_content_block.append_text(chunk)
            self._scroll_to_bottom()
    
    def finish_ai_message(self):
        """Finish the current streaming AI message"""
        if self._current_content_block:
            self._current_content_block.set_streaming(False)
            self._current_content_block = None
    
    def append_status_message(self, message: str):
        """Add a status message - just dimmer text"""
        block = ContentBlock(message, theme=self._theme)
        self._add_message_widget(block)
    
    def append_error_message(self, message: str):
        """Add an error message"""
        self.hide_typing_indicator()
        block = ContentBlock(f"Error: {message}", theme=self._theme)
        self._add_message_widget(block)
    
    def add_tool_panel(self, tool_name: str, params: dict = None) -> ToolPanel:
        """Add a tool execution panel and return it"""
        panel = ToolPanel(tool_name, params, theme=self._theme)
        self._add_message_widget(panel)
        self._tool_panels.append(panel)
        return panel
    
    def add_topology_result(self, title: str, devices: list) -> 'TopologyResultCard':
        """
        Add a compact topology result card showing created devices.
        
        :param title: Header text (e.g., "Topology Created")
        :param devices: List of device dicts with 'name', 'type', 'x', 'y'
        :return: TopologyResultCard widget
        """
        from .ai.widgets import TopologyResultCard
        card = TopologyResultCard(title=title, devices=devices, theme=self._theme)
        self._add_message_widget(card)
        return card
    
    # ========== Thinking Panel API ==========
    
    def show_thinking_panel(self) -> ThinkingPanel:
        """Show the thinking panel and return it for streaming"""
        self.hide_typing_indicator()
        
        # Create new thinking panel if needed
        self._thinking_panel = ThinkingPanel(theme=self._theme)
        self._add_message_widget(self._thinking_panel)
        self._thinking_panel.start_thinking()
        
        return self._thinking_panel
    
    def append_thinking_chunk(self, chunk: str):
        """Append text to the current thinking panel"""
        if self._thinking_panel:
            self._thinking_panel.append_text(chunk)
            self._scroll_to_bottom()
    
    def finish_thinking(self, summary: str = None):
        """Finish the current thinking panel with optional summary"""
        if self._thinking_panel:
            self._thinking_panel.finish_thinking(summary)
            self._thinking_panel = None
    
    # ========== Agent Flow API ==========
    
    def create_agent_flow(self, title: str = "") -> AgentFlowWidget:
        """
        Create and show an agent flow widget for Cursor-style agent UX.
        
        The agent flow widget orchestrates:
        - Build header with task title
        - Todo progress tracking
        - Thinking panel with summary overlay
        - File change blocks with green/red tints
        - Exploring sections with collapse/expand
        - Progress bar with status
        - Files panel with Stop/Review buttons
        
        :param title: Task/project title
        :return: AgentFlowWidget for controlling the flow
        """
        self.hide_typing_indicator()
        
        flow = AgentFlowWidget(theme=self._theme)
        if title:
            flow.set_title(title)
        
        # Connect signals
        flow.stop_requested.connect(self.stop_requested.emit)
        flow.review_requested.connect(self._on_review_changes)
        
        self._add_message_widget(flow)
        return flow
    
    def add_file_change_block(self, filename: str, change_type: str = "new",
                              lines_added: int = 0, lines_removed: int = 0,
                              preview_lines: list = None) -> FileChangeBlock:
        """
        Add a file change block to show file modifications.
        
        :param filename: Name of the file
        :param change_type: "new", "modified", or "deleted"
        :param lines_added: Number of lines added
        :param lines_removed: Number of lines removed
        :param preview_lines: List of preview code lines
        :return: FileChangeBlock widget
        """
        # Map string to enum
        type_map = {
            "new": FileChangeType.NEW,
            "modified": FileChangeType.MODIFIED,
            "deleted": FileChangeType.DELETED
        }
        fc_type = type_map.get(change_type, FileChangeType.NEW)
        
        file_change = FileChange(
            filename=filename,
            change_type=fc_type,
            lines_added=lines_added,
            lines_removed=lines_removed,
            preview_lines=preview_lines
        )
        
        block = FileChangeBlock(file_change, theme=self._theme)
        self._add_message_widget(block)
        return block
    
    def add_exploring_section(self, title: str = "Exploring",
                               summary: str = "", content: str = "") -> ExploringSection:
        """
        Add a collapsible exploring section.
        
        :param title: Section title (e.g., "Exploring", "Planning")
        :param summary: Summary text shown when collapsed
        :param content: Full content shown when expanded
        :return: ExploringSection widget
        """
        section = ExploringSection(title=title, theme=self._theme)
        if summary:
            section.set_summary(summary)
        if content:
            section.set_content(content)
        
        self._add_message_widget(section)
        return section
    
    def add_compact_todo_header(self, tasks: list = None) -> CompactTodoHeader:
        """
        Add a compact todo progress header.
        
        :param tasks: List of Task objects
        :return: CompactTodoHeader widget
        """
        header = CompactTodoHeader(theme=self._theme)
        if tasks:
            for task in tasks:
                header.add_task(task)
        
        self._add_message_widget(header)
        return header
    
    def show_files_panel(self, file_count: int = 0) -> FilesPanel:
        """
        Show the Cursor-style files panel at the bottom.
        
        :param file_count: Number of files changed
        :return: FilesPanel widget
        """
        # Create or get existing files panel
        if not hasattr(self, '_files_panel') or self._files_panel is None:
            self._files_panel = FilesPanel(theme=self._theme)
            self._files_panel.stop_requested.connect(self.stop_requested.emit)
            self._files_panel.review_requested.connect(self._on_review_changes)
            
            # Add to layout before input area
            container = self.widget()
            if container:
                layout = container.layout()
                # Insert before the last widget (input area)
                layout.insertWidget(layout.count() - 1, self._files_panel)
        
        self._files_panel.set_file_count(file_count)
        self._files_panel.setVisible(True)
        return self._files_panel
    
    def hide_files_panel(self):
        """Hide the files panel"""
        if hasattr(self, '_files_panel') and self._files_panel:
            self._files_panel.setVisible(False)
    
    def show_progress_status(self, progress: int = 0, status: str = "") -> ProgressStatusBar:
        """
        Show a Cursor-style progress bar with status text.
        
        :param progress: Progress value (0-100)
        :param status: Status text (e.g., "Planning next moves")
        :return: ProgressStatusBar widget
        """
        if not hasattr(self, '_progress_status') or self._progress_status is None:
            self._progress_status = ProgressStatusBar(theme=self._theme)
            self._add_message_widget(self._progress_status)
        
        self._progress_status.set_progress(progress)
        if status:
            self._progress_status.set_status(status)
        self._progress_status.setVisible(True)
        return self._progress_status
    
    def hide_progress_status(self):
        """Hide the progress status bar"""
        if hasattr(self, '_progress_status') and self._progress_status:
            self._progress_status.setVisible(False)
    
    def show_progress(self, message: str = "Processing...", value: int = 0, maximum: int = 100):
        """Show progress bar"""
        self._progress_label.setText(message)
        self._progress.setMaximum(maximum)
        self._progress.setValue(value)
        self._progress_bar.setVisible(True)
    
    def update_progress(self, value: int, message: str = None):
        """Update progress bar"""
        self._progress.setValue(value)
        if message:
            self._progress_label.setText(message)
    
    def hide_progress(self):
        """Hide progress bar"""
        self._progress_bar.setVisible(False)
    
    def clear_history(self):
        """Clear all messages"""
        # Remove all widgets except the stretch
        while self._message_layout.count() > 1:
            item = self._message_layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
        
        self._tool_panels.clear()
        self._add_welcome_message()
    
    def set_input_enabled(self, enabled: bool):
        """Enable or disable input controls"""
        self._input_field.setEnabled(enabled)
        self._send_btn.setEnabled(enabled)
        if enabled:
            self._input_field.setFocus()
    
    # ========== Mention Popup API ==========
    
    def _on_mention_triggered(self, query: str, position: QtCore.QPoint):
        """Handle @ mention being typed"""
        self._mention_popup.show_for_query(query, position)
    
    def _on_mention_query_changed(self, query: str):
        """Handle mention query text changing"""
        self._mention_popup.update_query(query)
    
    def _on_mention_cancelled(self):
        """Handle mention being cancelled"""
        self._mention_popup.hide()
    
    def _on_mention_selected(self, mention_text: str, item):
        """Handle mention being selected from popup"""
        self._input_field.insert_mention(mention_text)
        self._mention_popup.hide()
    
    def _on_mention_popup_closed(self):
        """Handle popup being closed without selection"""
        self._input_field.cancel_mention()
    
    def set_mention_items(self, items):
        """Set items available for @ mention autocomplete"""
        self._mention_popup.set_items(items)
    
    def update_mention_items_from_topology(self, topology):
        """Update mention items from current topology"""
        self._mention_popup.add_items_from_topology(topology)
    
    def insert_mention_text(self, text: str):
        """
        Insert text at cursor position in input field.
        
        Used to add @mentions from canvas clicks without sending.
        
        :param text: Text to insert (e.g., "@R1" or "@R1 @R2")
        """
        cursor = self._input_field.textCursor()
        cursor.insertText(text + " ")
        self._input_field.setTextCursor(cursor)
        self._input_field.setFocus()
        
        # Show the chat dock if hidden
        self.show()
        self.raise_()
    
    # ========== Topology Preview API ==========
    
    def show_topology_preview(self, preview_data: dict, existing_nodes=None, existing_links=None):
        """
        Show the topology diff preview.
        
        :param preview_data: Preview data from StagedExecutor
        :param existing_nodes: Current topology nodes
        :param existing_links: Current topology links
        """
        if existing_nodes:
            self._topology_diff.set_existing_topology(existing_nodes, existing_links or [])
        
        self._topology_diff.set_preview_data(preview_data)
        self._topology_diff.setVisible(True)
        
        # Disable input while preview is shown
        self.set_input_enabled(False)
    
    def hide_topology_preview(self):
        """Hide the topology diff preview"""
        self._topology_diff.setVisible(False)
        self._topology_diff.clear()
        self.set_input_enabled(True)
    
    def get_topology_diff_widget(self) -> TopologyDiffWidget:
        """Get the topology diff widget for signal connections"""
        return self._topology_diff
    
    # ========== Selection Context API ==========
    
    def set_selection_context(self, node_names: list):
        """
        Update the selection context badge with selected nodes.
        
        :param node_names: List of selected node names
        """
        if not node_names:
            self._selection_badge.setVisible(False)
            return
        
        # Format the selection text
        if len(node_names) == 1:
            text = f"Selected: {node_names[0]}"
        elif len(node_names) <= 3:
            text = f"Selected: {', '.join(node_names)}"
        else:
            text = f"Selected: {', '.join(node_names[:2])} +{len(node_names) - 2} more"
        
        self._selection_text.setText(text)
        self._selection_badge.setVisible(True)
    
    def clear_selection_context(self):
        """Clear the selection context badge"""
        self._selection_badge.setVisible(False)
    
    # ========== Changes Panel API (Cursor-style) ==========
    
    def show_changes_panel(self, preview_data: dict = None):
        """
        Show the Cursor-style changes panel with pending changes.
        
        :param preview_data: Optional preview data to populate the panel
        """
        if preview_data:
            self._changes_panel.set_changes_from_preview(preview_data)
        self._changes_panel.setVisible(True)
    
    def hide_changes_panel(self):
        """Hide the changes panel"""
        self._changes_panel.setVisible(False)
        self._changes_panel.clear()
    
    def get_changes_panel(self) -> ChangesPanel:
        """Get the changes panel widget for signal connections"""
        return self._changes_panel
    
    # ========== Command Block API (Cursor-style) ==========
    
    def add_command_block(self, commands: list, output: str = "") -> CursorCommandBlock:
        """
        Add a Cursor-style command execution block to the chat.
        
        :param commands: List of command strings that were executed
        :param output: Command output text
        :return: The created command block widget
        """
        block = CursorCommandBlock(
            commands=commands,
            output=output,
            theme=self._theme
        )
        self._add_message_widget(block)
        return block
    
    def add_run_everything_button(self) -> RunEverythingButton:
        """
        Add a "Run Everything" dropdown button to the chat.
        
        :return: The created button widget
        """
        button = RunEverythingButton(theme=self._theme)
        self._add_message_widget(button)
        return button
    
    # ========== Command Approval API (Cursor-style) ==========
    
    def show_command_approval(self, approval_data: dict) -> CommandApprovalWidget:
        """
        Show a Cursor-style command approval widget in the chat.
        
        :param approval_data: Dict with tool_id, tool_name, device, device_os, commands
        :return: The created approval widget
        """
        widget = CommandApprovalWidget(
            tool_id=approval_data.get("tool_id", ""),
            tool_name=approval_data.get("tool_name", ""),
            device_name=approval_data.get("device", ""),
            device_os=approval_data.get("device_os", ""),
            commands=approval_data.get("commands", []),
            params=approval_data.get("params", {}),
            theme=self._theme
        )
        
        # Connect signals
        widget.accepted.connect(self._on_approval_accepted)
        widget.skipped.connect(self._on_approval_skipped)
        widget.blocked.connect(self._on_approval_blocked)
        widget.allowed.connect(self._on_approval_allowed)
        
        # Add to message area
        self._add_message_widget(widget)
        
        # Track active approval widgets
        if not hasattr(self, '_approval_widgets'):
            self._approval_widgets = {}
        self._approval_widgets[approval_data.get("tool_id", "")] = widget
        
        return widget
    
    def _on_approval_accepted(self, tool_id: str):
        """Handle approval accept from widget"""
        self.approval_accepted.emit(tool_id)
        self._remove_approval_widget(tool_id)
    
    def _on_approval_skipped(self, tool_id: str):
        """Handle approval skip from widget"""
        self.approval_skipped.emit(tool_id)
        self._remove_approval_widget(tool_id)
    
    def _on_approval_blocked(self, tool_id: str, scope: str):
        """Handle approval block from widget"""
        self.approval_blocked.emit(tool_id, scope)
        self._remove_approval_widget(tool_id)
    
    def _on_approval_allowed(self, tool_id: str, device_name: str):
        """Handle approval allow device from widget"""
        self.approval_allowed.emit(tool_id, device_name)
        self._remove_approval_widget(tool_id)
    
    def _remove_approval_widget(self, tool_id: str):
        """Remove an approval widget after decision"""
        if hasattr(self, '_approval_widgets') and tool_id in self._approval_widgets:
            widget = self._approval_widgets.pop(tool_id)
            # Optionally hide or remove the widget
            # For now, just leave it as a record of the decision
            widget.setEnabled(False)  # Disable to show it's been handled
    
    def show_batch_approval(self, commands: list) -> BatchApprovalWidget:
        """
        Show a batch approval widget for multiple commands.
        
        :param commands: List of command dicts with tool_id, tool_name, device, commands
        :return: The created batch approval widget
        """
        widget = BatchApprovalWidget(
            commands=commands,
            theme=self._theme
        )
        
        # Connect batch signals
        widget.accept_all.connect(self._on_batch_accept_all)
        widget.skip_all.connect(self._on_batch_skip_all)
        
        # Connect individual widget signals
        for approval_widget in widget.get_approval_widgets():
            approval_widget.accepted.connect(self._on_approval_accepted)
            approval_widget.skipped.connect(self._on_approval_skipped)
            approval_widget.blocked.connect(self._on_approval_blocked)
            approval_widget.allowed.connect(self._on_approval_allowed)
        
        self._add_message_widget(widget)
        return widget
    
    def _on_batch_accept_all(self):
        """Handle accept all from batch widget"""
        # Emit signal for all pending approvals
        if hasattr(self, '_approval_widgets'):
            for tool_id in list(self._approval_widgets.keys()):
                self.approval_accepted.emit(tool_id)
    
    def _on_batch_skip_all(self):
        """Handle skip all from batch widget"""
        # Emit signal for all pending approvals
        if hasattr(self, '_approval_widgets'):
            for tool_id in list(self._approval_widgets.keys()):
                self.approval_skipped.emit(tool_id)
    
    def has_pending_approvals(self) -> bool:
        """Check if there are pending approval widgets"""
        return hasattr(self, '_approval_widgets') and len(self._approval_widgets) > 0
    
    def get_pending_approval_count(self) -> int:
        """Get count of pending approval widgets"""
        return len(self._approval_widgets) if hasattr(self, '_approval_widgets') else 0
    
    # ========== Tab Bar API ==========
    
    def get_active_session_id(self) -> str:
        """Get the currently active session ID"""
        session = self._tab_bar.get_active_session()
        return session.id if session else None
    
    def update_session_title(self, session_id: str, title: str):
        """Update a session's tab title"""
        self._tab_bar.update_session_title(session_id, title)
    
    def get_session_count(self) -> int:
        """Get the number of chat sessions"""
        return self._tab_bar.get_session_count()
