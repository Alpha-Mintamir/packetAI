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
Animated typing indicator with bouncing dots
"""

from ...qt import QtWidgets, QtCore, QtGui


class BouncingDot(QtWidgets.QWidget):
    """A single bouncing dot"""
    
    def __init__(self, color: str = "#43A047", size: int = 8, parent=None):
        super().__init__(parent)
        self._color = QtGui.QColor(color)
        self._size = size
        self._offset = 0
        
        self.setFixedSize(size, size * 2)
    
    def set_offset(self, offset: float):
        """Set the vertical bounce offset"""
        self._offset = offset
        self.update()
    
    def set_color(self, color: str):
        """Set the dot color"""
        self._color = QtGui.QColor(color)
        self.update()
    
    def paintEvent(self, event):
        """Draw the dot"""
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        
        painter.setBrush(QtGui.QBrush(self._color))
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        
        # Draw circle with vertical offset
        y = self._size // 2 + int(self._offset)
        painter.drawEllipse(0, y, self._size, self._size)
        
        painter.end()


class TypingIndicator(QtWidgets.QFrame):
    """
    Animated typing indicator with three bouncing dots
    """
    
    def __init__(self, theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._dots = []
        self._animations = []
        self._animation_group = None
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the indicator UI"""
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)
        
        # AI avatar
        avatar_label = QtWidgets.QLabel()
        avatar_pixmap = self._create_avatar()
        avatar_label.setPixmap(avatar_pixmap)
        layout.addWidget(avatar_label)
        
        # "AI is thinking" text
        self.text_label = QtWidgets.QLabel("AI is thinking")
        font = QtGui.QFont()
        font.setPointSize(10)
        font.setItalic(True)
        self.text_label.setFont(font)
        layout.addWidget(self.text_label)
        
        # Bouncing dots
        dot_color = "#43A047" if self._theme == "light" else "#81C784"
        for i in range(3):
            dot = BouncingDot(dot_color, size=6, parent=self)
            self._dots.append(dot)
            layout.addWidget(dot)
        
        layout.addStretch()
        
        # Setup animations
        self._setup_animations()
        
        self.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
    
    def _create_avatar(self):
        """Create AI avatar"""
        pixmap = QtGui.QPixmap(24, 24)
        pixmap.fill(QtCore.Qt.GlobalColor.transparent)
        
        painter = QtGui.QPainter(pixmap)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        
        # Draw green circle
        painter.setBrush(QtGui.QBrush(QtGui.QColor("#43A047")))
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.drawEllipse(0, 0, 24, 24)
        
        # Draw "AI" text
        painter.setPen(QtGui.QColor("#FFFFFF"))
        font = QtGui.QFont()
        font.setPointSize(8)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(pixmap.rect(), QtCore.Qt.AlignmentFlag.AlignCenter, "AI")
        
        painter.end()
        return pixmap
    
    def _setup_animations(self):
        """Setup bouncing dot animations"""
        self._animation_group = QtCore.QParallelAnimationGroup(self)
        
        for i, dot in enumerate(self._dots):
            # Create a sequential animation for each dot
            seq = QtCore.QSequentialAnimationGroup()
            
            # Delay before starting (stagger effect)
            seq.addPause(i * 150)
            
            # Create bounce animation using a timer-based approach
            bounce_timer = QtCore.QTimer(self)
            bounce_timer.setInterval(50)
            
            # Store timer reference
            dot._bounce_timer = bounce_timer
            dot._bounce_phase = i * (2 * 3.14159 / 3)  # Offset each dot
            
            def make_update_func(d):
                def update_bounce():
                    import math
                    d._bounce_phase += 0.2
                    offset = -4 * abs(math.sin(d._bounce_phase))
                    d.set_offset(offset)
                return update_bounce
            
            bounce_timer.timeout.connect(make_update_func(dot))
    
    def _apply_style(self):
        """Apply theme styling"""
        if self._theme == "dark":
            bg_color = "#424242"
            text_color = "#DEDEDE"
            border_color = "#666666"
        else:
            bg_color = "#F5F5F5"
            text_color = "#666666"
            border_color = "#E0E0E0"
        
        self.setStyleSheet(f"""
            TypingIndicator {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                border-radius: 8px;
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
        
        # Update dot colors
        dot_color = "#43A047" if theme == "light" else "#81C784"
        for dot in self._dots:
            dot.set_color(dot_color)
    
    def start(self):
        """Start the animation"""
        for dot in self._dots:
            if hasattr(dot, '_bounce_timer'):
                dot._bounce_timer.start()
        self.setVisible(True)
    
    def stop(self):
        """Stop the animation"""
        for dot in self._dots:
            if hasattr(dot, '_bounce_timer'):
                dot._bounce_timer.stop()
                dot.set_offset(0)
        self.setVisible(False)
    
    def showEvent(self, event):
        """Start animation when shown"""
        super().showEvent(event)
        self.start()
    
    def hideEvent(self, event):
        """Stop animation when hidden"""
        self.stop()
        super().hideEvent(event)
