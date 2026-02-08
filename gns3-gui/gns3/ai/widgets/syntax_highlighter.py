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
Syntax highlighter for network device configurations
"""

import re
from ...qt import QtWidgets, QtCore, QtGui


class NetworkConfigHighlighter(QtGui.QSyntaxHighlighter):
    """
    Syntax highlighter for Cisco IOS, JunOS, and Linux network commands
    """
    
    def __init__(self, parent=None, theme: str = "light"):
        super().__init__(parent)
        self._theme = theme
        self._rules = []
        self._setup_rules()
    
    def _setup_rules(self):
        """Setup highlighting rules"""
        # Define colors based on theme
        if self._theme == "dark":
            keyword_color = "#81D4FA"      # Light blue
            command_color = "#A5D6A7"      # Light green
            interface_color = "#FFB74D"    # Orange
            ip_color = "#CE93D8"           # Purple
            comment_color = "#9E9E9E"      # Gray
            string_color = "#FFCC80"       # Light orange
            number_color = "#EF9A9A"       # Light red
        else:
            keyword_color = "#1565C0"      # Blue
            command_color = "#2E7D32"      # Green
            interface_color = "#E65100"    # Orange
            ip_color = "#7B1FA2"           # Purple
            comment_color = "#757575"      # Gray
            string_color = "#795548"       # Brown
            number_color = "#C62828"       # Red
        
        # Cisco IOS keywords
        ios_keywords = [
            r'\b(enable|disable|configure|terminal|exit|end|interface|ip|no|shutdown|'
            r'description|router|network|area|neighbor|remote-as|vlan|switchport|mode|'
            r'access|trunk|allowed|encapsulation|dot1q|spanning-tree|portfast|'
            r'hostname|line|console|vty|logging|synchronous|exec-timeout|'
            r'access-list|permit|deny|any|eq|host|established|copy|running-config|'
            r'startup-config|write|memory|reload|show|ping|traceroute|debug|'
            r'address|mask|wildcard|passive-interface|default-information|originate|'
            r'redistribute|connected|static|ospf|bgp|eigrp|rip|version|auto-summary|'
            r'update-source|next-hop-self|route-map|prefix-list|community|'
            r'nat|inside|outside|source|list|overload|pool|netmask|'
            r'service|password-encryption|secret|banner|motd|login|local|'
            r'dhcp|excluded-address|default-router|dns-server|lease|'
            r'crypto|isakmp|key|peer|transform-set|ipsec|tunnel|'
            r'standby|priority|preempt|track|decrement)\b'
        ]
        
        # Add IOS keywords rule
        keyword_format = QtGui.QTextCharFormat()
        keyword_format.setForeground(QtGui.QColor(keyword_color))
        keyword_format.setFontWeight(QtGui.QFont.Weight.Bold)
        
        for pattern in ios_keywords:
            self._rules.append((re.compile(pattern, re.IGNORECASE), keyword_format))
        
        # Interface names
        interface_format = QtGui.QTextCharFormat()
        interface_format.setForeground(QtGui.QColor(interface_color))
        interface_patterns = [
            r'\b(GigabitEthernet|FastEthernet|Ethernet|Serial|Loopback|Vlan|Tunnel|'
            r'Port-channel|Management|BVI|Dialer|Virtual-Template|ATM|POS)\d*/?[\d/]*\b',
            r'\b(Gi|Fa|Eth|Se|Lo|Vl|Tu|Po|Mgmt)\d*/?[\d/]*\b',
            r'\b(eth|ens|enp|em|bond|br|veth|wlan|docker)\d*\b'
        ]
        for pattern in interface_patterns:
            self._rules.append((re.compile(pattern, re.IGNORECASE), interface_format))
        
        # IP addresses and subnets
        ip_format = QtGui.QTextCharFormat()
        ip_format.setForeground(QtGui.QColor(ip_color))
        ip_patterns = [
            r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}(/\d{1,2})?\b',  # IPv4
            r'\b([0-9a-fA-F]{1,4}:){1,7}[0-9a-fA-F]{1,4}\b',        # IPv6
        ]
        for pattern in ip_patterns:
            self._rules.append((re.compile(pattern), ip_format))
        
        # Numbers
        number_format = QtGui.QTextCharFormat()
        number_format.setForeground(QtGui.QColor(number_color))
        self._rules.append((re.compile(r'\b\d+\b'), number_format))
        
        # Commands (at start of line or after #/>)
        command_format = QtGui.QTextCharFormat()
        command_format.setForeground(QtGui.QColor(command_color))
        command_format.setFontWeight(QtGui.QFont.Weight.Bold)
        command_patterns = [
            r'^(Router|Switch|[\w\-]+)[>#]\s*',  # Prompt
            r'^!\s*.*$',  # Comments starting with !
        ]
        for pattern in command_patterns:
            self._rules.append((re.compile(pattern, re.MULTILINE), command_format))
        
        # Comments
        comment_format = QtGui.QTextCharFormat()
        comment_format.setForeground(QtGui.QColor(comment_color))
        comment_format.setFontItalic(True)
        comment_patterns = [
            r'!.*$',           # Cisco comment
            r'#.*$',           # Shell/Python comment
            r'//.*$',          # C-style comment
        ]
        for pattern in comment_patterns:
            self._rules.append((re.compile(pattern, re.MULTILINE), comment_format))
        
        # Strings
        string_format = QtGui.QTextCharFormat()
        string_format.setForeground(QtGui.QColor(string_color))
        self._rules.append((re.compile(r'"[^"]*"'), string_format))
        self._rules.append((re.compile(r"'[^']*'"), string_format))
    
    def highlightBlock(self, text):
        """Apply highlighting to a block of text"""
        for pattern, format in self._rules:
            for match in pattern.finditer(text):
                start = match.start()
                length = match.end() - start
                self.setFormat(start, length, format)
    
    def set_theme(self, theme: str):
        """Update theme and regenerate rules"""
        self._theme = theme
        self._rules = []
        self._setup_rules()
        self.rehighlight()


class CodeBlockWidget(QtWidgets.QFrame):
    """
    Widget for displaying syntax-highlighted code with copy button
    """
    
    def __init__(self, code: str, language: str = "cisco", 
                 theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._code = code
        self._language = language
        self._theme = theme
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup code block UI"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Header with language and copy button
        header = QtWidgets.QFrame()
        header.setFixedHeight(28)
        header_layout = QtWidgets.QHBoxLayout(header)
        header_layout.setContentsMargins(8, 0, 8, 0)
        
        # Language label
        lang_label = QtWidgets.QLabel(self._language.upper())
        font = QtGui.QFont()
        font.setPointSize(9)
        font.setBold(True)
        lang_label.setFont(font)
        header_layout.addWidget(lang_label)
        
        header_layout.addStretch()
        
        # Copy button
        self._copy_btn = QtWidgets.QPushButton("Copy")
        self._copy_btn.setFixedSize(50, 20)
        self._copy_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._copy_btn.clicked.connect(self._on_copy)
        header_layout.addWidget(self._copy_btn)
        
        layout.addWidget(header)
        
        # Code text edit
        self._code_edit = QtWidgets.QPlainTextEdit()
        self._code_edit.setReadOnly(True)
        self._code_edit.setPlainText(self._code)
        self._code_edit.setLineWrapMode(QtWidgets.QPlainTextEdit.LineWrapMode.NoWrap)
        
        # Set monospace font
        font = QtGui.QFont("Consolas, Monaco, Courier New, monospace")
        font.setPointSize(10)
        self._code_edit.setFont(font)
        
        # Apply syntax highlighting
        if self._language.lower() in ["cisco", "ios", "junos", "linux", "bash"]:
            self._highlighter = NetworkConfigHighlighter(
                self._code_edit.document(), 
                self._theme
            )
        
        layout.addWidget(self._code_edit)
        
        self.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
    
    def _apply_style(self):
        """Apply theme styling"""
        if self._theme == "dark":
            header_bg = "#2D2D2D"
            code_bg = "#1E1E1E"
            text_color = "#D4D4D4"
            border_color = "#555555"
            btn_color = "#555555"
        else:
            header_bg = "#F5F5F5"
            code_bg = "#FAFAFA"
            text_color = "#333333"
            border_color = "#E0E0E0"
            btn_color = "#E0E0E0"
        
        self.setStyleSheet(f"""
            CodeBlockWidget {{
                background-color: {code_bg};
                border: 1px solid {border_color};
                border-radius: 6px;
            }}
            QFrame {{
                background-color: {header_bg};
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
            }}
            QLabel {{
                color: {text_color};
            }}
            QPlainTextEdit {{
                background-color: {code_bg};
                color: {text_color};
                border: none;
                border-bottom-left-radius: 6px;
                border-bottom-right-radius: 6px;
            }}
            QPushButton {{
                background-color: {btn_color};
                border: none;
                border-radius: 4px;
                color: {text_color};
                font-size: 10px;
            }}
            QPushButton:hover {{
                background-color: {border_color};
            }}
        """)
    
    def _on_copy(self):
        """Copy code to clipboard"""
        clipboard = QtWidgets.QApplication.clipboard()
        clipboard.setText(self._code)
        
        # Visual feedback
        self._copy_btn.setText("Copied!")
        QtCore.QTimer.singleShot(1500, lambda: self._copy_btn.setText("Copy"))
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
        
        if hasattr(self, '_highlighter'):
            self._highlighter.set_theme(theme)
