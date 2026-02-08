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
Cursor-style content block - pure flowing text with NO bubbles.

This replaces MessageBubble with a minimal design:
- NO background color
- NO borders  
- NO avatars
- NO sender names
- NO timestamps
- Just flowing text like Cursor
- Supports MARKDOWN rendering
"""

import re
from ...qt import QtWidgets, QtCore, QtGui


def markdown_to_html(text: str, theme: str = "dark") -> str:
    """
    Convert markdown text to HTML for display.
    
    Supports: **bold**, *italic*, `code`, ```code blocks```, - lists, numbered lists
    """
    if not text:
        return ""
    
    # Colors based on theme - Cursor-style
    if theme == "dark":
        code_bg = "#1a1a1a"
        code_border = "#333333"
        code_color = "#dcdcaa"
        link_color = "#569cd6"
    else:
        code_bg = "#f6f8fa"
        code_border = "#d0d7de"
        code_color = "#795e26"
        link_color = "#0550ae"
    
    html = text
    
    # Reduce excessive blank lines (3+ newlines -> 2 newlines max)
    html = re.sub(r'\n{3,}', '\n\n', html)
    
    # For indented list-like content, reduce spacing between items
    # Pattern: blank line followed by indented text with bold at start
    html = re.sub(r'\n\n([ \t]+\*\*)', r'\n\1', html)
    
    # Escape HTML entities first
    html = html.replace("&", "&amp;")
    html = html.replace("<", "&lt;")
    html = html.replace(">", "&gt;")
    
    # Code blocks (``` ... ```) - Cursor style with border
    def replace_code_block(match):
        code = match.group(1)
        return f'<pre style="background-color: {code_bg}; border: 1px solid {code_border}; padding: 10px 12px; border-radius: 6px; font-family: \'JetBrains Mono\', Consolas, Monaco, monospace; font-size: 12px; color: {code_color}; margin: 8px 0;">{code}</pre>'
    html = re.sub(r'```(?:\w*\n)?(.*?)```', replace_code_block, html, flags=re.DOTALL)
    
    # Inline code (`code`) - Cursor style
    html = re.sub(
        r'`([^`]+)`',
        f'<code style="background-color: {code_bg}; border: 1px solid {code_border}; padding: 1px 5px; border-radius: 4px; font-family: \'JetBrains Mono\', Consolas, monospace; font-size: 12px; color: {code_color};">\\1</code>',
        html
    )
    
    # Bold (**text** or __text__)
    html = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', html)
    html = re.sub(r'__(.+?)__', r'<b>\1</b>', html)
    
    # Italic (*text* or _text_)
    html = re.sub(r'\*([^*]+)\*', r'<i>\1</i>', html)
    html = re.sub(r'_([^_]+)_', r'<i>\1</i>', html)
    
    # Headers (# Header)
    html = re.sub(r'^### (.+)$', r'<h4 style="margin: 8px 0;">\1</h4>', html, flags=re.MULTILINE)
    html = re.sub(r'^## (.+)$', r'<h3 style="margin: 10px 0;">\1</h3>', html, flags=re.MULTILINE)
    html = re.sub(r'^# (.+)$', r'<h2 style="margin: 12px 0;">\1</h2>', html, flags=re.MULTILINE)
    
    # Bullet lists (- item or * item)
    html = re.sub(r'^[\-\*] (.+)$', r'<li style="margin-left: 20px;">\1</li>', html, flags=re.MULTILINE)
    
    # Numbered lists (1. item)
    html = re.sub(r'^\d+\. (.+)$', r'<li style="margin-left: 20px;">\1</li>', html, flags=re.MULTILINE)
    
    # Links [text](url)
    html = re.sub(
        r'\[([^\]]+)\]\(([^)]+)\)',
        f'<a href="\\2" style="color: {link_color};">\\1</a>',
        html
    )
    
    # Line breaks - use smaller spacing for single breaks
    html = html.replace('\n\n', '<br style="display: block; margin: 6px 0;">')
    html = html.replace('\n', '<br>')
    
    return html


class ContentBlock(QtWidgets.QWidget):
    """
    Cursor-style pure text content block with markdown support.
    
    Text flows naturally without any bubble styling, avatars, or borders.
    This is the minimal design that Cursor uses.
    """
    
    def __init__(self, text: str = "", theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._text = text
        self._theme = theme
        self._is_streaming = False
        self._cursor_visible = True
        self._cursor_char = "▋"
        
        # Cursor blink timer
        self._cursor_timer = QtCore.QTimer(self)
        self._cursor_timer.timeout.connect(self._toggle_cursor)
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup minimal UI - just a text label with rich text support"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(0)
        
        # QLabel with rich text support for markdown
        self._label = QtWidgets.QLabel()
        self._label.setWordWrap(True)
        self._label.setTextFormat(QtCore.Qt.TextFormat.RichText)
        self._label.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse |
            QtCore.Qt.TextInteractionFlag.TextSelectableByKeyboard |
            QtCore.Qt.TextInteractionFlag.LinksAccessibleByMouse
        )
        self._label.setOpenExternalLinks(True)
        
        # Set rendered markdown
        self._update_display()
        
        # Set font - Cursor-style compact size (13px)
        font = QtGui.QFont()
        font.setPointSize(13)
        self._label.setFont(font)
        
        layout.addWidget(self._label)
    
    def _apply_style(self):
        """Apply minimal Cursor-style theme"""
        if self._theme == "dark":
            text_color = "#cccccc"
        else:
            text_color = "#1f2328"
        
        self.setStyleSheet(f"""
            ContentBlock {{
                background: transparent;
            }}
            QLabel {{
                color: {text_color};
                background: transparent;
                padding: 0;
                margin: 0;
            }}
        """)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def set_text(self, text: str):
        """Set the text content"""
        self._text = text
        self._update_display()
    
    def append_text(self, text: str):
        """Append text (for streaming)"""
        self._text += text
        self._update_display()
    
    def _update_display(self):
        """Update displayed text with markdown rendering and optional cursor"""
        display_text = self._text
        if self._is_streaming and self._cursor_visible:
            display_text += self._cursor_char
        
        # Convert markdown to HTML
        html = markdown_to_html(display_text, self._theme)
        self._label.setText(html)
    
    def _toggle_cursor(self):
        """Toggle cursor visibility for blink effect"""
        self._cursor_visible = not self._cursor_visible
        self._update_display()
    
    def set_streaming(self, streaming: bool):
        """Set streaming state with blinking cursor"""
        self._is_streaming = streaming
        
        if streaming:
            self._cursor_visible = True
            self._cursor_timer.start(500)
            self._update_display()
        else:
            self._cursor_timer.stop()
            self._cursor_visible = False
            self._update_display()
    
    def get_text(self) -> str:
        """Get the text content"""
        return self._text


class UserInputBlock(QtWidgets.QWidget):
    """
    User input display - Cursor-style minimal with subtle background.
    
    Compact design with subtle border to distinguish from AI responses.
    """
    
    def __init__(self, text: str = "", theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._text = text
        self._theme = theme
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup Cursor-style compact UI"""
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(0)
        
        # Text label - Cursor-style compact (13px)
        self._label = QtWidgets.QLabel()
        self._label.setWordWrap(True)
        self._label.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self._label.setText(self._text)
        
        font = QtGui.QFont()
        font.setPointSize(13)
        self._label.setFont(font)
        
        layout.addWidget(self._label)
    
    def _apply_style(self):
        """Apply Cursor-style subtle user styling"""
        if self._theme == "dark":
            bg_color = "#252526"
            text_color = "#cccccc"
            border_color = "#333333"
        else:
            bg_color = "#f6f8fa"
            text_color = "#1f2328"
            border_color = "#d0d7de"
        
        self.setStyleSheet(f"""
            UserInputBlock {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                border-radius: 6px;
            }}
            QLabel {{
                color: {text_color};
                background: transparent;
            }}
        """)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def get_text(self) -> str:
        """Get the text content"""
        return self._text
