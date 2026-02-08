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
Cursor-style minimal thinking indicator with summary overlay.

Features:
- Faded gray text during thinking: "Thinking for Xs"
- When complete, shows a short summary that covers the detailed thinking
- Expandable to show full thinking content
- Smooth fade transitions between states
"""

import time
from ...qt import QtWidgets, QtCore, QtGui


class FadeLabel(QtWidgets.QLabel):
    """Label with opacity support for fade animations."""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._opacity = 1.0
        self._opacity_effect = QtWidgets.QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._opacity_effect)
        self._opacity_effect.setOpacity(1.0)
    
    def get_opacity(self):
        return self._opacity
    
    def set_opacity(self, value):
        self._opacity = value
        self._opacity_effect.setOpacity(value)
    
    opacity = QtCore.Property(float, get_opacity, set_opacity)


class ThinkingPanel(QtWidgets.QWidget):
    """
    Cursor-style thinking indicator with summary overlay.
    
    States:
    1. Thinking: Shows "Thinking for Xs" with faded streaming content
    2. Complete with summary: Shows "Thought for Xs" with summary text visible
    3. Expanded: Shows full thinking content when clicked
    """
    
    # Signal emitted when thinking completes
    thinking_complete = QtCore.Signal(int)  # elapsed seconds
    
    def __init__(self, theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._expanded = False
        self._is_streaming = False
        self._text_content = ""
        self._summary_text = ""
        self._auto_collapse = True
        self._start_time = None
        self._elapsed_seconds = 0
        self._show_summary = False
        
        self._setup_ui()
        self._setup_animations()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup Cursor-style compact UI with summary overlay"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 6, 0, 6)
        layout.setSpacing(4)
        
        # Header - "Thought for Xs" text with chevron
        self._header = QtWidgets.QWidget()
        header_layout = QtWidgets.QHBoxLayout(self._header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(4)
        
        # Chevron - Cursor-style compact
        self._chevron = QtWidgets.QLabel("▶")
        font = QtGui.QFont()
        font.setPointSize(10)
        self._chevron.setFont(font)
        self._chevron.setFixedWidth(14)
        header_layout.addWidget(self._chevron)
        
        # Title - Cursor-style compact (12px)
        self._title = QtWidgets.QLabel("Thinking")
        font = QtGui.QFont()
        font.setPointSize(12)
        self._title.setFont(font)
        header_layout.addWidget(self._title)
        
        header_layout.addStretch()
        
        self._header.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._header.mousePressEvent = lambda e: self._toggle_expanded()
        layout.addWidget(self._header)
        
        # Summary text (shown after thinking completes, covers thinking content)
        self._summary_label = FadeLabel()
        self._summary_label.setWordWrap(True)
        self._summary_label.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self._summary_label.setVisible(False)
        layout.addWidget(self._summary_label)
        
        # Thinking content (collapsible) - faded text during streaming
        self._content = FadeLabel()
        self._content.setWordWrap(True)
        self._content.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self._content.setVisible(False)
        layout.addWidget(self._content)
        
        # Timer for elapsed time
        self._elapsed_timer = QtCore.QTimer(self)
        self._elapsed_timer.timeout.connect(self._update_elapsed)
    
    def _setup_animations(self):
        """Setup fade animations for smooth transitions"""
        # Animation for fading out thinking content
        self._content_fade_out = QtCore.QPropertyAnimation(self._content, b"opacity")
        self._content_fade_out.setDuration(300)
        self._content_fade_out.setStartValue(1.0)
        self._content_fade_out.setEndValue(0.3)
        self._content_fade_out.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        
        # Animation for fading in summary
        self._summary_fade_in = QtCore.QPropertyAnimation(self._summary_label, b"opacity")
        self._summary_fade_in.setDuration(300)
        self._summary_fade_in.setStartValue(0.0)
        self._summary_fade_in.setEndValue(1.0)
        self._summary_fade_in.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        
        # Animation for content during streaming (pulsing effect)
        self._streaming_pulse = QtCore.QPropertyAnimation(self._content, b"opacity")
        self._streaming_pulse.setDuration(1000)
        self._streaming_pulse.setStartValue(0.5)
        self._streaming_pulse.setEndValue(0.8)
        self._streaming_pulse.setEasingCurve(QtCore.QEasingCurve.Type.InOutSine)
        self._streaming_pulse.setLoopCount(-1)  # Infinite loop
    
    def _toggle_expanded(self):
        """Toggle content visibility with animation"""
        self._expanded = not self._expanded
        self._chevron.setText("▼" if self._expanded else "▶")
        
        if self._expanded:
            # Show full thinking content, hide summary
            self._content.setVisible(True)
            self._content.set_opacity(1.0)
            if self._show_summary:
                self._summary_label.setVisible(False)
        else:
            # Show summary if available, hide content
            if self._show_summary and self._summary_text:
                self._summary_label.setVisible(True)
                self._content.setVisible(False)
            else:
                self._content.setVisible(False)
    
    def _update_elapsed(self):
        """Update elapsed time display"""
        if self._start_time:
            self._elapsed_seconds = int(time.time() - self._start_time)
            self._title.setText(f"Thinking for {self._elapsed_seconds}s")
    
    def _apply_style(self):
        """Apply Cursor-style compact theme with faded colors"""
        if self._theme == "dark":
            text_color = "#6e6e6e"
            content_color = "#8b8b8b"
            summary_color = "#9a9a9a"
        else:
            text_color = "#8b949e"
            content_color = "#656d76"
            summary_color = "#4a5568"
        
        self.setStyleSheet(f"""
            ThinkingPanel {{
                background: transparent;
            }}
            QLabel {{
                color: {text_color};
                background: transparent;
            }}
        """)
        
        self._content.setStyleSheet(f"""
            QLabel {{
                color: {content_color};
                padding-left: 16px;
                font-size: 11px;
                line-height: 1.4;
            }}
        """)
        
        self._summary_label.setStyleSheet(f"""
            QLabel {{
                color: {summary_color};
                padding-left: 16px;
                font-size: 12px;
                line-height: 1.5;
            }}
        """)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def start_thinking(self):
        """Start thinking - begin timer with faded streaming content"""
        self._is_streaming = True
        self._text_content = ""
        self._summary_text = ""
        self._show_summary = False
        self._content.setText("")
        self._summary_label.setText("")
        self._summary_label.setVisible(False)
        self._start_time = time.time()
        self._elapsed_seconds = 0
        self._title.setText("Thinking")
        self._elapsed_timer.start(1000)
        
        # Show content with streaming opacity
        self._content.setVisible(True)
        self._content.set_opacity(0.6)
        self._expanded = True
        self._chevron.setText("▼")
        
        # Start pulsing animation
        self._streaming_pulse.start()
    
    def append_text(self, text: str):
        """Append streaming text with faded appearance"""
        self._text_content += text
        self._content.setText(self._text_content)
    
    def set_text(self, text: str):
        """Set the full thinking text"""
        self._text_content = text
        self._content.setText(text)
    
    def set_summary(self, summary: str):
        """
        Set the summary text that appears after thinking completes.
        This summary covers/replaces the detailed thinking text.
        """
        self._summary_text = summary
        self._summary_label.setText(summary)
    
    def finish_thinking(self, summary: str = None):
        """
        Finish thinking - show final time and transition to summary.
        
        Args:
            summary: Optional summary text to display. If provided,
                    it will cover the detailed thinking content.
        """
        self._is_streaming = False
        self._elapsed_timer.stop()
        self._streaming_pulse.stop()
        
        if self._start_time:
            final = int(time.time() - self._start_time)
            self._title.setText(f"Thought for {final}s")
            self.thinking_complete.emit(final)
        else:
            self._title.setText("Thought")
            self.thinking_complete.emit(0)
        
        self._start_time = None
        
        # Handle summary display
        if summary:
            self.set_summary(summary)
            self._show_summary = True
            
            # Animate transition: fade out content, fade in summary
            self._content_fade_out.start()
            
            # Show summary after content fades
            QtCore.QTimer.singleShot(200, self._show_summary_overlay)
        else:
            # Just restore content opacity
            self._content.set_opacity(1.0)
        
        # Auto-collapse to show summary
        if self._auto_collapse and self._expanded:
            QtCore.QTimer.singleShot(300, self._collapse_to_summary)
    
    def _show_summary_overlay(self):
        """Show summary overlay with fade-in animation"""
        if self._show_summary and self._summary_text:
            self._summary_label.setVisible(True)
            self._summary_label.set_opacity(0.0)
            self._summary_fade_in.start()
    
    def _collapse_to_summary(self):
        """Collapse to show summary instead of full content"""
        if self._show_summary and self._summary_text:
            self._expanded = False
            self._chevron.setText("▶")
            self._content.setVisible(False)
            self._summary_label.setVisible(True)
    
    def set_auto_collapse(self, enabled: bool):
        """Set whether to auto-collapse when thinking finishes"""
        self._auto_collapse = enabled
    
    def is_streaming(self) -> bool:
        """Check if currently streaming"""
        return self._is_streaming
    
    def get_elapsed_seconds(self) -> int:
        """Get elapsed thinking time"""
        return self._elapsed_seconds
    
    def get_summary(self) -> str:
        """Get the summary text"""
        return self._summary_text
    
    def get_thinking_content(self) -> str:
        """Get the full thinking content"""
        return self._text_content
    
    def clear(self):
        """Clear thinking content and summary"""
        self._text_content = ""
        self._summary_text = ""
        self._show_summary = False
        self._content.setText("")
        self._summary_label.setText("")
        self._summary_label.setVisible(False)
        self._is_streaming = False
        self._elapsed_timer.stop()
        self._streaming_pulse.stop()
        self._start_time = None
        self._elapsed_seconds = 0
        self._title.setText("Thinking")
        self._content.set_opacity(1.0)
        
        if self._expanded:
            self._toggle_expanded()
