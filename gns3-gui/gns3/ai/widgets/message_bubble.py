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
Message widget for chat interface - Cursor-style flowing content

For AI messages: minimal styling, text flows without bubble boundaries
For User messages: subtle background to distinguish from AI
"""

from enum import Enum
from datetime import datetime

from ...qt import QtWidgets, QtCore, QtGui


class MessageType(Enum):
    USER = "user"
    AI = "ai"
    STATUS = "status"
    ERROR = "error"
    TOOL = "tool"


class MessageBubble(QtWidgets.QFrame):
    """
    Cursor-style message widget for the chat interface.
    
    AI messages flow without heavy visual boundaries.
    User messages have subtle styling to distinguish.
    """
    
    copy_clicked = QtCore.Signal(str)
    
    # Cursor-style theme colors
    THEMES = {
        "light": {
            "user_bg": "#f0f4ff",
            "user_text": "#1f2328",
            "user_border": "#d0d7de",
            "ai_bg": "transparent",
            "ai_text": "#1f2328",
            "ai_border": "transparent",
            "status_bg": "#fff8c5",
            "status_text": "#9a6700",
            "error_bg": "#ffebe9",
            "error_text": "#cf222e",
            "tool_bg": "#dafbe1",
            "tool_text": "#1a7f37",
            "timestamp": "#8b949e",
            "border": "#d0d7de",
        },
        "dark": {
            "user_bg": "#1e3a5f",
            "user_text": "#e6edf3",
            "user_border": "#30363d",
            "ai_bg": "transparent",
            "ai_text": "#cccccc",
            "ai_border": "transparent",
            "status_bg": "#3d3000",
            "status_text": "#d29922",
            "error_bg": "#490202",
            "error_text": "#ff7b72",
            "tool_bg": "#033a16",
            "tool_text": "#7ee787",
            "timestamp": "#6e6e6e",
            "border": "#3c3c3c",
        }
    }
    
    def __init__(self, message: str, msg_type: MessageType, 
                 timestamp: datetime = None, theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._message = message
        self._msg_type = msg_type
        self._timestamp = timestamp or datetime.now()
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
        """Setup the message widget UI - Cursor style"""
        layout = QtWidgets.QVBoxLayout(self)
        
        # AI messages: minimal margins for flowing content
        # User messages: standard padding
        if self._msg_type == MessageType.AI:
            layout.setContentsMargins(0, 4, 0, 4)
        else:
            layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)
        
        # Header with avatar and timestamp (hidden for AI in Cursor style)
        self._header_widget = QtWidgets.QWidget()
        header_layout = QtWidgets.QHBoxLayout(self._header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(8)
        
        # Avatar
        self.avatar_label = QtWidgets.QLabel()
        self.avatar_label.setFixedSize(24, 24)
        self._set_avatar()
        header_layout.addWidget(self.avatar_label)
        
        # Sender name
        self.sender_label = QtWidgets.QLabel()
        self.sender_label.setFont(self._get_bold_font())
        self._set_sender_name()
        header_layout.addWidget(self.sender_label)
        
        header_layout.addStretch()
        
        # Timestamp
        self.timestamp_label = QtWidgets.QLabel()
        self.timestamp_label.setText(self._timestamp.strftime("%H:%M"))
        self.timestamp_label.setFont(self._get_small_font())
        header_layout.addWidget(self.timestamp_label)
        
        # Copy button (hidden by default)
        self.copy_button = QtWidgets.QPushButton("Copy")
        self.copy_button.setFixedSize(50, 20)
        self.copy_button.setVisible(False)
        self.copy_button.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.copy_button.clicked.connect(self._on_copy)
        header_layout.addWidget(self.copy_button)
        
        # Hide header for AI messages (Cursor style)
        if self._msg_type == MessageType.AI:
            self._header_widget.setVisible(False)
        
        layout.addWidget(self._header_widget)
        
        # Message content
        self.content_label = QtWidgets.QLabel()
        self.content_label.setWordWrap(True)
        self.content_label.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse |
            QtCore.Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        
        # Set font size - larger for readability
        font = QtGui.QFont()
        font.setPointSize(12 if self._msg_type == MessageType.AI else 11)
        self.content_label.setFont(font)
        
        self.content_label.setText(self._message)
        layout.addWidget(self.content_label)
        
        # Set frame properties
        self.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
        self.setFrameShadow(QtWidgets.QFrame.Shadow.Raised)
    
    def _set_avatar(self):
        """Set avatar based on message type"""
        # Create a simple colored circle as avatar
        pixmap = QtGui.QPixmap(24, 24)
        pixmap.fill(QtCore.Qt.GlobalColor.transparent)
        
        painter = QtGui.QPainter(pixmap)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        
        colors = self.THEMES[self._theme]
        
        if self._msg_type == MessageType.USER:
            color = QtGui.QColor("#1E88E5")
            text = "U"
        elif self._msg_type == MessageType.AI:
            color = QtGui.QColor("#43A047")
            text = "AI"
        elif self._msg_type == MessageType.TOOL:
            color = QtGui.QColor("#7B1FA2")
            text = "T"
        elif self._msg_type == MessageType.ERROR:
            color = QtGui.QColor("#E53935")
            text = "!"
        else:
            color = QtGui.QColor("#FFA000")
            text = "i"
        
        # Draw circle
        painter.setBrush(QtGui.QBrush(color))
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.drawEllipse(0, 0, 24, 24)
        
        # Draw text
        painter.setPen(QtGui.QColor("#FFFFFF"))
        font = QtGui.QFont()
        font.setPointSize(8 if len(text) > 1 else 10)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(pixmap.rect(), QtCore.Qt.AlignmentFlag.AlignCenter, text)
        
        painter.end()
        
        self.avatar_label.setPixmap(pixmap)
    
    def _set_sender_name(self):
        """Set sender name based on message type"""
        names = {
            MessageType.USER: "You",
            MessageType.AI: "GNS3 Assistant",
            MessageType.STATUS: "Status",
            MessageType.ERROR: "Error",
            MessageType.TOOL: "Tool"
        }
        self.sender_label.setText(names.get(self._msg_type, "System"))
    
    def _get_bold_font(self):
        """Get bold font for sender name"""
        font = QtGui.QFont()
        font.setBold(True)
        font.setPointSize(10)
        return font
    
    def _get_small_font(self):
        """Get small font for timestamp"""
        font = QtGui.QFont()
        font.setPointSize(9)
        return font
    
    def _apply_style(self):
        """Apply Cursor-style theme - minimal for AI, subtle for user"""
        colors = self.THEMES[self._theme]
        
        # Determine styling based on message type
        if self._msg_type == MessageType.USER:
            # User messages: subtle background, rounded corners
            bg_color = colors["user_bg"]
            text_color = colors["user_text"]
            border = f"1px solid {colors.get('user_border', colors['border'])}"
            border_radius = "8px"
        elif self._msg_type == MessageType.AI:
            # AI messages: transparent, flowing content (Cursor style)
            bg_color = "transparent"
            text_color = colors["ai_text"]
            border = "none"
            border_radius = "0px"
        elif self._msg_type == MessageType.STATUS:
            bg_color = colors["status_bg"]
            text_color = colors["status_text"]
            border = "none"
            border_radius = "6px"
        elif self._msg_type == MessageType.ERROR:
            bg_color = colors["error_bg"]
            text_color = colors["error_text"]
            border = "none"
            border_radius = "6px"
        elif self._msg_type == MessageType.TOOL:
            bg_color = colors["tool_bg"]
            text_color = colors["tool_text"]
            border = "none"
            border_radius = "6px"
        else:
            bg_color = "transparent"
            text_color = colors["ai_text"]
            border = "none"
            border_radius = "0px"
        
        # Apply stylesheet
        self.setStyleSheet(f"""
            MessageBubble {{
                background-color: {bg_color};
                border: {border};
                border-radius: {border_radius};
            }}
            QLabel {{
                color: {text_color};
                background: transparent;
            }}
            QPushButton {{
                background-color: transparent;
                border: 1px solid {colors['border']};
                border-radius: 4px;
                color: {colors['timestamp']};
                font-size: 10px;
            }}
            QPushButton:hover {{
                background-color: {colors['border']};
                color: {text_color};
            }}
        """)
        
        # Hide avatar and sender for AI messages (Cursor style - flowing text)
        if self._msg_type == MessageType.AI:
            self.avatar_label.setVisible(False)
            self.sender_label.setVisible(False)
        
        # Timestamp color
        self.timestamp_label.setStyleSheet(f"color: {colors['timestamp']};")
    
    def set_theme(self, theme: str):
        """Update the theme"""
        self._theme = theme
        self._set_avatar()
        self._apply_style()
    
    def set_message(self, message: str):
        """Update the message content"""
        self._message = message
        self.content_label.setText(message)
    
    def append_text(self, text: str):
        """Append text to the message (for streaming)"""
        self._message += text
        self._update_display_text()
    
    def _update_display_text(self):
        """Update the displayed text with optional cursor"""
        if self._is_streaming and self._cursor_visible:
            self.content_label.setText(self._message + self._cursor_char)
        else:
            self.content_label.setText(self._message)
    
    def _toggle_cursor(self):
        """Toggle cursor visibility for blink effect"""
        self._cursor_visible = not self._cursor_visible
        self._update_display_text()
    
    def set_streaming(self, streaming: bool):
        """Set streaming state with blinking cursor"""
        self._is_streaming = streaming
        
        if streaming:
            # Start cursor blink
            self._cursor_visible = True
            self._cursor_timer.start(500)  # Blink every 500ms
            self._update_display_text()
        else:
            # Stop cursor blink and remove cursor
            self._cursor_timer.stop()
            self._cursor_visible = False
            self._update_display_text()
    
    def enterEvent(self, event):
        """Show copy button on hover"""
        self.copy_button.setVisible(True)
        super().enterEvent(event)
    
    def leaveEvent(self, event):
        """Hide copy button when not hovering"""
        self.copy_button.setVisible(False)
        super().leaveEvent(event)
    
    def _on_copy(self):
        """Copy message to clipboard"""
        clipboard = QtWidgets.QApplication.clipboard()
        clipboard.setText(self._message)
        self.copy_clicked.emit(self._message)
        
        # Visual feedback
        self.copy_button.setText("Copied!")
        QtCore.QTimer.singleShot(1500, lambda: self.copy_button.setText("Copy"))
    
    def get_message(self) -> str:
        """Get the message content"""
        return self._message
    
    def get_type(self) -> MessageType:
        """Get the message type"""
        return self._msg_type
