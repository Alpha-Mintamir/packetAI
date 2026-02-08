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
Cursor-style Build header component.

Displays task/project title with icon:
+-----------------------------------------------+
| Build ⌘= Terminal Approval UX                  |
+-----------------------------------------------+
"""

from typing import Optional

from ...qt import QtWidgets, QtCore, QtGui


class BuildHeader(QtWidgets.QWidget):
    """
    Cursor-style Build header with task title.
    
    Structure:
    | Build [icon] Task Title                     |
    
    Features:
    - Build label with icon
    - Task/project title
    - Compact single-line design
    - Optional mode indicator (Build/Agent/Plan)
    """
    
    def __init__(self, title: str = "", mode: str = "Build", 
                 theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._title = title
        self._mode = mode
        self._theme = theme
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the build header UI"""
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(8)
        
        # Mode label (Build/Agent/Plan)
        self._mode_label = QtWidgets.QLabel(self._mode)
        font = QtGui.QFont()
        font.setPointSize(12)
        self._mode_label.setFont(font)
        layout.addWidget(self._mode_label)
        
        # Icon (workflow-like icon)
        self._icon_label = QtWidgets.QLabel("⌘≡")
        font = QtGui.QFont()
        font.setPointSize(12)
        self._icon_label.setFont(font)
        layout.addWidget(self._icon_label)
        
        # Task title
        self._title_label = QtWidgets.QLabel(self._title)
        font = QtGui.QFont()
        font.setPointSize(12)
        font.setBold(True)
        self._title_label.setFont(font)
        layout.addWidget(self._title_label)
        
        layout.addStretch()
    
    def _apply_style(self):
        """Apply Cursor-style theme"""
        if self._theme == "dark":
            mode_color = "#6e6e6e"
            icon_color = "#8b8b8b"
            title_color = "#cccccc"
        else:
            mode_color = "#656d76"
            icon_color = "#8b949e"
            title_color = "#1f2328"
        
        self.setStyleSheet(f"""
            BuildHeader {{
                background: transparent;
            }}
        """)
        
        self._mode_label.setStyleSheet(f"color: {mode_color};")
        self._icon_label.setStyleSheet(f"color: {icon_color};")
        self._title_label.setStyleSheet(f"color: {title_color};")
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def set_title(self, title: str):
        """Set the task title"""
        self._title = title
        self._title_label.setText(title)
    
    def get_title(self) -> str:
        """Get the task title"""
        return self._title
    
    def set_mode(self, mode: str):
        """Set the mode (Build/Agent/Plan)"""
        self._mode = mode
        self._mode_label.setText(mode)
    
    def get_mode(self) -> str:
        """Get the mode"""
        return self._mode
    
    def set_icon(self, icon: str):
        """Set the icon character"""
        self._icon_label.setText(icon)


