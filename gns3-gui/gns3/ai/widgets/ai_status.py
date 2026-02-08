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
AI Status Indicator Widget

Displays AI connection status in the status bar with visual feedback:
- Ready (green) - AI is connected and ready
- Thinking (purple pulse) - AI is processing
- Offline (grey) - AI not configured
- Error (red) - Issue with AI connection
"""

from enum import Enum
from typing import Optional

from ...qt import QtWidgets, QtCore, QtGui


class AIStatus(Enum):
    """AI connection status states"""
    READY = "ready"
    THINKING = "thinking"
    OFFLINE = "offline"
    ERROR = "error"


class PulseAnimation(QtCore.QObject):
    """Animation for the pulsing effect"""
    
    value_changed = QtCore.Signal(float)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        # Initialize _pulse_value BEFORE creating animation (animation accesses the property)
        self._pulse_value = 1.0
        self._animation = QtCore.QPropertyAnimation(self, b"pulse_value")
        self._animation.setDuration(1000)
        self._animation.setStartValue(0.5)
        self._animation.setEndValue(1.0)
        self._animation.setEasingCurve(QtCore.QEasingCurve.Type.InOutSine)
        self._animation.setLoopCount(-1)  # Infinite
    
    def get_pulse_value(self):
        return self._pulse_value
    
    def set_pulse_value(self, value):
        self._pulse_value = value
        self.value_changed.emit(value)
    
    pulse_value = QtCore.Property(float, get_pulse_value, set_pulse_value)
    
    def start(self):
        self._animation.start()
    
    def stop(self):
        self._animation.stop()
        self._pulse_value = 1.0


class AIStatusIndicator(QtWidgets.QWidget):
    """
    AI Status indicator for the status bar.
    
    Displays:
    - Status dot with color (green/purple/grey/red)
    - Status text
    - Optional message (e.g., "Processing: 45%")
    - Clickable for details/settings
    
    Signals:
        clicked: Emitted when the indicator is clicked
    """
    
    clicked = QtCore.Signal()
    
    STATUS_COLORS = {
        AIStatus.READY: "#3fb950",      # Green
        AIStatus.THINKING: "#a855f7",   # Purple
        AIStatus.OFFLINE: "#8b949e",    # Grey
        AIStatus.ERROR: "#f85149",      # Red
    }
    
    STATUS_LABELS = {
        AIStatus.READY: "AI Ready",
        AIStatus.THINKING: "AI Thinking",
        AIStatus.OFFLINE: "AI Offline",
        AIStatus.ERROR: "AI Error",
    }
    
    def __init__(self, parent=None, theme: str = "dark"):
        super().__init__(parent)
        self._status = AIStatus.OFFLINE
        self._theme = theme
        self._message = ""
        self._pulse_animation = PulseAnimation(self)
        self._pulse_animation.value_changed.connect(self._on_pulse_changed)
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the indicator UI"""
        self.setFixedHeight(22)
        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(8, 2, 8, 2)
        layout.setSpacing(6)
        
        # Status dot
        self._status_dot = QtWidgets.QLabel("●")
        self._status_dot.setFixedWidth(14)
        layout.addWidget(self._status_dot)
        
        # Status text
        self._status_label = QtWidgets.QLabel("AI Offline")
        layout.addWidget(self._status_label)
        
        # Message (optional, for progress etc.)
        self._message_label = QtWidgets.QLabel("")
        self._message_label.setVisible(False)
        layout.addWidget(self._message_label)
    
    def _apply_style(self):
        """Apply theme styling"""
        if self._theme == "dark":
            bg_color = "#21262d"
            text_color = "#e6edf3"
            hover_color = "#30363d"
        else:
            bg_color = "#f0f0f0"
            text_color = "#333333"
            hover_color = "#e0e0e0"
        
        self.setStyleSheet(f"""
            AIStatusIndicator {{
                background-color: {bg_color};
                border-radius: 4px;
            }}
            AIStatusIndicator:hover {{
                background-color: {hover_color};
            }}
            QLabel {{
                color: {text_color};
                font-size: 11px;
            }}
        """)
        
        self._update_status_display()
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def set_status(self, status: AIStatus, message: str = ""):
        """
        Set the AI status.
        
        :param status: AIStatus enum value
        :param message: Optional message to display
        """
        old_status = self._status
        self._status = status
        self._message = message
        
        # Handle thinking animation
        if status == AIStatus.THINKING:
            self._pulse_animation.start()
        else:
            self._pulse_animation.stop()
        
        self._update_status_display()
    
    def _update_status_display(self):
        """Update the visual display"""
        color = self.STATUS_COLORS.get(self._status, "#8b949e")
        label = self.STATUS_LABELS.get(self._status, "AI")
        
        # Update dot color
        self._status_dot.setStyleSheet(f"color: {color};")
        
        # Update label
        self._status_label.setText(label)
        
        # Update message
        if self._message:
            self._message_label.setText(f"• {self._message}")
            self._message_label.setVisible(True)
        else:
            self._message_label.setVisible(False)
    
    def _on_pulse_changed(self, value):
        """Handle pulse animation value change"""
        if self._status == AIStatus.THINKING:
            color = self.STATUS_COLORS[AIStatus.THINKING]
            # Adjust opacity based on pulse value
            opacity = int(value * 255)
            self._status_dot.setStyleSheet(f"color: rgba({168}, {85}, {247}, {opacity});")
    
    def mousePressEvent(self, event):
        """Handle mouse click"""
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)
    
    def get_status(self) -> AIStatus:
        """Get current status"""
        return self._status
    
    def is_ready(self) -> bool:
        """Check if AI is ready"""
        return self._status == AIStatus.READY
    
    def is_thinking(self) -> bool:
        """Check if AI is thinking"""
        return self._status == AIStatus.THINKING


class AIStatusManager(QtCore.QObject):
    """
    Manager for AI status across the application.
    
    Provides a centralized way to update AI status from various components.
    
    Signals:
        status_changed: Emitted when status changes (status, message)
    """
    
    status_changed = QtCore.Signal(AIStatus, str)
    
    _instance = None
    
    def __init__(self):
        super().__init__()
        self._status = AIStatus.OFFLINE
        self._message = ""
        self._indicators = []
    
    @classmethod
    def instance(cls):
        """Get singleton instance"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    def register_indicator(self, indicator: AIStatusIndicator):
        """Register a status indicator to receive updates"""
        self._indicators.append(indicator)
        indicator.set_status(self._status, self._message)
    
    def unregister_indicator(self, indicator: AIStatusIndicator):
        """Unregister a status indicator"""
        if indicator in self._indicators:
            self._indicators.remove(indicator)
    
    def set_status(self, status: AIStatus, message: str = ""):
        """
        Set AI status globally.
        
        :param status: AIStatus enum value
        :param message: Optional message
        """
        self._status = status
        self._message = message
        
        # Update all registered indicators
        for indicator in self._indicators:
            indicator.set_status(status, message)
        
        self.status_changed.emit(status, message)
    
    def set_ready(self):
        """Set status to ready"""
        self.set_status(AIStatus.READY)
    
    def set_thinking(self, message: str = ""):
        """Set status to thinking"""
        self.set_status(AIStatus.THINKING, message)
    
    def set_offline(self):
        """Set status to offline"""
        self.set_status(AIStatus.OFFLINE)
    
    def set_error(self, message: str = ""):
        """Set status to error"""
        self.set_status(AIStatus.ERROR, message)
    
    def get_status(self) -> AIStatus:
        """Get current status"""
        return self._status
