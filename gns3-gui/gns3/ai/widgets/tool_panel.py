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
Collapsible tool execution panel widget with enhanced UX
"""

from enum import Enum
from datetime import datetime
import time
import math

from ...qt import QtWidgets, QtCore, QtGui


class ToolStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    ERROR = "error"


class SpinnerWidget(QtWidgets.QWidget):
    """Animated spinner for running status"""
    
    def __init__(self, size: int = 16, parent=None):
        super().__init__(parent)
        self._size = size
        self._angle = 0
        self._color = QtGui.QColor("#2196F3")
        
        self.setFixedSize(size, size)
        
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._rotate)
    
    def start(self):
        """Start spinning"""
        self._timer.start(50)
    
    def stop(self):
        """Stop spinning"""
        self._timer.stop()
        self._angle = 0
        self.update()
    
    def set_color(self, color: QtGui.QColor):
        """Set spinner color"""
        self._color = color
        self.update()
    
    def _rotate(self):
        """Rotate the spinner"""
        self._angle = (self._angle + 30) % 360
        self.update()
    
    def paintEvent(self, event):
        """Paint the spinner"""
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        
        # Center and size
        center = self._size // 2
        radius = self._size // 2 - 2
        
        # Draw spinning arc
        pen = QtGui.QPen(self._color)
        pen.setWidth(2)
        pen.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        
        # Draw arc segments with varying opacity
        for i in range(8):
            angle = self._angle + i * 45
            opacity = 1.0 - (i * 0.1)
            color = QtGui.QColor(self._color)
            color.setAlphaF(max(0.2, opacity))
            painter.setPen(QtGui.QPen(color, 2, QtCore.Qt.PenStyle.SolidLine, QtCore.Qt.PenCapStyle.RoundCap))
            
            rad = math.radians(angle)
            x1 = center + int((radius - 3) * math.cos(rad))
            y1 = center + int((radius - 3) * math.sin(rad))
            x2 = center + int(radius * math.cos(rad))
            y2 = center + int(radius * math.sin(rad))
            painter.drawLine(x1, y1, x2, y2)
        
        painter.end()


class ToolPanel(QtWidgets.QFrame):
    """
    Collapsible panel showing tool execution status
    
    Enhanced features:
    - Animated spinner during execution
    - Live elapsed time counter
    - Retry button on failure
    - Cancel button to stop running tasks
    - Auto-timeout after max duration
    - Readable parameter formatting
    """
    
    # Signals
    retry_requested = QtCore.Signal(str, dict)  # (tool_name, params)
    cancel_requested = QtCore.Signal(str)  # tool_name
    
    # Max execution time before auto-timeout (seconds)
    MAX_EXECUTION_TIME = 120  # 2 minutes
    
    def __init__(self, tool_name: str, params: dict = None, 
                 theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._tool_name = tool_name
        self._params = params or {}
        self._theme = theme
        self._status = ToolStatus.PENDING
        self._expanded = False
        self._start_time = None
        self._end_time = None
        self._result = None
        self._error_message = None
        self._duration_timer = None
        self._timeout_timer = None
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the panel UI"""
        self._main_layout = QtWidgets.QVBoxLayout(self)
        self._main_layout.setContentsMargins(8, 6, 8, 6)
        self._main_layout.setSpacing(4)
        
        # Header (always visible)
        self._header = QtWidgets.QWidget()
        header_layout = QtWidgets.QHBoxLayout(self._header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(8)
        
        # Expand/collapse button
        self._expand_btn = QtWidgets.QPushButton()
        self._expand_btn.setFixedSize(20, 20)
        self._expand_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._expand_btn.clicked.connect(self._toggle_expanded)
        self._update_expand_button()
        header_layout.addWidget(self._expand_btn)
        
        # Status indicator container (holds either static icon or spinner)
        self._status_container = QtWidgets.QStackedWidget()
        self._status_container.setFixedSize(18, 18)
        
        # Static status indicator
        self._status_indicator = QtWidgets.QLabel()
        self._status_indicator.setFixedSize(16, 16)
        self._status_container.addWidget(self._status_indicator)
        
        # Spinner for running state
        self._spinner = SpinnerWidget(16)
        self._status_container.addWidget(self._spinner)
        
        self._update_status_indicator()
        header_layout.addWidget(self._status_container)
        
        # Tool name and brief info
        self._title_label = QtWidgets.QLabel()
        self._title_label.setFont(self._get_bold_font())
        self._update_title()
        header_layout.addWidget(self._title_label)
        
        header_layout.addStretch()
        
        # Duration label (live counter)
        self._duration_label = QtWidgets.QLabel()
        self._duration_label.setFont(self._get_small_font())
        self._duration_label.setMinimumWidth(50)
        header_layout.addWidget(self._duration_label)
        
        # Cancel button (visible when running)
        self._cancel_btn = QtWidgets.QPushButton("✕")
        self._cancel_btn.setFixedSize(24, 24)
        self._cancel_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._cancel_btn.setToolTip("Cancel")
        self._cancel_btn.clicked.connect(self._on_cancel)
        self._cancel_btn.setVisible(False)
        header_layout.addWidget(self._cancel_btn)
        
        self._main_layout.addWidget(self._header)
        
        # Make header clickable
        self._header.mousePressEvent = lambda e: self._toggle_expanded()
        self._header.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        
        # Details section (collapsible)
        self._details = QtWidgets.QWidget()
        details_layout = QtWidgets.QVBoxLayout(self._details)
        details_layout.setContentsMargins(28, 4, 0, 0)
        details_layout.setSpacing(4)
        
        # Parameters section with readable formatting
        if self._params:
            params_header = QtWidgets.QLabel("<b>Parameters:</b>")
            details_layout.addWidget(params_header)
            
            # Create a formatted view of parameters
            params_widget = QtWidgets.QWidget()
            params_layout = QtWidgets.QFormLayout(params_widget)
            params_layout.setContentsMargins(8, 0, 0, 0)
            params_layout.setSpacing(2)
            
            for key, value in self._params.items():
                # Format the key nicely
                key_label = QtWidgets.QLabel(f"{self._format_param_key(key)}:")
                key_label.setFont(self._get_small_font())
                key_label.setStyleSheet("color: #888;")
                
                # Format the value
                value_label = QtWidgets.QLabel(self._format_param_value(value))
                value_label.setFont(self._get_small_font())
                value_label.setWordWrap(True)
                
                params_layout.addRow(key_label, value_label)
            
            details_layout.addWidget(params_widget)
        
        # Result section (will be populated later)
        self._result_label = QtWidgets.QLabel()
        self._result_label.setWordWrap(True)
        self._result_label.setFont(self._get_small_font())
        self._result_label.setVisible(False)
        details_layout.addWidget(self._result_label)
        
        # Retry button (hidden by default, shown on error)
        self._retry_btn = QtWidgets.QPushButton("Retry")
        self._retry_btn.setFixedSize(70, 24)
        self._retry_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._retry_btn.clicked.connect(self._on_retry)
        self._retry_btn.setVisible(False)
        details_layout.addWidget(self._retry_btn, alignment=QtCore.Qt.AlignmentFlag.AlignRight)
        
        self._details.setVisible(False)
        self._main_layout.addWidget(self._details)
        
        self.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
    
    def _format_param_key(self, key: str) -> str:
        """Format parameter key for display"""
        # Convert snake_case to Title Case
        return key.replace("_", " ").title()
    
    def _format_param_value(self, value) -> str:
        """Format parameter value for display"""
        if isinstance(value, bool):
            return "Yes" if value else "No"
        elif isinstance(value, (list, tuple)):
            return ", ".join(str(v) for v in value)
        elif isinstance(value, dict):
            return ", ".join(f"{k}: {v}" for k, v in value.items())
        else:
            return str(value)
    
    def _on_retry(self):
        """Handle retry button click"""
        self.retry_requested.emit(self._tool_name, self._params)
    
    def _on_cancel(self):
        """Handle cancel button click"""
        self.cancel_requested.emit(self._tool_name)
        self._force_complete("Cancelled by user")
    
    def _on_timeout(self):
        """Handle timeout - auto-complete after max duration"""
        if self._status == ToolStatus.RUNNING:
            self._force_complete("Completed (timed out)")
    
    def _force_complete(self, message: str = "Completed"):
        """Force complete the panel (for cancel/timeout)"""
        self._status = ToolStatus.SUCCESS
        self._end_time = time.time()
        
        # Stop timers
        if self._duration_timer:
            self._duration_timer.stop()
        if self._timeout_timer:
            self._timeout_timer.stop()
        
        self._update_status_indicator()
        self._update_duration()
        self._apply_style()
        
        # Hide cancel button
        self._cancel_btn.setVisible(False)
        
        # Show completion message
        self._result_label.setText(f"<b>Status:</b> {message}")
        self._result_label.setVisible(True)
    
    def _get_bold_font(self):
        font = QtGui.QFont()
        font.setBold(True)
        font.setPointSize(9)
        return font
    
    def _get_small_font(self):
        font = QtGui.QFont()
        font.setPointSize(9)
        return font
    
    def _update_expand_button(self):
        """Update expand/collapse button text"""
        self._expand_btn.setText("+" if not self._expanded else "-")
    
    def _update_title(self):
        """Update title based on tool name and params"""
        # Create a readable title
        title = self._tool_name.replace("_", " ").title()
        
        # Add brief param info
        if "name" in self._params:
            title += f' "{self._params["name"]}"'
        elif "node_name" in self._params:
            title += f' "{self._params["node_name"]}"'
        elif "template_name" in self._params:
            title += f' ({self._params["template_name"]})'
        
        self._title_label.setText(title)
    
    def _update_status_indicator(self):
        """Update status indicator - show spinner for running, static icon for others"""
        if self._status == ToolStatus.RUNNING:
            # Show spinner
            self._status_container.setCurrentWidget(self._spinner)
            spinner_color = QtGui.QColor("#2196F3") if self._theme == "light" else QtGui.QColor("#64B5F6")
            self._spinner.set_color(spinner_color)
            self._spinner.start()
        else:
            # Show static icon
            self._spinner.stop()
            self._status_container.setCurrentWidget(self._status_indicator)
            
            pixmap = QtGui.QPixmap(16, 16)
            pixmap.fill(QtCore.Qt.GlobalColor.transparent)
            
            painter = QtGui.QPainter(pixmap)
            painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
            
            if self._status == ToolStatus.PENDING:
                color = QtGui.QColor("#9E9E9E")  # Gray
                text = "○"
            elif self._status == ToolStatus.SUCCESS:
                color = QtGui.QColor("#4CAF50")  # Green
                text = "✓"
            else:  # ERROR
                color = QtGui.QColor("#F44336")  # Red
                text = "✗"
            
            painter.setPen(color)
            font = QtGui.QFont()
            font.setPointSize(12)
            font.setBold(True)
            painter.setFont(font)
            painter.drawText(pixmap.rect(), QtCore.Qt.AlignmentFlag.AlignCenter, text)
            
            painter.end()
            self._status_indicator.setPixmap(pixmap)
    
    def _update_duration(self):
        """Update duration label"""
        if self._start_time:
            if self._end_time:
                duration = self._end_time - self._start_time
            else:
                duration = time.time() - self._start_time
            
            if duration < 1:
                text = f"{int(duration * 1000)}ms"
            else:
                text = f"{duration:.1f}s"
            
            self._duration_label.setText(text)
    
    def _toggle_expanded(self):
        """Toggle expanded state"""
        self._expanded = not self._expanded
        self._details.setVisible(self._expanded)
        self._update_expand_button()
    
    def _apply_style(self):
        """Apply theme styling"""
        if self._theme == "dark":
            bg_color = "#3E3E3E"
            text_color = "#DEDEDE"
            border_color = "#555555"
            retry_bg = "#5C4033"
            retry_hover = "#7D5A44"
        else:
            bg_color = "#FAFAFA"
            text_color = "#333333"
            border_color = "#E0E0E0"
            retry_bg = "#FFEBEE"
            retry_hover = "#FFCDD2"
        
        # Status-based border color
        if self._status == ToolStatus.SUCCESS:
            border_color = "#4CAF50" if self._theme == "dark" else "#81C784"
        elif self._status == ToolStatus.ERROR:
            border_color = "#F44336" if self._theme == "dark" else "#E57373"
        elif self._status == ToolStatus.RUNNING:
            border_color = "#2196F3" if self._theme == "dark" else "#64B5F6"
        
        self.setStyleSheet(f"""
            ToolPanel {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                border-radius: 6px;
                border-left: 3px solid {border_color};
            }}
            QLabel {{
                color: {text_color};
                background: transparent;
            }}
            QPushButton {{
                background-color: transparent;
                border: 1px solid {border_color};
                border-radius: 3px;
                color: {text_color};
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {border_color};
            }}
            QPushButton#retryBtn {{
                background-color: {retry_bg};
                border: 1px solid #F44336;
                color: #F44336;
            }}
            QPushButton#retryBtn:hover {{
                background-color: {retry_hover};
            }}
            QPushButton#cancelBtn {{
                background-color: transparent;
                border: none;
                color: #888888;
                font-size: 14px;
                font-weight: bold;
            }}
            QPushButton#cancelBtn:hover {{
                color: #F44336;
                background-color: {"#4a4a4a" if self._theme == "dark" else "#f0f0f0"};
                border-radius: 4px;
            }}
        """)
        
        # Set object names for button styling
        if hasattr(self, '_retry_btn'):
            self._retry_btn.setObjectName("retryBtn")
        if hasattr(self, '_cancel_btn'):
            self._cancel_btn.setObjectName("cancelBtn")
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def start(self):
        """Mark tool as running"""
        self._status = ToolStatus.RUNNING
        self._start_time = time.time()
        self._update_status_indicator()
        self._apply_style()
        
        # Show cancel button
        self._cancel_btn.setVisible(True)
        
        # Start duration timer
        self._duration_timer = QtCore.QTimer(self)
        self._duration_timer.timeout.connect(self._update_duration)
        self._duration_timer.start(100)
        
        # Start timeout timer (auto-complete after MAX_EXECUTION_TIME)
        self._timeout_timer = QtCore.QTimer(self)
        self._timeout_timer.setSingleShot(True)
        self._timeout_timer.timeout.connect(self._on_timeout)
        self._timeout_timer.start(self.MAX_EXECUTION_TIME * 1000)
    
    def complete(self, result: dict = None):
        """Mark tool as completed successfully"""
        self._status = ToolStatus.SUCCESS
        self._end_time = time.time()
        self._result = result
        
        # Stop timers
        if self._duration_timer:
            self._duration_timer.stop()
        if self._timeout_timer:
            self._timeout_timer.stop()
        
        # Hide cancel button
        self._cancel_btn.setVisible(False)
        
        self._update_status_indicator()
        self._update_duration()
        self._apply_style()
        
        # Show result summary
        if result:
            if "message" in result:
                self._result_label.setText(f"<b>Result:</b> {result['message']}")
            elif "success" in result:
                self._result_label.setText(f"<b>Result:</b> Success")
            self._result_label.setVisible(True)
    
    def fail(self, error: str):
        """Mark tool as failed"""
        self._status = ToolStatus.ERROR
        self._end_time = time.time()
        self._error_message = error
        
        # Stop timers
        if self._duration_timer:
            self._duration_timer.stop()
        if self._timeout_timer:
            self._timeout_timer.stop()
        
        # Hide cancel button, show retry
        self._cancel_btn.setVisible(False)
        
        self._update_status_indicator()
        self._update_duration()
        self._apply_style()
        
        # Show error
        self._result_label.setText(f"<b>Error:</b> {error}")
        self._result_label.setStyleSheet("color: #F44336;")
        self._result_label.setVisible(True)
        
        # Show retry button
        self._retry_btn.setVisible(True)
        
        # Auto-expand on error
        if not self._expanded:
            self._toggle_expanded()
    
    def get_status(self) -> ToolStatus:
        """Get current status"""
        return self._status
