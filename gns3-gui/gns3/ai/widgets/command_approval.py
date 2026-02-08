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
Cursor-style command approval widget.

Shows command preview with Accept/Skip/Block buttons like Cursor IDE:

+--------------------------------------------------+
| R1 (Cisco IOS)                    [run_command]  |
+--------------------------------------------------+
|   $ ping 192.168.1.1 -c 5                        |
+--------------------------------------------------+
| [Blocked v] [Skip] [Allow R1] [Accept]           |
+--------------------------------------------------+
"""

from typing import List, Optional, Dict, Any
from enum import Enum

from ...qt import QtWidgets, QtCore, QtGui


class ApprovalDecision(Enum):
    """User's decision for a command approval"""
    ACCEPT = "accept"
    SKIP = "skip"
    BLOCK_ONCE = "block_once"
    BLOCK_DEVICE = "block_device"
    BLOCK_TYPE = "block_type"
    ALLOW_DEVICE = "allow_device"


class CommandApprovalWidget(QtWidgets.QFrame):
    """
    Cursor-style command approval widget.
    
    Shows a command preview with device context and action buttons.
    
    Signals:
        accepted: User accepted the command
        skipped: User skipped the command
        blocked: User blocked with (scope: once/device/type)
        allowed: User allowed all commands for this device
    """
    
    accepted = QtCore.Signal(str)  # tool_id
    skipped = QtCore.Signal(str)   # tool_id
    blocked = QtCore.Signal(str, str)  # tool_id, scope
    allowed = QtCore.Signal(str, str)  # tool_id, device_name
    
    def __init__(self, tool_id: str, tool_name: str, 
                 device_name: str, device_os: str,
                 commands: List[str], params: Dict[str, Any] = None,
                 theme: str = "dark", parent=None):
        """
        Initialize the command approval widget.
        
        :param tool_id: Unique tool call ID
        :param tool_name: Name of the tool (e.g., 'run_command')
        :param device_name: Target device name (e.g., 'R1')
        :param device_os: Device OS type (e.g., 'Cisco IOS')
        :param commands: List of commands to execute
        :param params: Full tool parameters
        :param theme: UI theme ('dark' or 'light')
        """
        super().__init__(parent)
        
        self._tool_id = tool_id
        self._tool_name = tool_name
        self._device_name = device_name
        self._device_os = device_os
        self._commands = commands if isinstance(commands, list) else [commands]
        self._params = params or {}
        self._theme = theme
        self._expanded = True
        self._hidden_lines_count = 0
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup Cursor-style approval layout"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(0)
        
        # Header: "R1 (Cisco IOS)                [run_command]"
        self._header = self._create_header()
        layout.addWidget(self._header)
        
        # Command preview box (terminal-style)
        self._command_box = self._create_command_box()
        layout.addWidget(self._command_box)
        
        # Hidden lines indicator (if commands are long)
        self._hidden_indicator = self._create_hidden_indicator()
        layout.addWidget(self._hidden_indicator)
        
        # Action buttons: [Blocked v] [Skip] [Allow R1] [Accept]
        self._button_bar = self._create_button_bar()
        layout.addWidget(self._button_bar)
        
        self.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
    
    def _create_header(self) -> QtWidgets.QWidget:
        """Create the header with device info and tool name"""
        header = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(header)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)
        
        # Device name and OS: "R1 (Cisco IOS)"
        device_text = f"{self._device_name}"
        if self._device_os and self._device_os.lower() != "unknown":
            device_text += f" ({self._device_os})"
        
        self._device_label = QtWidgets.QLabel(device_text)
        font = QtGui.QFont()
        font.setPointSize(13)
        font.setBold(True)
        self._device_label.setFont(font)
        layout.addWidget(self._device_label)
        
        layout.addStretch()
        
        # Tool name badge: "[run_command]"
        self._tool_badge = QtWidgets.QLabel(f"[{self._tool_name}]")
        font = QtGui.QFont()
        font.setPointSize(11)
        font.setFamily("JetBrains Mono, Consolas, Monaco, monospace")
        self._tool_badge.setFont(font)
        layout.addWidget(self._tool_badge)
        
        return header
    
    def _create_command_box(self) -> QtWidgets.QFrame:
        """Create the terminal-style command preview"""
        box = QtWidgets.QFrame()
        box.setObjectName("commandBox")
        layout = QtWidgets.QVBoxLayout(box)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(4)
        
        # Show commands with $ prompt (limit to 5 visible by default)
        visible_commands = self._commands[:5]
        self._hidden_lines_count = max(0, len(self._commands) - 5)
        
        for cmd in visible_commands:
            cmd_line = self._create_command_line(cmd)
            layout.addWidget(cmd_line)
        
        return box
    
    def _create_command_line(self, cmd: str) -> QtWidgets.QWidget:
        """Create a single command line with $ prompt"""
        widget = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # $ prompt
        prompt = QtWidgets.QLabel("$ ")
        prompt.setObjectName("prompt")
        font = QtGui.QFont()
        font.setFamily("JetBrains Mono, Consolas, Monaco, monospace")
        font.setPointSize(12)
        prompt.setFont(font)
        layout.addWidget(prompt)
        
        # Command text
        cmd_label = QtWidgets.QLabel(cmd)
        cmd_label.setObjectName("command")
        cmd_label.setFont(font)
        cmd_label.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
        )
        layout.addWidget(cmd_label)
        
        layout.addStretch()
        
        return widget
    
    def _create_hidden_indicator(self) -> QtWidgets.QWidget:
        """Create hidden lines indicator"""
        widget = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(widget)
        layout.setContentsMargins(12, 4, 12, 4)
        
        self._hidden_label = QtWidgets.QLabel()
        self._hidden_label.setObjectName("hiddenLines")
        font = QtGui.QFont()
        font.setPointSize(11)
        self._hidden_label.setFont(font)
        self._hidden_label.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._hidden_label.mousePressEvent = lambda e: self._toggle_expand()
        layout.addWidget(self._hidden_label)
        
        layout.addStretch()
        
        self._update_hidden_indicator()
        
        return widget
    
    def _update_hidden_indicator(self):
        """Update the hidden lines text"""
        if self._hidden_lines_count > 0 and not self._expanded:
            self._hidden_label.setText(f"▶ {self._hidden_lines_count} hidden lines")
            self._hidden_label.setVisible(True)
        elif self._hidden_lines_count > 0 and self._expanded:
            self._hidden_label.setText(f"▼ {self._hidden_lines_count} more lines shown")
            self._hidden_label.setVisible(True)
        else:
            self._hidden_label.setVisible(False)
    
    def _toggle_expand(self):
        """Toggle showing all commands"""
        self._expanded = not self._expanded
        
        # Rebuild command box with all/fewer commands
        # For simplicity, we just update the indicator
        self._update_hidden_indicator()
    
    def _create_button_bar(self) -> QtWidgets.QWidget:
        """Create the action buttons bar"""
        bar = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(bar)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)
        
        # Blocked button with dropdown
        self._blocked_btn = QtWidgets.QPushButton("Blocked ▾")
        self._blocked_btn.setObjectName("blockedBtn")
        self._blocked_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._blocked_btn.setFixedHeight(32)
        
        # Blocked dropdown menu
        blocked_menu = QtWidgets.QMenu(self._blocked_btn)
        
        block_once_action = blocked_menu.addAction("Block once")
        block_once_action.triggered.connect(lambda: self._on_blocked("once"))
        
        block_type_action = blocked_menu.addAction(f"Block '{self._tool_name}' commands")
        block_type_action.triggered.connect(lambda: self._on_blocked("type"))
        
        block_device_action = blocked_menu.addAction(f"Block all commands to {self._device_name}")
        block_device_action.triggered.connect(lambda: self._on_blocked("device"))
        
        self._blocked_btn.setMenu(blocked_menu)
        layout.addWidget(self._blocked_btn)
        
        # Skip button
        self._skip_btn = QtWidgets.QPushButton("Skip")
        self._skip_btn.setObjectName("skipBtn")
        self._skip_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._skip_btn.setFixedHeight(32)
        self._skip_btn.clicked.connect(self._on_skip)
        layout.addWidget(self._skip_btn)
        
        layout.addStretch()
        
        # Allow [device] button
        self._allow_btn = QtWidgets.QPushButton(f"Allow {self._device_name}/")
        self._allow_btn.setObjectName("allowBtn")
        self._allow_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._allow_btn.setFixedHeight(32)
        self._allow_btn.clicked.connect(self._on_allow)
        layout.addWidget(self._allow_btn)
        
        # Accept button (highlighted)
        self._accept_btn = QtWidgets.QPushButton("Accept")
        self._accept_btn.setObjectName("acceptBtn")
        self._accept_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._accept_btn.setFixedHeight(32)
        self._accept_btn.clicked.connect(self._on_accept)
        layout.addWidget(self._accept_btn)
        
        return bar
    
    def _on_accept(self):
        """Handle accept button click"""
        self.accepted.emit(self._tool_id)
    
    def _on_skip(self):
        """Handle skip button click"""
        self.skipped.emit(self._tool_id)
    
    def _on_blocked(self, scope: str):
        """Handle blocked button click"""
        self.blocked.emit(self._tool_id, scope)
    
    def _on_allow(self):
        """Handle allow device button click"""
        self.allowed.emit(self._tool_id, self._device_name)
    
    def _apply_style(self):
        """Apply Cursor-style theme"""
        if self._theme == "dark":
            bg = "#252526"
            header_bg = "#2d2d2d"
            text = "#cccccc"
            text_dim = "#8b8b8b"
            border = "#3c3c3c"
            cmd_bg = "#1a1a1a"
            cmd_border = "#333333"
            prompt_color = "#569cd6"
            cmd_color = "#dcdcaa"
            btn_bg = "#2d2d2d"
            btn_border = "#3c3c3c"
            btn_hover = "#3c3c3c"
            accept_bg = "#0e639c"
            accept_hover = "#1177bb"
            blocked_bg = "#5a1d1d"
            blocked_hover = "#6b2626"
            badge_color = "#858585"
        else:
            bg = "#ffffff"
            header_bg = "#f6f8fa"
            text = "#1f2328"
            text_dim = "#656d76"
            border = "#d0d7de"
            cmd_bg = "#f6f8fa"
            cmd_border = "#d0d7de"
            prompt_color = "#0550ae"
            cmd_color = "#795e26"
            btn_bg = "#ffffff"
            btn_border = "#d0d7de"
            btn_hover = "#f0f0f0"
            accept_bg = "#0969da"
            accept_hover = "#0860ca"
            blocked_bg = "#cf222e"
            blocked_hover = "#a40e26"
            badge_color = "#656d76"
        
        self.setStyleSheet(f"""
            CommandApprovalWidget {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 8px;
            }}
        """)
        
        # Header styling
        self._header.setStyleSheet(f"""
            background-color: {header_bg};
            border-bottom: 1px solid {border};
            border-top-left-radius: 8px;
            border-top-right-radius: 8px;
        """)
        self._device_label.setStyleSheet(f"color: {text}; background: transparent;")
        self._tool_badge.setStyleSheet(f"color: {badge_color}; background: transparent;")
        
        # Command box styling
        self._command_box.setStyleSheet(f"""
            QFrame#commandBox {{
                background-color: {cmd_bg};
                border: none;
            }}
            QLabel#prompt {{
                color: {prompt_color};
                background: transparent;
            }}
            QLabel#command {{
                color: {cmd_color};
                background: transparent;
            }}
        """)
        
        # Hidden indicator styling
        self._hidden_label.setStyleSheet(f"""
            color: {text_dim};
            background: transparent;
        """)
        
        # Button bar styling
        self._button_bar.setStyleSheet(f"""
            background-color: {header_bg};
            border-top: 1px solid {border};
            border-bottom-left-radius: 8px;
            border-bottom-right-radius: 8px;
        """)
        
        # Button styles
        btn_style = f"""
            QPushButton {{
                background-color: {btn_bg};
                color: {text};
                border: 1px solid {btn_border};
                border-radius: 4px;
                padding: 4px 12px;
                font-size: 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {btn_hover};
            }}
            QPushButton::menu-indicator {{
                width: 0px;
            }}
        """
        
        self._skip_btn.setStyleSheet(btn_style)
        self._allow_btn.setStyleSheet(btn_style)
        
        # Blocked button (red tint)
        self._blocked_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {blocked_bg};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 4px 12px;
                font-size: 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {blocked_hover};
            }}
            QPushButton::menu-indicator {{
                width: 0px;
            }}
        """)
        
        # Accept button (blue, highlighted)
        self._accept_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {accept_bg};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 4px 16px;
                font-size: 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {accept_hover};
            }}
        """)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def get_tool_id(self) -> str:
        """Get the tool ID"""
        return self._tool_id
    
    def get_device_name(self) -> str:
        """Get the device name"""
        return self._device_name
    
    def get_commands(self) -> List[str]:
        """Get the commands"""
        return self._commands.copy()


