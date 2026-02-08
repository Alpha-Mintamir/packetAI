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
Cursor-style command execution block.

Exact Cursor design:
+----------------------------------------------------------+
| Ran command: pkill, sleep                   [copy] [expand]|  <- Gray header
+----------------------------------------------------------+
| +------------------------------------------------------+ |
| | $ pkill -f gns3server 2>/dev/null; sleep 1           | |  <- Dark terminal
| +------------------------------------------------------+ |
"""

from typing import List
from enum import Enum

from ...qt import QtWidgets, QtCore, QtGui


class CommandStatus(Enum):
    """Status of command execution"""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    ERROR = "error"


class CursorCommandBlock(QtWidgets.QWidget):
    """
    Cursor-style command execution block.
    
    Structure:
    - Gray header: "Ran command: cmd1, cmd2" with icons
    - Dark terminal box with $ prompt and commands
    """
    
    copy_requested = QtCore.Signal(str)
    
    def __init__(self, commands: List[str], output: str = "",
                 status: CommandStatus = CommandStatus.SUCCESS,
                 theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._commands = commands if isinstance(commands, list) else [commands]
        self._output = output
        self._status = status
        self._theme = theme
        self._expanded = True
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup Cursor-style compact layout"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 6, 0, 6)
        layout.setSpacing(0)
        
        # Header bar: "Ran command: X, Y     [icons]"
        self._header = QtWidgets.QWidget()
        header_layout = QtWidgets.QHBoxLayout(self._header)
        header_layout.setContentsMargins(0, 2, 0, 2)
        header_layout.setSpacing(6)
        
        # Chevron - Cursor-style compact
        self._chevron = QtWidgets.QLabel("▼")
        font = QtGui.QFont()
        font.setPointSize(10)
        self._chevron.setFont(font)
        self._chevron.setFixedWidth(14)
        header_layout.addWidget(self._chevron)
        
        # "Ran command: X, Y" - Cursor-style compact (12px)
        cmd_summary = self._format_command_summary()
        self._title = QtWidgets.QLabel(f"Ran command: {cmd_summary}")
        font = QtGui.QFont()
        font.setPointSize(12)
        self._title.setFont(font)
        header_layout.addWidget(self._title)
        
        header_layout.addStretch()
        
        # Copy button - compact
        self._copy_btn = QtWidgets.QPushButton("⎘")
        self._copy_btn.setFixedSize(24, 24)
        self._copy_btn.setToolTip("Copy")
        self._copy_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._copy_btn.clicked.connect(self._on_copy)
        self._copy_btn.setVisible(False)
        header_layout.addWidget(self._copy_btn)
        
        # Expand button - compact
        self._expand_btn = QtWidgets.QPushButton("↗")
        self._expand_btn.setFixedSize(24, 24)
        self._expand_btn.setToolTip("Expand")
        self._expand_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._expand_btn.setVisible(False)
        header_layout.addWidget(self._expand_btn)
        
        self._header.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._header.mousePressEvent = lambda e: self._toggle_expanded()
        layout.addWidget(self._header)
        
        # Terminal box - Cursor-style
        self._terminal = QtWidgets.QFrame()
        self._terminal.setObjectName("terminalBox")
        terminal_layout = QtWidgets.QVBoxLayout(self._terminal)
        terminal_layout.setContentsMargins(10, 8, 10, 8)
        terminal_layout.setSpacing(2)
        
        # Commands with $ prompt
        for cmd in self._commands:
            cmd_widget = self._create_command_line(cmd)
            terminal_layout.addWidget(cmd_widget)
        
        # Output if any
        if self._output:
            output_label = QtWidgets.QLabel(self._output)
            output_label.setWordWrap(True)
            output_label.setTextInteractionFlags(
                QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
            )
            output_label.setObjectName("terminalOutput")
            terminal_layout.addWidget(output_label)
        
        layout.addWidget(self._terminal)
    
    def _create_command_line(self, cmd: str) -> QtWidgets.QWidget:
        """Create a command line with $ prompt - Cursor-style"""
        widget = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # $ prompt - Cursor-style compact (12px)
        prompt = QtWidgets.QLabel("$ ")
        prompt.setObjectName("prompt")
        font = QtGui.QFont()
        font.setFamily("JetBrains Mono, Consolas, Monaco, monospace")
        font.setPointSize(12)
        prompt.setFont(font)
        layout.addWidget(prompt)
        
        # Command text - Cursor-style compact (12px)
        cmd_label = QtWidgets.QLabel(cmd)
        cmd_label.setObjectName("command")
        cmd_label.setFont(font)
        cmd_label.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
        )
        layout.addWidget(cmd_label)
        
        layout.addStretch()
        
        return widget
    
    def _format_command_summary(self) -> str:
        """Format command names for header"""
        if not self._commands:
            return "none"
        
        names = []
        for cmd in self._commands:
            parts = cmd.strip().split()
            if parts:
                name = parts[0]
                if '/' in name:
                    name = name.split('/')[-1]
                names.append(name)
        
        if len(names) <= 3:
            return ", ".join(names)
        return f"{', '.join(names[:2])}, +{len(names) - 2} more"
    
    def _toggle_expanded(self):
        """Toggle terminal visibility"""
        self._expanded = not self._expanded
        self._terminal.setVisible(self._expanded)
        self._chevron.setText("▼" if self._expanded else "▶")
    
    def _apply_style(self):
        """Apply Cursor-style dark theme with compact styling"""
        if self._theme == "dark":
            header_text = "#6e6e6e"
            chevron = "#6e6e6e"
            terminal_bg = "#1a1a1a"
            terminal_border = "#333333"
            prompt_color = "#569cd6"
            cmd_color = "#dcdcaa"
            output_color = "#d4d4d4"
            btn_color = "#6e6e6e"
        else:
            header_text = "#656d76"
            chevron = "#8b949e"
            terminal_bg = "#f6f8fa"
            terminal_border = "#d0d7de"
            prompt_color = "#0550ae"
            cmd_color = "#795e26"
            output_color = "#1f2328"
            btn_color = "#656d76"
        
        self.setStyleSheet(f"""
            CursorCommandBlock {{
                background: transparent;
            }}
        """)
        
        self._chevron.setStyleSheet(f"color: {chevron};")
        self._title.setStyleSheet(f"color: {header_text};")
        
        self._copy_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: none;
                color: {btn_color};
                font-size: 12px;
            }}
            QPushButton:hover {{
                color: #cccccc;
            }}
        """)
        
        self._expand_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: none;
                color: {btn_color};
                font-size: 12px;
            }}
            QPushButton:hover {{
                color: #cccccc;
            }}
        """)
        
        self._terminal.setStyleSheet(f"""
            QFrame#terminalBox {{
                background-color: {terminal_bg};
                border: 1px solid {terminal_border};
                border-radius: 6px;
            }}
            QLabel#prompt {{
                color: {prompt_color};
            }}
            QLabel#command {{
                color: {cmd_color};
            }}
            QLabel#terminalOutput {{
                color: {output_color};
                padding-top: 6px;
                font-size: 12px;
            }}
        """)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def _on_copy(self):
        """Copy commands to clipboard"""
        text = "\n".join(f"$ {cmd}" for cmd in self._commands)
        clipboard = QtWidgets.QApplication.clipboard()
        clipboard.setText(text)
        self.copy_requested.emit(text)
        
        self._copy_btn.setText("✓")
        QtCore.QTimer.singleShot(1500, lambda: self._copy_btn.setText("⎘"))
    
    def enterEvent(self, event):
        """Show buttons on hover"""
        self._copy_btn.setVisible(True)
        self._expand_btn.setVisible(True)
        super().enterEvent(event)
    
    def leaveEvent(self, event):
        """Hide buttons"""
        self._copy_btn.setVisible(False)
        self._expand_btn.setVisible(False)
        super().leaveEvent(event)
    
    def get_commands(self) -> List[str]:
        """Get commands"""
        return self._commands.copy()


class RunEverythingButton(QtWidgets.QPushButton):
    """
    "Run Everything ▾" dropdown button.
    """
    
    run_all = QtCore.Signal()
    skip_all = QtCore.Signal()
    
    def __init__(self, theme: str = "dark", parent=None):
        super().__init__("Run Everything ▾", parent)
        
        self._theme = theme
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup button with menu"""
        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        
        menu = QtWidgets.QMenu(self)
        
        run_action = menu.addAction("Run All")
        run_action.triggered.connect(self.run_all.emit)
        
        menu.addSeparator()
        
        skip_action = menu.addAction("Skip All")
        skip_action.triggered.connect(self.skip_all.emit)
        
        self.setMenu(menu)
    
    def _apply_style(self):
        """Apply Cursor style"""
        if self._theme == "dark":
            bg = "#2d2d2d"
            text = "#cccccc"
            border = "#3c3c3c"
            hover = "#3c3c3c"
        else:
            bg = "#ffffff"
            text = "#1f2328"
            border = "#d0d7de"
            hover = "#f0f0f0"
        
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg};
                color: {text};
                border: 1px solid {border};
                border-radius: 4px;
                padding: 6px 12px;
                font-size: 12px;
            }}
            QPushButton:hover {{
                background-color: {hover};
            }}
            QPushButton::menu-indicator {{
                width: 0px;
            }}
        """)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
