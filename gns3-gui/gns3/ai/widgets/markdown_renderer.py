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
Markdown renderer for AI responses
"""

import re
from typing import List, Tuple
from ...qt import QtWidgets, QtCore, QtGui


class MarkdownRenderer:
    """
    Simple markdown parser and HTML converter for display in QTextEdit/QLabel
    """
    
    def __init__(self, theme: str = "light"):
        self._theme = theme
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
    
    def to_html(self, markdown: str) -> str:
        """
        Convert markdown to HTML
        
        :param markdown: Markdown text
        :return: HTML string
        """
        html = markdown
        
        # Get colors based on theme
        if self._theme == "dark":
            code_bg = "#2D2D2D"
            code_border = "#555555"
            code_text = "#E0E0E0"
            link_color = "#64B5F6"
            heading_color = "#FFFFFF"
        else:
            code_bg = "#F5F5F5"
            code_border = "#E0E0E0"
            code_text = "#333333"
            link_color = "#1976D2"
            heading_color = "#333333"
        
        # Escape HTML first (except for code blocks we'll handle specially)
        # html = html.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        
        # Code blocks (```...```)
        def replace_code_block(match):
            lang = match.group(1) or ""
            code = match.group(2)
            # Escape HTML inside code
            code = code.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            return (f'<div style="background-color: {code_bg}; border: 1px solid {code_border}; '
                   f'border-radius: 4px; padding: 8px; margin: 8px 0; font-family: monospace; '
                   f'color: {code_text}; white-space: pre;">{code}</div>')
        
        html = re.sub(r'```(\w*)\n?([\s\S]*?)```', replace_code_block, html)
        
        # Inline code (`code`)
        html = re.sub(
            r'`([^`]+)`',
            f'<code style="background-color: {code_bg}; padding: 2px 4px; '
            f'border-radius: 3px; font-family: monospace; color: {code_text};">\\1</code>',
            html
        )
        
        # Headers
        html = re.sub(
            r'^### (.+)$',
            f'<h3 style="color: {heading_color}; margin: 12px 0 8px 0; font-size: 14px;">\\1</h3>',
            html, flags=re.MULTILINE
        )
        html = re.sub(
            r'^## (.+)$',
            f'<h2 style="color: {heading_color}; margin: 14px 0 8px 0; font-size: 16px;">\\1</h2>',
            html, flags=re.MULTILINE
        )
        html = re.sub(
            r'^# (.+)$',
            f'<h1 style="color: {heading_color}; margin: 16px 0 10px 0; font-size: 18px;">\\1</h1>',
            html, flags=re.MULTILINE
        )
        
        # Bold (**text** or __text__)
        html = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', html)
        html = re.sub(r'__(.+?)__', r'<b>\1</b>', html)
        
        # Italic (*text* or _text_)
        html = re.sub(r'\*([^*]+)\*', r'<i>\1</i>', html)
        html = re.sub(r'_([^_]+)_', r'<i>\1</i>', html)
        
        # Links [text](url)
        html = re.sub(
            r'\[([^\]]+)\]\(([^)]+)\)',
            f'<a href="\\2" style="color: {link_color};">\\1</a>',
            html
        )
        
        # Unordered lists
        html = re.sub(r'^[\*\-\•] (.+)$', r'<li>\1</li>', html, flags=re.MULTILINE)
        # Wrap consecutive li elements in ul
        html = re.sub(r'((?:<li>.*?</li>\n?)+)', r'<ul style="margin: 8px 0; padding-left: 20px;">\1</ul>', html)
        
        # Ordered lists
        html = re.sub(r'^(\d+)\. (.+)$', r'<li>\2</li>', html, flags=re.MULTILINE)
        
        # Paragraphs (double newlines)
        html = re.sub(r'\n\n+', '</p><p style="margin: 8px 0;">', html)
        html = f'<p style="margin: 8px 0;">{html}</p>'
        
        # Single newlines to <br>
        html = re.sub(r'(?<!</li>)\n(?!<)', '<br>', html)
        
        # Clean up empty paragraphs
        html = re.sub(r'<p[^>]*>\s*</p>', '', html)
        
        return html


class MarkdownLabel(QtWidgets.QLabel):
    """
    QLabel that renders markdown content
    """
    
    link_clicked = QtCore.Signal(str)
    
    def __init__(self, text: str = "", theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._renderer = MarkdownRenderer(theme)
        self._markdown = text
        
        self.setWordWrap(True)
        self.setTextFormat(QtCore.Qt.TextFormat.RichText)
        self.setOpenExternalLinks(False)
        self.linkActivated.connect(self._on_link_clicked)
        
        if text:
            self.setMarkdown(text)
    
    def setMarkdown(self, text: str):
        """Set markdown content"""
        self._markdown = text
        html = self._renderer.to_html(text)
        self.setText(html)
    
    def markdown(self) -> str:
        """Get original markdown"""
        return self._markdown
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._renderer.set_theme(theme)
        # Re-render
        if self._markdown:
            self.setMarkdown(self._markdown)
    
    def _on_link_clicked(self, url: str):
        """Handle link click"""
        self.link_clicked.emit(url)


class MarkdownTextEdit(QtWidgets.QTextEdit):
    """
    QTextEdit that renders markdown content (read-only)
    """
    
    link_clicked = QtCore.Signal(str)
    
    def __init__(self, text: str = "", theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._renderer = MarkdownRenderer(theme)
        self._markdown = text
        
        self.setReadOnly(True)
        self.setOpenExternalLinks(False)
        
        if text:
            self.setMarkdown(text)
    
    def setMarkdown(self, text: str):
        """Set markdown content"""
        self._markdown = text
        html = self._renderer.to_html(text)
        self.setHtml(html)
    
    def appendMarkdown(self, text: str):
        """Append markdown content"""
        self._markdown += text
        html = self._renderer.to_html(self._markdown)
        self.setHtml(html)
        
        # Scroll to bottom
        scrollbar = self.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def markdown(self) -> str:
        """Get original markdown"""
        return self._markdown
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._renderer.set_theme(theme)
        # Re-render
        if self._markdown:
            self.setMarkdown(self._markdown)