class BatchApprovalWidget(QtWidgets.QFrame):
    """
    Widget for batch command approval.
    
    Shows multiple commands with "Accept All" / "Skip All" options.
    """
    
    accept_all = QtCore.Signal()
    skip_all = QtCore.Signal()
    
    def __init__(self, commands: List[Dict[str, Any]], theme: str = "dark", parent=None):
        """
        Initialize batch approval widget.
        
        :param commands: List of command dicts with {tool_id, tool_name, device, commands}
        :param theme: UI theme
        """
        super().__init__(parent)
        
        self._commands = commands
        self._theme = theme
        self._approval_widgets = []
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup batch approval layout"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        
        # Header with count
        header = QtWidgets.QWidget()
        header_layout = QtWidgets.QHBoxLayout(header)
        header_layout.setContentsMargins(12, 8, 12, 8)
        
        count_label = QtWidgets.QLabel(f"{len(self._commands)} commands pending approval")
        font = QtGui.QFont()
        font.setPointSize(13)
        font.setBold(True)
        count_label.setFont(font)
        header_layout.addWidget(count_label)
        
        header_layout.addStretch()
        
        # Skip All button
        skip_all_btn = QtWidgets.QPushButton("Skip All")
        skip_all_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        skip_all_btn.clicked.connect(self.skip_all.emit)
        header_layout.addWidget(skip_all_btn)
        
        # Accept All button
        accept_all_btn = QtWidgets.QPushButton("Accept All")
        accept_all_btn.setObjectName("acceptAllBtn")
        accept_all_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        accept_all_btn.clicked.connect(self.accept_all.emit)
        header_layout.addWidget(accept_all_btn)
        
        layout.addWidget(header)
        
        # Scroll area for individual commands
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        
        container = QtWidgets.QWidget()
        container_layout = QtWidgets.QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(8)
        
        for cmd_data in self._commands:
            widget = CommandApprovalWidget(
                tool_id=cmd_data.get("tool_id", ""),
                tool_name=cmd_data.get("tool_name", ""),
                device_name=cmd_data.get("device", ""),
                device_os=cmd_data.get("device_os", ""),
                commands=cmd_data.get("commands", []),
                theme=self._theme
            )
            self._approval_widgets.append(widget)
            container_layout.addWidget(widget)
        
        container_layout.addStretch()
        scroll.setWidget(container)
        layout.addWidget(scroll)
        
        self.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
    
    def _apply_style(self):
        """Apply theme"""
        if self._theme == "dark":
            bg = "#1e1e1e"
            border = "#3c3c3c"
        else:
            bg = "#ffffff"
            border = "#d0d7de"
        
        self.setStyleSheet(f"""
            BatchApprovalWidget {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: 8px;
            }}
        """)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
        for widget in self._approval_widgets:
            widget.set_theme(theme)
    
    def get_approval_widgets(self) -> List[CommandApprovalWidget]:
        """Get all approval widgets"""
        return self._approval_widgets.copy()
