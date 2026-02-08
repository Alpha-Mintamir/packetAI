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
Beautiful terminal output widget for displaying console command results

Features:
- Syntax highlighting for network CLI output
- Vendor/OS indicator with icon
- Collapsible command sections
- Live output streaming
- Copy to clipboard
- Dark/light theme support
"""

import re
from datetime import datetime
from enum import Enum

from ...qt import QtWidgets, QtCore, QtGui

from ..vendor_detection import VendorOS


class TerminalTheme(Enum):
    """Terminal color themes"""
    DARK = "dark"
    LIGHT = "light"
    SOLARIZED_DARK = "solarized_dark"
    MONOKAI = "monokai"


# Theme color definitions
THEMES = {
    TerminalTheme.DARK: {
        "background": "#1E1E1E",
        "foreground": "#D4D4D4",
        "prompt": "#569CD6",
        "command": "#DCDCAA",
        "output": "#D4D4D4",
        "error": "#F44747",
        "success": "#4EC9B0",
        "warning": "#CE9178",
        "keyword": "#C586C0",
        "number": "#B5CEA8",
        "interface": "#9CDCFE",
        "ip_address": "#4FC1FF",
        "border": "#3C3C3C",
        "header_bg": "#252526",
        "selection": "#264F78",
    },
    TerminalTheme.LIGHT: {
        "background": "#FFFFFF",
        "foreground": "#333333",
        "prompt": "#0000FF",
        "command": "#795E26",
        "output": "#333333",
        "error": "#D32F2F",
        "success": "#2E7D32",
        "warning": "#F57C00",
        "keyword": "#AF00DB",
        "number": "#098658",
        "interface": "#001080",
        "ip_address": "#0070C1",
        "border": "#E0E0E0",
        "header_bg": "#F5F5F5",
        "selection": "#ADD6FF",
    },
    TerminalTheme.MONOKAI: {
        "background": "#272822",
        "foreground": "#F8F8F2",
        "prompt": "#66D9EF",
        "command": "#A6E22E",
        "output": "#F8F8F2",
        "error": "#F92672",
        "success": "#A6E22E",
        "warning": "#FD971F",
        "keyword": "#F92672",
        "number": "#AE81FF",
        "interface": "#66D9EF",
        "ip_address": "#E6DB74",
        "border": "#3E3D32",
        "header_bg": "#1E1F1C",
        "selection": "#49483E",
    },
    TerminalTheme.SOLARIZED_DARK: {
        "background": "#002B36",
        "foreground": "#839496",
        "prompt": "#268BD2",
        "command": "#B58900",
        "output": "#839496",
        "error": "#DC322F",
        "success": "#859900",
        "warning": "#CB4B16",
        "keyword": "#D33682",
        "number": "#2AA198",
        "interface": "#6C71C4",
        "ip_address": "#268BD2",
        "border": "#073642",
        "header_bg": "#073642",
        "selection": "#073642",
    },
}


# Vendor icons (unicode symbols)
VENDOR_ICONS = {
    VendorOS.CISCO_IOS: "⚡",
    VendorOS.CISCO_IOSXE: "⚡",
    VendorOS.CISCO_NXOS: "⚡",
    VendorOS.JUNIPER_JUNOS: "🌲",
    VendorOS.ARISTA_EOS: "🦅",
    VendorOS.MIKROTIK_ROUTEROS: "🔧",
    VendorOS.VYOS: "🐧",
    VendorOS.LINUX_GENERIC: "🐧",
    VendorOS.VPCS: "💻",
    VendorOS.FORTINET_FORTIOS: "🛡️",
    VendorOS.UNKNOWN: "📟",
}

VENDOR_COLORS = {
    VendorOS.CISCO_IOS: "#00BCEB",
    VendorOS.CISCO_IOSXE: "#00BCEB",
    VendorOS.CISCO_NXOS: "#00BCEB",
    VendorOS.JUNIPER_JUNOS: "#84BD00",
    VendorOS.ARISTA_EOS: "#5C913B",
    VendorOS.MIKROTIK_ROUTEROS: "#E22A29",
    VendorOS.VYOS: "#4A90D9",
    VendorOS.LINUX_GENERIC: "#FCC624",
    VendorOS.VPCS: "#808080",
    VendorOS.FORTINET_FORTIOS: "#EE3124",
    VendorOS.UNKNOWN: "#808080",
}


class TerminalSyntaxHighlighter(QtGui.QSyntaxHighlighter):
    """
    Syntax highlighter for network CLI output
    
    Highlights:
    - IP addresses and subnets
    - Interface names (e.g., GigabitEthernet0/0, eth0)
    - Status keywords (up, down, administratively down)
    - Numbers and metrics
    - Error messages
    """
    
    def __init__(self, document, theme: TerminalTheme = TerminalTheme.DARK):
        super().__init__(document)
        self._theme = theme
        self._colors = THEMES[theme]
        self._setup_rules()
    
    def set_theme(self, theme: TerminalTheme):
        """Change the syntax highlighting theme"""
        self._theme = theme
        self._colors = THEMES[theme]
        self._setup_rules()
        self.rehighlight()
    
    def _setup_rules(self):
        """Setup highlighting rules"""
        self._rules = []
        
        # IP addresses (IPv4)
        ip_format = QtGui.QTextCharFormat()
        ip_format.setForeground(QtGui.QColor(self._colors["ip_address"]))
        ip_format.setFontWeight(QtGui.QFont.Weight.Bold)
        self._rules.append((
            r'\b(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)(?:/\d{1,2})?\b',
            ip_format
        ))
        
        # Interface names (Cisco style)
        intf_format = QtGui.QTextCharFormat()
        intf_format.setForeground(QtGui.QColor(self._colors["interface"]))
        self._rules.append((
            r'\b(?:GigabitEthernet|FastEthernet|Ethernet|Serial|Loopback|Vlan|Port-channel|Tunnel|BVI|Dialer|Virtual-Template|ATM|POS)\d+(?:/\d+)*(?:\.\d+)?\b',
            intf_format
        ))
        
        # Interface names (short form)
        self._rules.append((
            r'\b(?:Gi|Fa|Eth?|Se|Lo|Vl|Po|Tu)\d+(?:/\d+)*(?:\.\d+)?\b',
            intf_format
        ))
        
        # Linux interface names
        self._rules.append((
            r'\b(?:eth|ens|enp|eno|em|wlan|wlp|br|docker|veth|virbr|tun|tap)\d+\b',
            intf_format
        ))
        
        # Status keywords - up/success
        success_format = QtGui.QTextCharFormat()
        success_format.setForeground(QtGui.QColor(self._colors["success"]))
        success_format.setFontWeight(QtGui.QFont.Weight.Bold)
        self._rules.append((
            r'\b(?:up|UP|connected|FULL|established|Established|active|enabled|online|reachable)\b',
            success_format
        ))
        
        # Status keywords - down/error
        error_format = QtGui.QTextCharFormat()
        error_format.setForeground(QtGui.QColor(self._colors["error"]))
        error_format.setFontWeight(QtGui.QFont.Weight.Bold)
        self._rules.append((
            r'\b(?:down|DOWN|disconnected|administratively|err-disabled|failed|unreachable|offline|INIT|ATTEMPT)\b',
            error_format
        ))
        
        # Error messages
        self._rules.append((
            r'%.*(?:Invalid|Error|failed|denied|Incomplete|Ambiguous|Unknown).*',
            error_format
        ))
        
        # Warning keywords
        warn_format = QtGui.QTextCharFormat()
        warn_format.setForeground(QtGui.QColor(self._colors["warning"]))
        self._rules.append((
            r'\b(?:warning|Warning|WARNING|notconnect|disabled|blocked)\b',
            warn_format
        ))
        
        # Numbers and metrics
        num_format = QtGui.QTextCharFormat()
        num_format.setForeground(QtGui.QColor(self._colors["number"]))
        self._rules.append((
            r'\b\d+(?:\.\d+)?(?:\s*(?:ms|sec|min|hr|bytes|packets|Kbps|Mbps|Gbps))?\b',
            num_format
        ))
        
        # Keywords
        kw_format = QtGui.QTextCharFormat()
        kw_format.setForeground(QtGui.QColor(self._colors["keyword"]))
        kw_format.setFontWeight(QtGui.QFont.Weight.Bold)
        self._rules.append((
            r'\b(?:router|Router|switch|Switch|interface|Interface|protocol|Protocol|area|Area|neighbor|Neighbor|route|Route|network|Network|ospf|OSPF|bgp|BGP|eigrp|EIGRP|rip|RIP|vlan|VLAN|trunk|Trunk|access|Access)\b',
            kw_format
        ))
        
        # MAC addresses
        mac_format = QtGui.QTextCharFormat()
        mac_format.setForeground(QtGui.QColor(self._colors["interface"]))
        self._rules.append((
            r'\b(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}\b',
            mac_format
        ))
        self._rules.append((
            r'\b(?:[0-9a-fA-F]{4}\.){2}[0-9a-fA-F]{4}\b',
            mac_format
        ))
    
    def highlightBlock(self, text):
        """Apply highlighting rules to a block of text"""
        for pattern, fmt in self._rules:
            for match in re.finditer(pattern, text):
                self.setFormat(match.start(), match.end() - match.start(), fmt)


class CommandBlock(QtWidgets.QFrame):
    """
    Cursor-style command block showing a single command and its output.
    
    Clean, minimal design with:
    - Subtle header with command
    - Dark terminal-style output area
    - Hover-reveal copy button
    """
    
    copy_requested = QtCore.Signal(str)
    
    def __init__(self, command: str, output: str, success: bool = True,
                 execution_time_ms: float = 0, theme: TerminalTheme = TerminalTheme.DARK,
                 parent=None):
        super().__init__(parent)
        
        self._command = command
        self._output = output
        self._success = success
        self._execution_time = execution_time_ms
        self._theme = theme
        self._colors = THEMES[theme]
        self._expanded = True
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup Cursor-style minimal UI"""
        self.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(0)
        
        # Header - minimal like Cursor
        self._header = QtWidgets.QWidget()
        header_layout = QtWidgets.QHBoxLayout(self._header)
        header_layout.setContentsMargins(0, 4, 0, 6)
        header_layout.setSpacing(8)
        
        # Chevron
        self._chevron = QtWidgets.QLabel("▼")
        font = QtGui.QFont()
        font.setPointSize(10)
        self._chevron.setFont(font)
        self._chevron.setFixedWidth(14)
        header_layout.addWidget(self._chevron)
        
        # Command text with $ prompt - larger font
        cmd_text = f"<span style='color: {self._colors['prompt']};'>$</span> <span style='color: {self._colors['command']};'>{self._command}</span>"
        self._cmd_label = QtWidgets.QLabel(cmd_text)
        font = QtGui.QFont("Consolas", 13)
        font.setFamily("Consolas, Monaco, 'Courier New', monospace")
        self._cmd_label.setFont(font)
        header_layout.addWidget(self._cmd_label)
        
        header_layout.addStretch()
        
        # Execution time - subtle
        if self._execution_time > 0:
            if self._execution_time < 1000:
                time_text = f"{self._execution_time:.0f}ms"
            else:
                time_text = f"{self._execution_time/1000:.1f}s"
            self._time_label = QtWidgets.QLabel(time_text)
            self._time_label.setStyleSheet(f"color: {self._colors['foreground']}60; font-size: 12px;")
            header_layout.addWidget(self._time_label)
        
        # Copy button - hidden until hover
        self._copy_btn = QtWidgets.QPushButton("⎘")
        self._copy_btn.setFixedSize(28, 28)
        self._copy_btn.setToolTip("Copy")
        self._copy_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._copy_btn.clicked.connect(self._on_copy)
        self._copy_btn.setVisible(False)
        header_layout.addWidget(self._copy_btn)
        
        self._header.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._header.mousePressEvent = lambda e: self._toggle_expanded()
        layout.addWidget(self._header)
        
        # Output area - dark terminal style
        self._output_container = QtWidgets.QFrame()
        self._output_container.setObjectName("terminalOutput")
        output_layout = QtWidgets.QVBoxLayout(self._output_container)
        output_layout.setContentsMargins(12, 10, 12, 10)
        output_layout.setSpacing(0)
        
        self._output_widget = QtWidgets.QTextEdit()
        self._output_widget.setReadOnly(True)
        self._output_widget.setPlainText(self._output)
        self._output_widget.setMinimumHeight(40)
        self._output_widget.setMaximumHeight(350)
        self._output_widget.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        
        # Calculate height based on content
        doc = self._output_widget.document()
        doc_height = doc.size().height() + 24
        self._output_widget.setFixedHeight(min(max(int(doc_height), 60), 350))
        
        # Apply syntax highlighting
        self._highlighter = TerminalSyntaxHighlighter(
            self._output_widget.document(), self._theme
        )
        
        output_layout.addWidget(self._output_widget)
        layout.addWidget(self._output_container)
    
    def _on_copy(self):
        """Copy output to clipboard with feedback"""
        self.copy_requested.emit(self._output)
        self._copy_btn.setText("✓")
        QtCore.QTimer.singleShot(1500, lambda: self._copy_btn.setText("⎘"))
    
    def _toggle_expanded(self):
        """Toggle output visibility"""
        self._expanded = not self._expanded
        self._output_container.setVisible(self._expanded)
        self._chevron.setText("▼" if self._expanded else "▶")
    
    def _apply_style(self):
        """Apply Cursor-style theme"""
        chevron_color = self._colors['foreground'] + "80"
        
        self.setStyleSheet(f"""
            CommandBlock {{
                background: transparent;
            }}
        """)
        
        self._chevron.setStyleSheet(f"color: {chevron_color};")
        self._cmd_label.setStyleSheet(f"background: transparent;")
        
        self._copy_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: none;
                color: {self._colors['foreground']}80;
                font-size: 16px;
            }}
            QPushButton:hover {{
                color: {self._colors['foreground']};
                background-color: {self._colors['selection']};
                border-radius: 4px;
            }}
        """)
        
        # Terminal output container - dark rounded box
        self._output_container.setStyleSheet(f"""
            QFrame#terminalOutput {{
                background-color: {self._colors['background']};
                border: 1px solid {self._colors['border']};
                border-radius: 8px;
            }}
        """)
        
        self._output_widget.setStyleSheet(f"""
            QTextEdit {{
                background-color: transparent;
                color: {self._colors['output']};
                border: none;
                font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
                font-size: 13px;
                selection-background-color: {self._colors['selection']};
            }}
        """)
    
    def enterEvent(self, event):
        """Show copy button on hover"""
        self._copy_btn.setVisible(True)
        super().enterEvent(event)
    
    def leaveEvent(self, event):
        """Hide copy button"""
        self._copy_btn.setVisible(False)
        super().leaveEvent(event)
    
    def set_theme(self, theme: TerminalTheme):
        """Update theme"""
        self._theme = theme
        self._colors = THEMES[theme]
        self._highlighter.set_theme(theme)
        self._apply_style()


class TerminalOutputWidget(QtWidgets.QFrame):
    """
    Complete terminal output widget showing device console interaction
    
    Features:
    - Device header with vendor info
    - Scrollable command history
    - Live output streaming
    - Theme switching
    - Copy all output
    """
    
    copy_all_requested = QtCore.Signal()
    
    def __init__(self, node_name: str = "", os_type: VendorOS = VendorOS.UNKNOWN,
                 theme: TerminalTheme = TerminalTheme.DARK, parent=None):
        super().__init__(parent)
        
        self._node_name = node_name
        self._os_type = os_type
        self._theme = theme
        self._colors = THEMES[theme]
        self._command_blocks: list = []
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup Cursor-style minimal terminal UI"""
        self.setMinimumWidth(400)
        self.setMinimumHeight(150)
        
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Header bar - minimal like Cursor
        header = QtWidgets.QFrame()
        header.setObjectName("terminalHeader")
        header_layout = QtWidgets.QHBoxLayout(header)
        header_layout.setContentsMargins(14, 10, 14, 10)
        header_layout.setSpacing(10)
        
        # Terminal dots (macOS style) for visual
        dots_widget = QtWidgets.QWidget()
        dots_layout = QtWidgets.QHBoxLayout(dots_widget)
        dots_layout.setContentsMargins(0, 0, 0, 0)
        dots_layout.setSpacing(6)
        for color in ["#FF5F56", "#FFBD2E", "#27C93F"]:
            dot = QtWidgets.QLabel("●")
            dot.setStyleSheet(f"color: {color}; font-size: 10px;")
            dots_layout.addWidget(dot)
        header_layout.addWidget(dots_widget)
        
        # Vendor icon + Node name - larger, cleaner
        vendor_icon = VENDOR_ICONS.get(self._os_type, "📟")
        vendor_color = VENDOR_COLORS.get(self._os_type, "#808080")
        self._vendor_label = QtWidgets.QLabel(f"{vendor_icon}")
        self._vendor_label.setStyleSheet(f"font-size: 18px; color: {vendor_color};")
        header_layout.addWidget(self._vendor_label)
        
        self._title_label = QtWidgets.QLabel()
        self._update_title()
        font = QtGui.QFont()
        font.setPointSize(13)
        font.setBold(True)
        self._title_label.setFont(font)
        header_layout.addWidget(self._title_label)
        
        header_layout.addStretch()
        
        # Connection status - subtle
        self._status_indicator = QtWidgets.QLabel("●")
        self._status_indicator.setStyleSheet("color: #27C93F; font-size: 10px;")
        self._status_indicator.setToolTip("Connected")
        header_layout.addWidget(self._status_indicator)
        
        # Copy all button - minimal
        self._copy_all_btn = QtWidgets.QPushButton("Copy")
        self._copy_all_btn.setFixedHeight(28)
        self._copy_all_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._copy_all_btn.clicked.connect(self._on_copy_all)
        header_layout.addWidget(self._copy_all_btn)
        
        layout.addWidget(header)
        
        # Scrollable content area
        scroll_area = QtWidgets.QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setStyleSheet(f"""
            QScrollArea {{
                background-color: {self._colors['background']};
                border: none;
            }}
            QScrollBar:vertical {{
                background: {self._colors['background']};
                width: 10px;
                margin: 0;
            }}
            QScrollBar::handle:vertical {{
                background: {self._colors['border']};
                min-height: 20px;
                border-radius: 5px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0;
            }}
        """)
        
        # Content widget
        self._content = QtWidgets.QWidget()
        self._content_layout = QtWidgets.QVBoxLayout(self._content)
        self._content_layout.setContentsMargins(8, 8, 8, 8)
        self._content_layout.setSpacing(8)
        self._content_layout.addStretch()
        
        scroll_area.setWidget(self._content)
        layout.addWidget(scroll_area)
        
        # Store scroll area for auto-scrolling
        self._scroll_area = scroll_area
    
    def _update_title(self):
        """Update the title label"""
        os_name = self._os_type.value.replace("_", " ").title() if self._os_type != VendorOS.UNKNOWN else "Device"
        if self._node_name:
            self._title_label.setText(f"{self._node_name} - {os_name}")
        else:
            self._title_label.setText(f"Terminal - {os_name}")
    
    def _toggle_theme(self):
        """Toggle between dark and light theme"""
        if self._theme == TerminalTheme.DARK:
            self.set_theme(TerminalTheme.LIGHT)
        else:
            self.set_theme(TerminalTheme.DARK)
    
    def _on_copy_all(self):
        """Copy all output with feedback"""
        self.copy_all_requested.emit()
        self._copy_all_btn.setText("✓ Copied")
        QtCore.QTimer.singleShot(1500, lambda: self._copy_all_btn.setText("Copy"))
    
    def set_theme(self, theme: TerminalTheme):
        """Set the terminal theme"""
        self._theme = theme
        self._colors = THEMES[theme]
        self._apply_style()
        
        # Update all command blocks
        for block in self._command_blocks:
            block.set_theme(theme)
    
    def _apply_style(self):
        """Apply Cursor-style theme"""
        self.setStyleSheet(f"""
            TerminalOutputWidget {{
                background-color: {self._colors['background']};
                border: 1px solid {self._colors['border']};
                border-radius: 10px;
            }}
            QFrame#terminalHeader {{
                background-color: {self._colors['header_bg']};
                border-bottom: 1px solid {self._colors['border']};
                border-top-left-radius: 10px;
                border-top-right-radius: 10px;
            }}
        """)
        
        self._title_label.setStyleSheet(f"color: {self._colors['foreground']};")
        
        self._copy_all_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {self._colors['foreground']}80;
                border: 1px solid {self._colors['border']};
                border-radius: 4px;
                padding: 4px 12px;
                font-size: 12px;
            }}
            QPushButton:hover {{
                color: {self._colors['foreground']};
                background: {self._colors['selection']};
            }}
        """)
    
    def set_node_info(self, node_name: str, os_type: VendorOS):
        """Update node information"""
        self._node_name = node_name
        self._os_type = os_type
        self._update_title()
        
        # Update vendor icon
        vendor_icon = VENDOR_ICONS.get(os_type, "📟")
        vendor_color = VENDOR_COLORS.get(os_type, "#808080")
        self._vendor_label.setText(vendor_icon)
        self._vendor_label.setStyleSheet(f"font-size: 16px; color: {vendor_color};")
    
    def set_connection_status(self, connected: bool, status_text: str = ""):
        """Update connection status indicator"""
        if connected:
            self._status_indicator.setStyleSheet("color: #4CAF50; font-size: 12px;")
            self._status_indicator.setToolTip(status_text or "Connected")
        else:
            self._status_indicator.setStyleSheet("color: #F44336; font-size: 12px;")
            self._status_indicator.setToolTip(status_text or "Disconnected")
    
    def add_command_result(self, command: str, output: str, success: bool = True,
                           execution_time_ms: float = 0):
        """
        Add a command result to the terminal output
        
        :param command: The command that was executed
        :param output: Command output
        :param success: Whether command succeeded
        :param execution_time_ms: Execution time in milliseconds
        """
        block = CommandBlock(
            command=command,
            output=output,
            success=success,
            execution_time_ms=execution_time_ms,
            theme=self._theme,
            parent=self._content
        )
        
        # Connect copy signal
        block.copy_requested.connect(self._copy_to_clipboard)
        
        # Insert before the stretch
        self._content_layout.insertWidget(
            self._content_layout.count() - 1, block
        )
        self._command_blocks.append(block)
        
        # Auto-scroll to bottom
        QtCore.QTimer.singleShot(100, self._scroll_to_bottom)
    
    def add_multiple_results(self, results: list):
        """
        Add multiple command results
        
        :param results: List of dicts with 'command', 'output', 'success', 'execution_time_ms'
        """
        for result in results:
            self.add_command_result(
                command=result.get("command", ""),
                output=result.get("output", ""),
                success=result.get("success", True),
                execution_time_ms=result.get("execution_time_ms", 0)
            )
    
    def clear(self):
        """Clear all command output"""
        for block in self._command_blocks:
            block.deleteLater()
        self._command_blocks.clear()
    
    def get_all_output(self) -> str:
        """Get all output as text"""
        output_parts = []
        for block in self._command_blocks:
            output_parts.append(f"$ {block._command}")
            output_parts.append(block._output)
            output_parts.append("")
        return "\n".join(output_parts)
    
    def _copy_to_clipboard(self, text: str):
        """Copy text to clipboard"""
        clipboard = QtWidgets.QApplication.clipboard()
        clipboard.setText(text)
    
    def _scroll_to_bottom(self):
        """Scroll to the bottom of the output"""
        scrollbar = self._scroll_area.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())


class TerminalPanel(QtWidgets.QFrame):
    """
    Collapsible panel wrapper for TerminalOutputWidget
    Used in the AI chat interface
    """
    
    def __init__(self, node_name: str = "", os_type: VendorOS = VendorOS.UNKNOWN,
                 theme: str = "dark", parent=None):
        super().__init__(parent)
        
        terminal_theme = TerminalTheme.DARK if theme == "dark" else TerminalTheme.LIGHT
        
        self._expanded = True
        self._setup_ui(node_name, os_type, terminal_theme)
    
    def _setup_ui(self, node_name, os_type, terminal_theme):
        """Setup the panel UI"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Terminal widget
        self._terminal = TerminalOutputWidget(node_name, os_type, terminal_theme, self)
        self._terminal.copy_all_requested.connect(self._copy_all)
        layout.addWidget(self._terminal)
        
        self.setStyleSheet("""
            TerminalPanel {
                background: transparent;
            }
        """)
    
    @property
    def terminal(self) -> TerminalOutputWidget:
        """Get the terminal widget"""
        return self._terminal
    
    def _copy_all(self):
        """Copy all output to clipboard"""
        text = self._terminal.get_all_output()
        clipboard = QtWidgets.QApplication.clipboard()
        clipboard.setText(text)
    
    def add_command_result(self, command: str, output: str, success: bool = True,
                           execution_time_ms: float = 0):
        """Forward to terminal widget"""
        self._terminal.add_command_result(command, output, success, execution_time_ms)
    
    def set_node_info(self, node_name: str, os_type: VendorOS):
        """Forward to terminal widget"""
        self._terminal.set_node_info(node_name, os_type)
