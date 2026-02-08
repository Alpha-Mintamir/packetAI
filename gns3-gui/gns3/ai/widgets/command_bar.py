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
AI Command Bar - Cursor-style Ctrl+K command palette for quick AI actions.

This floating overlay provides:
- Natural language input for network design
- Context-aware quick actions based on selection
- Fuzzy search for templates and devices
- Command history
"""

from typing import List, Dict, Optional, Callable
from enum import Enum

from ...qt import QtWidgets, QtCore, QtGui


class CommandType(Enum):
    """Types of command bar actions"""
    AI_PROMPT = "ai_prompt"  # Send to AI for processing
    QUICK_ACTION = "quick_action"  # Pre-defined quick action
    TEMPLATE = "template"  # Create from template
    RECENT = "recent"  # Recent command
    DEVICE = "device"  # Reference to existing device


class CommandItem:
    """Represents a command bar item"""
    
    def __init__(self, 
                 name: str,
                 command_type: CommandType,
                 description: str = "",
                 icon: str = "",
                 action: Optional[Callable] = None,
                 shortcut: str = ""):
        self.name = name
        self.command_type = command_type
        self.description = description
        self.icon = icon
        self.action = action
        self.shortcut = shortcut
    
    def __repr__(self):
        return f"CommandItem({self.name}, {self.command_type})"


class CommandListItem(QtWidgets.QWidget):
    """Custom widget for command list items with icon, text, and shortcut"""
    
    def __init__(self, item: CommandItem, theme: str = "dark", parent=None):
        super().__init__(parent)
        self.item = item
        self._theme = theme
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(12)
        
        # Icon
        icon_label = QtWidgets.QLabel(self.item.icon or "⚡")
        icon_label.setFixedWidth(24)
        icon_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(icon_label)
        
        # Text container
        text_container = QtWidgets.QVBoxLayout()
        text_container.setSpacing(2)
        
        # Name
        name_label = QtWidgets.QLabel(self.item.name)
        font = name_label.font()
        font.setPointSize(11)
        name_label.setFont(font)
        text_container.addWidget(name_label)
        
        # Description
        if self.item.description:
            desc_label = QtWidgets.QLabel(self.item.description)
            desc_label.setStyleSheet(f"color: {'#8b949e' if self._theme == 'dark' else '#6e7681'};")
            font = desc_label.font()
            font.setPointSize(9)
            desc_label.setFont(font)
            text_container.addWidget(desc_label)
        
        layout.addLayout(text_container)
        layout.addStretch()
        
        # Shortcut badge
        if self.item.shortcut:
            shortcut_label = QtWidgets.QLabel(self.item.shortcut)
            shortcut_label.setStyleSheet(f"""
                background-color: {'#21262d' if self._theme == 'dark' else '#f0f0f0'};
                color: {'#8b949e' if self._theme == 'dark' else '#666'};
                padding: 2px 6px;
                border-radius: 4px;
                font-size: 10px;
            """)
            layout.addWidget(shortcut_label)


class CommandBar(QtWidgets.QFrame):
    """
    Cursor-style command bar for quick AI actions.
    
    Activated with Ctrl+K, provides natural language input with
    contextual quick actions and command history.
    
    Signals:
        command_submitted: Emitted when a command is submitted (text)
        quick_action_triggered: Emitted when a quick action is selected (action_id)
        template_selected: Emitted when a template is selected (template_name)
        closed: Emitted when the command bar is closed
    """
    
    command_submitted = QtCore.Signal(str)  # text
    quick_action_triggered = QtCore.Signal(str)  # action_id
    template_selected = QtCore.Signal(str)  # template_name
    closed = QtCore.Signal()
    
    # Default quick actions
    DEFAULT_QUICK_ACTIONS = [
        CommandItem("Connect selected devices", CommandType.QUICK_ACTION, 
                   "Create links between all selected nodes", "🔗", shortcut="Enter"),
        CommandItem("Configure OSPF", CommandType.QUICK_ACTION,
                   "Setup OSPF routing on selected routers", "🌐"),
        CommandItem("Start all devices", CommandType.QUICK_ACTION,
                   "Power on all nodes in topology", "▶️"),
        CommandItem("Stop all devices", CommandType.QUICK_ACTION,
                   "Power off all nodes in topology", "⏹️"),
        CommandItem("Show topology summary", CommandType.QUICK_ACTION,
                   "Display current network structure", "📊"),
        CommandItem("Run connectivity test", CommandType.QUICK_ACTION,
                   "Test reachability between devices", "🔍"),
        CommandItem("Generate configuration", CommandType.QUICK_ACTION,
                   "Create configs for selected devices", "⚙️"),
        CommandItem("Explain topology", CommandType.QUICK_ACTION,
                   "Get AI explanation of the network", "💡"),
    ]
    
    # Example prompts for inspiration
    EXAMPLE_PROMPTS = [
        "Create 3 routers in a triangle with OSPF",
        "Build a campus network with core, distribution, and access layers",
        "Add a firewall between R1 and the internet",
        "Configure BGP peering between AS100 and AS200",
        "Setup a redundant data center network",
    ]
    
    def __init__(self, parent=None, theme: str = "dark"):
        super().__init__(parent)
        self._theme = theme
        self._quick_actions = self.DEFAULT_QUICK_ACTIONS.copy()
        self._templates: List[CommandItem] = []
        self._recent_commands: List[str] = []
        self._filtered_items: List[CommandItem] = []
        self._selected_nodes: List[str] = []
        self._max_recent = 5
        
        self._setup_ui()
        self._apply_theme()
        self._update_suggestions("")
    
    def _setup_ui(self):
        """Setup the command bar UI"""
        # Window flags for floating overlay
        self.setWindowFlags(
            QtCore.Qt.WindowType.FramelessWindowHint |
            QtCore.Qt.WindowType.Popup
        )
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground)
        
        # Fixed size
        self.setFixedWidth(600)
        self.setMinimumHeight(80)
        self.setMaximumHeight(500)
        
        # Main layout
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Container with rounded corners and shadow
        self._container = QtWidgets.QFrame()
        container_layout = QtWidgets.QVBoxLayout(self._container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(0)
        
        # Header with icon and input
        header = self._create_header()
        container_layout.addWidget(header)
        
        # Separator
        separator = QtWidgets.QFrame()
        separator.setFixedHeight(1)
        separator.setObjectName("separator")
        container_layout.addWidget(separator)
        
        # Context badge (shown when nodes are selected)
        self._context_badge = self._create_context_badge()
        container_layout.addWidget(self._context_badge)
        
        # Suggestions list
        self._suggestions_list = QtWidgets.QListWidget()
        self._suggestions_list.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        self._suggestions_list.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._suggestions_list.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._suggestions_list.itemClicked.connect(self._on_item_clicked)
        self._suggestions_list.itemDoubleClicked.connect(self._on_item_double_clicked)
        container_layout.addWidget(self._suggestions_list)
        
        # Footer hint
        footer = self._create_footer()
        container_layout.addWidget(footer)
        
        main_layout.addWidget(self._container)
        
        # Install event filter for keyboard handling
        self._input_field.installEventFilter(self)
    
    def _create_header(self):
        """Create header with AI icon and input field"""
        header = QtWidgets.QFrame()
        header.setFixedHeight(56)
        layout = QtWidgets.QHBoxLayout(header)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)
        
        # AI icon
        icon_label = QtWidgets.QLabel("✨")
        icon_label.setFixedWidth(24)
        font = icon_label.font()
        font.setPointSize(16)
        icon_label.setFont(font)
        layout.addWidget(icon_label)
        
        # Input field
        self._input_field = QtWidgets.QLineEdit()
        self._input_field.setPlaceholderText("Describe what you want to build...")
        self._input_field.textChanged.connect(self._on_input_changed)
        layout.addWidget(self._input_field)
        
        # Close button
        close_btn = QtWidgets.QPushButton("✕")
        close_btn.setFixedSize(28, 28)
        close_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.hide_command_bar)
        close_btn.setObjectName("closeButton")
        layout.addWidget(close_btn)
        
        return header
    
    def _create_context_badge(self):
        """Create context badge showing selected nodes"""
        badge = QtWidgets.QFrame()
        badge.setVisible(False)
        badge.setObjectName("contextBadge")
        
        layout = QtWidgets.QHBoxLayout(badge)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(8)
        
        icon = QtWidgets.QLabel("📌")
        layout.addWidget(icon)
        
        self._context_label = QtWidgets.QLabel("With selected devices:")
        layout.addWidget(self._context_label)
        
        self._context_devices = QtWidgets.QLabel("")
        self._context_devices.setObjectName("contextDevices")
        layout.addWidget(self._context_devices)
        
        layout.addStretch()
        
        return badge
    
    def _create_footer(self):
        """Create footer with keyboard hints"""
        footer = QtWidgets.QFrame()
        footer.setFixedHeight(36)
        footer.setObjectName("footer")
        
        layout = QtWidgets.QHBoxLayout(footer)
        layout.setContentsMargins(16, 8, 16, 8)
        
        hints = [
            ("↑↓", "Navigate"),
            ("Enter", "Select"),
            ("Esc", "Close"),
        ]
        
        for i, (key, action) in enumerate(hints):
            if i > 0:
                layout.addSpacing(16)
            
            key_label = QtWidgets.QLabel(key)
            key_label.setObjectName("keyHint")
            layout.addWidget(key_label)
            
            action_label = QtWidgets.QLabel(action)
            action_label.setObjectName("actionHint")
            layout.addWidget(action_label)
        
        layout.addStretch()
        
        # Model indicator
        model_label = QtWidgets.QLabel("AI powered")
        model_label.setObjectName("modelHint")
        layout.addWidget(model_label)
        
        return footer
    
    def _apply_theme(self):
        """Apply theme styling"""
        if self._theme == "dark":
            bg_primary = "#0d1117"
            bg_secondary = "#161b22"
            bg_tertiary = "#21262d"
            border_color = "#30363d"
            text_primary = "#e6edf3"
            text_secondary = "#8b949e"
            accent = "#58a6ff"
            accent_ai = "#a855f7"
            hover_bg = "#1f2428"
            selected_bg = "#2d333b"
        else:
            bg_primary = "#ffffff"
            bg_secondary = "#f6f8fa"
            bg_tertiary = "#f0f0f0"
            border_color = "#d0d7de"
            text_primary = "#1f2328"
            text_secondary = "#656d76"
            accent = "#0969da"
            accent_ai = "#8250df"
            hover_bg = "#f3f4f6"
            selected_bg = "#e8f4fd"
        
        self.setStyleSheet(f"""
            CommandBar {{
                background-color: transparent;
            }}
            
            CommandBar > QFrame {{
                background-color: {bg_primary};
                border: 1px solid {border_color};
                border-radius: 12px;
            }}
            
            QFrame#separator {{
                background-color: {border_color};
                border: none;
            }}
            
            QFrame#contextBadge {{
                background-color: {bg_secondary};
                border: none;
                border-bottom: 1px solid {border_color};
            }}
            
            QLabel#contextDevices {{
                color: {accent_ai};
                font-weight: bold;
            }}
            
            QFrame#footer {{
                background-color: {bg_secondary};
                border: none;
                border-top: 1px solid {border_color};
                border-bottom-left-radius: 12px;
                border-bottom-right-radius: 12px;
            }}
            
            QLabel#keyHint {{
                background-color: {bg_tertiary};
                color: {text_secondary};
                padding: 2px 6px;
                border-radius: 4px;
                font-size: 10px;
                font-weight: bold;
            }}
            
            QLabel#actionHint, QLabel#modelHint {{
                color: {text_secondary};
                font-size: 11px;
            }}
            
            QLineEdit {{
                background-color: transparent;
                border: none;
                color: {text_primary};
                font-size: 15px;
                padding: 4px;
            }}
            
            QLineEdit::placeholder {{
                color: {text_secondary};
            }}
            
            QPushButton#closeButton {{
                background-color: transparent;
                border: none;
                color: {text_secondary};
                font-size: 14px;
                border-radius: 14px;
            }}
            
            QPushButton#closeButton:hover {{
                background-color: {bg_tertiary};
                color: {text_primary};
            }}
            
            QListWidget {{
                background-color: transparent;
                border: none;
                outline: none;
            }}
            
            QListWidget::item {{
                background-color: transparent;
                border: none;
                padding: 4px 8px;
                border-radius: 8px;
                margin: 2px 8px;
            }}
            
            QListWidget::item:hover {{
                background-color: {hover_bg};
            }}
            
            QListWidget::item:selected {{
                background-color: {selected_bg};
            }}
            
            QLabel {{
                color: {text_primary};
            }}
        """)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_theme()
        self._update_suggestions(self._input_field.text())
    
    def show_command_bar(self, parent_widget=None):
        """Show the command bar centered on the parent widget"""
        if parent_widget:
            # Center on parent
            parent_rect = parent_widget.geometry()
            parent_center = parent_widget.mapToGlobal(parent_rect.center())
            x = parent_center.x() - self.width() // 2
            y = parent_center.y() - 200  # Position higher up
            self.move(x, y)
        
        self._input_field.clear()
        self._update_suggestions("")
        self.show()
        self._input_field.setFocus()
    
    def hide_command_bar(self):
        """Hide the command bar"""
        self.hide()
        self.closed.emit()
    
    def set_selected_nodes(self, nodes: List[str]):
        """Update the selected nodes context"""
        self._selected_nodes = nodes
        
        if nodes:
            self._context_badge.setVisible(True)
            if len(nodes) <= 3:
                self._context_devices.setText(", ".join(nodes))
            else:
                self._context_devices.setText(f"{', '.join(nodes[:2])} +{len(nodes) - 2} more")
        else:
            self._context_badge.setVisible(False)
        
        self._update_suggestions(self._input_field.text())
    
    def set_templates(self, templates: List[Dict]):
        """Set available templates"""
        self._templates = [
            CommandItem(
                t.get("name", "Unknown"),
                CommandType.TEMPLATE,
                t.get("category", "Template"),
                "📦"
            )
            for t in templates
        ]
    
    def add_recent_command(self, command: str):
        """Add a command to recent history"""
        if command in self._recent_commands:
            self._recent_commands.remove(command)
        self._recent_commands.insert(0, command)
        if len(self._recent_commands) > self._max_recent:
            self._recent_commands.pop()
    
    def _on_input_changed(self, text: str):
        """Handle input text changes"""
        self._update_suggestions(text)
    
    def _update_suggestions(self, query: str):
        """Update the suggestions list based on query"""
        self._suggestions_list.clear()
        self._filtered_items = []
        
        query_lower = query.lower().strip()
        
        # If empty query, show quick actions and recent
        if not query_lower:
            # Recent commands
            if self._recent_commands:
                for cmd in self._recent_commands[:3]:
                    item = CommandItem(cmd, CommandType.RECENT, "Recent command", "🕐")
                    self._add_suggestion_item(item)
            
            # Quick actions
            for action in self._quick_actions[:6]:
                self._add_suggestion_item(action)
            
            # Example prompt hint
            if not self._recent_commands:
                hint_item = CommandItem(
                    "Try: " + self.EXAMPLE_PROMPTS[0],
                    CommandType.AI_PROMPT,
                    "Example prompt",
                    "💡"
                )
                self._add_suggestion_item(hint_item)
        else:
            # Filter quick actions
            for action in self._quick_actions:
                if query_lower in action.name.lower() or query_lower in action.description.lower():
                    self._add_suggestion_item(action)
            
            # Filter templates
            for template in self._templates:
                if query_lower in template.name.lower():
                    self._add_suggestion_item(template)
            
            # Add "Send to AI" option at the top
            ai_item = CommandItem(
                f'Ask AI: "{query}"',
                CommandType.AI_PROMPT,
                "Send this prompt to the AI assistant",
                "✨",
                shortcut="Enter"
            )
            self._filtered_items.insert(0, ai_item)
            
            # Re-render list with AI item at top
            self._suggestions_list.clear()
            for item in self._filtered_items:
                self._add_suggestion_item(item)
        
        # Select first item
        if self._suggestions_list.count() > 0:
            self._suggestions_list.setCurrentRow(0)
        
        # Adjust height
        item_count = min(self._suggestions_list.count(), 8)
        list_height = max(item_count * 56, 56)
        self._suggestions_list.setFixedHeight(list_height)
    
    def _add_suggestion_item(self, item: CommandItem):
        """Add an item to the suggestions list"""
        list_item = QtWidgets.QListWidgetItem()
        list_item.setData(QtCore.Qt.ItemDataRole.UserRole, item)
        list_item.setSizeHint(QtCore.QSize(0, 52))
        
        widget = CommandListItem(item, self._theme)
        
        self._suggestions_list.addItem(list_item)
        self._suggestions_list.setItemWidget(list_item, widget)
        self._filtered_items.append(item)
    
    def _on_item_clicked(self, list_item):
        """Handle item click"""
        self._execute_selected_item()
    
    def _on_item_double_clicked(self, list_item):
        """Handle item double click"""
        self._execute_selected_item()
    
    def _execute_selected_item(self):
        """Execute the currently selected item"""
        current = self._suggestions_list.currentItem()
        if not current:
            return
        
        item: CommandItem = current.data(QtCore.Qt.ItemDataRole.UserRole)
        if not item:
            return
        
        if item.command_type == CommandType.AI_PROMPT:
            # Send the query text to AI
            query = self._input_field.text().strip()
            if query:
                self.add_recent_command(query)
                self.command_submitted.emit(query)
                self.hide_command_bar()
        elif item.command_type == CommandType.RECENT:
            # Use recent command
            self._input_field.setText(item.name)
            self._update_suggestions(item.name)
        elif item.command_type == CommandType.QUICK_ACTION:
            self.quick_action_triggered.emit(item.name)
            self.hide_command_bar()
        elif item.command_type == CommandType.TEMPLATE:
            self.template_selected.emit(item.name)
            self.hide_command_bar()
    
    def eventFilter(self, obj, event):
        """Handle keyboard events"""
        if obj == self._input_field and event.type() == QtCore.QEvent.Type.KeyPress:
            key = event.key()
            
            if key == QtCore.Qt.Key.Key_Escape:
                self.hide_command_bar()
                return True
            elif key == QtCore.Qt.Key.Key_Down:
                self._move_selection(1)
                return True
            elif key == QtCore.Qt.Key.Key_Up:
                self._move_selection(-1)
                return True
            elif key in (QtCore.Qt.Key.Key_Return, QtCore.Qt.Key.Key_Enter):
                self._execute_selected_item()
                return True
        
        return super().eventFilter(obj, event)
    
    def _move_selection(self, direction: int):
        """Move selection up or down"""
        current = self._suggestions_list.currentRow()
        new_row = current + direction
        
        if 0 <= new_row < self._suggestions_list.count():
            self._suggestions_list.setCurrentRow(new_row)
    
    def focusOutEvent(self, event):
        """Handle focus loss"""
        # Delay hide to allow click events to process
        QtCore.QTimer.singleShot(100, self._check_focus)
        super().focusOutEvent(event)
    
    def _check_focus(self):
        """Check if we should hide"""
        if not self.isActiveWindow():
            self.hide_command_bar()