class AgentModeHeader(BuildHeader):
    """
    Cursor-style Agent mode header.
    
    Specialized build header for agent operations with
    additional status indicators.
    """
    
    # Signals
    mode_changed = QtCore.Signal(str)
    
    def __init__(self, title: str = "", theme: str = "dark", parent=None):
        super().__init__(title=title, mode="Agent", theme=theme, parent=parent)
        
        self._status = "idle"
        self._setup_status_indicator()
    
    def _setup_status_indicator(self):
        """Add status indicator to the header"""
        # Insert status indicator after stretch
        layout = self.layout()
        
        # Status indicator (animated dot)
        self._status_indicator = QtWidgets.QLabel("●")
        font = QtGui.QFont()
        font.setPointSize(10)
        self._status_indicator.setFont(font)
        self._status_indicator.setVisible(False)
        
        # Insert before the stretch
        layout.insertWidget(layout.count() - 1, self._status_indicator)
        
        # Animation timer for pulsing effect
        self._pulse_timer = QtCore.QTimer(self)
        self._pulse_timer.timeout.connect(self._toggle_pulse)
        self._pulse_visible = True
    
    def _toggle_pulse(self):
        """Toggle pulse visibility for animation"""
        self._pulse_visible = not self._pulse_visible
        opacity = "1.0" if self._pulse_visible else "0.4"
        
        if self._theme == "dark":
            color = "#60a5fa" if self._status == "working" else "#22c55e"
        else:
            color = "#2563eb" if self._status == "working" else "#16a34a"
        
        self._status_indicator.setStyleSheet(
            f"color: {color}; opacity: {opacity};"
        )
    
    def set_status(self, status: str):
        """
        Set the agent status.
        
        Status values:
        - "idle": No indicator shown
        - "working": Blue pulsing indicator
        - "complete": Green indicator
        - "error": Red indicator
        """
        self._status = status
        
        if status == "idle":
            self._status_indicator.setVisible(False)
            self._pulse_timer.stop()
        elif status == "working":
            self._status_indicator.setVisible(True)
            self._status_indicator.setText("●")
            self._pulse_timer.start(500)
        elif status == "complete":
            self._status_indicator.setVisible(True)
            self._status_indicator.setText("✓")
            self._pulse_timer.stop()
            if self._theme == "dark":
                self._status_indicator.setStyleSheet("color: #22c55e;")
            else:
                self._status_indicator.setStyleSheet("color: #16a34a;")
        elif status == "error":
            self._status_indicator.setVisible(True)
            self._status_indicator.setText("✗")
            self._pulse_timer.stop()
            if self._theme == "dark":
                self._status_indicator.setStyleSheet("color: #ef4444;")
            else:
                self._status_indicator.setStyleSheet("color: #dc2626;")
    
    def get_status(self) -> str:
        """Get the current status"""
        return self._status


class ModeSelector(QtWidgets.QWidget):
    """
    Cursor-style mode selector.
    
    Shows: ∞ Agent ▾  Opus 4.5 ▾
    
    For selecting agent mode and model.
    """
    
    # Signals
    agent_changed = QtCore.Signal(str)
    model_changed = QtCore.Signal(str)
    
    def __init__(self, theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._agent = "Agent"
        self._model = "Opus 4.5"
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the mode selector UI"""
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(12)
        
        # Agent selector
        agent_container = QtWidgets.QWidget()
        agent_layout = QtWidgets.QHBoxLayout(agent_container)
        agent_layout.setContentsMargins(0, 0, 0, 0)
        agent_layout.setSpacing(4)
        
        self._agent_icon = QtWidgets.QLabel("∞")
        font = QtGui.QFont()
        font.setPointSize(12)
        self._agent_icon.setFont(font)
        agent_layout.addWidget(self._agent_icon)
        
        self._agent_label = QtWidgets.QLabel(f"{self._agent} ▾")
        font = QtGui.QFont()
        font.setPointSize(12)
        self._agent_label.setFont(font)
        agent_layout.addWidget(self._agent_label)
        
        agent_container.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        layout.addWidget(agent_container)
        
        # Model selector
        self._model_label = QtWidgets.QLabel(f"{self._model} ▾")
        font = QtGui.QFont()
        font.setPointSize(12)
        self._model_label.setFont(font)
        self._model_label.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self._model_label)
        
        layout.addStretch()
    
    def _apply_style(self):
        """Apply Cursor-style theme"""
        if self._theme == "dark":
            text_color = "#8b8b8b"
            icon_color = "#cccccc"
        else:
            text_color = "#656d76"
            icon_color = "#1f2328"
        
        self.setStyleSheet(f"""
            ModeSelector {{
                background: transparent;
            }}
        """)
        
        self._agent_icon.setStyleSheet(f"color: {icon_color};")
        self._agent_label.setStyleSheet(f"color: {text_color};")
        self._model_label.setStyleSheet(f"color: {text_color};")
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def set_agent(self, agent: str):
        """Set the agent name"""
        self._agent = agent
        self._agent_label.setText(f"{agent} ▾")
    
    def get_agent(self) -> str:
        """Get the agent name"""
        return self._agent
    
    def set_model(self, model: str):
        """Set the model name"""
        self._model = model
        self._model_label.setText(f"{model} ▾")
    
    def get_model(self) -> str:
        """Get the model name"""
        return self._model
