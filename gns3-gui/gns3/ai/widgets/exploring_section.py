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
Cursor-style Exploring/Collapsible section widget.

Features:
- Chevron (▼/▶) for expand/collapse
- Title (e.g., "Exploring")
- Summary text in faded gray when collapsed
- Smooth collapse/expand animation
- Faded text transitions
"""

from typing import Optional

from ...qt import QtWidgets, QtCore, QtGui


class FadingLabel(QtWidgets.QLabel):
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


class ExploringSection(QtWidgets.QWidget):
    """
    Cursor-style collapsible section with faded summary.
    
    Structure:
    +-----------------------------------------------+
    | Exploring ▼                                   |
    +-----------------------------------------------+
    | Now let me update the widgets init.py to      |
    | export the new widget and mark the current    |
    | todo as complete, then move to modifying...   |
    +-----------------------------------------------+
    
    When collapsed, shows summary text in faded style.
    When expanded, shows full content.
    """
    
    # Signals
    expanded_changed = QtCore.Signal(bool)
    
    def __init__(self, title: str = "Exploring", theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._title_text = title
        self._theme = theme
        self._expanded = True
        self._summary_text = ""
        self._content_text = ""
        
        self._setup_ui()
        self._setup_animations()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the collapsible section UI"""
        self._main_layout = QtWidgets.QVBoxLayout(self)
        self._main_layout.setContentsMargins(0, 6, 0, 6)
        self._main_layout.setSpacing(4)
        
        # Header with chevron and title
        self._header = QtWidgets.QWidget()
        header_layout = QtWidgets.QHBoxLayout(self._header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(4)
        
        # Title with chevron
        self._title_label = QtWidgets.QLabel(f"{self._title_text} ▼")
        font = QtGui.QFont()
        font.setPointSize(12)
        self._title_label.setFont(font)
        header_layout.addWidget(self._title_label)
        
        header_layout.addStretch()
        
        # Make header clickable
        self._header.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._header.mousePressEvent = lambda e: self._toggle_expanded()
        
        self._main_layout.addWidget(self._header)
        
        # Content container
        self._content_container = QtWidgets.QWidget()
        content_layout = QtWidgets.QVBoxLayout(self._content_container)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(4)
        
        # Summary text (shown when collapsed, faded)
        self._summary_label = FadingLabel()
        self._summary_label.setWordWrap(True)
        self._summary_label.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
        )
        font = QtGui.QFont()
        font.setPointSize(12)
        self._summary_label.setFont(font)
        content_layout.addWidget(self._summary_label)
        
        # Full content (shown when expanded)
        self._content_label = FadingLabel()
        self._content_label.setWordWrap(True)
        self._content_label.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self._content_label.setFont(font)
        self._content_label.setVisible(False)
        content_layout.addWidget(self._content_label)
        
        self._main_layout.addWidget(self._content_container)
    
    def _setup_animations(self):
        """Setup fade animations for smooth transitions"""
        # Fade out summary when expanding
        self._summary_fade_out = QtCore.QPropertyAnimation(self._summary_label, b"opacity")
        self._summary_fade_out.setDuration(200)
        self._summary_fade_out.setStartValue(1.0)
        self._summary_fade_out.setEndValue(0.0)
        self._summary_fade_out.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        self._summary_fade_out.finished.connect(self._on_summary_fade_out_finished)
        
        # Fade in content when expanding
        self._content_fade_in = QtCore.QPropertyAnimation(self._content_label, b"opacity")
        self._content_fade_in.setDuration(200)
        self._content_fade_in.setStartValue(0.0)
        self._content_fade_in.setEndValue(1.0)
        self._content_fade_in.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        
        # Fade out content when collapsing
        self._content_fade_out = QtCore.QPropertyAnimation(self._content_label, b"opacity")
        self._content_fade_out.setDuration(200)
        self._content_fade_out.setStartValue(1.0)
        self._content_fade_out.setEndValue(0.0)
        self._content_fade_out.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        self._content_fade_out.finished.connect(self._on_content_fade_out_finished)
        
        # Fade in summary when collapsing
        self._summary_fade_in = QtCore.QPropertyAnimation(self._summary_label, b"opacity")
        self._summary_fade_in.setDuration(200)
        self._summary_fade_in.setStartValue(0.0)
        self._summary_fade_in.setEndValue(1.0)
        self._summary_fade_in.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
    
    def _on_summary_fade_out_finished(self):
        """Called when summary fade out completes"""
        self._summary_label.setVisible(False)
        self._content_label.setVisible(True)
        self._content_label.set_opacity(0.0)
        self._content_fade_in.start()
    
    def _on_content_fade_out_finished(self):
        """Called when content fade out completes"""
        self._content_label.setVisible(False)
        self._summary_label.setVisible(True)
        self._summary_label.set_opacity(0.0)
        self._summary_fade_in.start()
    
    def _toggle_expanded(self):
        """Toggle expanded/collapsed state with animation"""
        self._expanded = not self._expanded
        
        # Update chevron
        chevron = "▼" if self._expanded else "▶"
        self._title_label.setText(f"{self._title_text} {chevron}")
        
        if self._expanded:
            # Expanding: fade out summary, fade in content
            if self._content_text:
                self._summary_fade_out.start()
            else:
                # No full content, just hide summary
                self._summary_label.setVisible(False)
        else:
            # Collapsing: fade out content, fade in summary
            if self._summary_text:
                self._content_fade_out.start()
            else:
                # No summary, just hide content
                self._content_label.setVisible(False)
        
        self.expanded_changed.emit(self._expanded)
    
    def _apply_style(self):
        """Apply Cursor-style theme with faded colors"""
        if self._theme == "dark":
            title_color = "#6e6e6e"
            summary_color = "#8b8b8b"
            content_color = "#cccccc"
        else:
            title_color = "#8b949e"
            summary_color = "#656d76"
            content_color = "#1f2328"
        
        self.setStyleSheet(f"""
            ExploringSection {{
                background: transparent;
            }}
        """)
        
        self._title_label.setStyleSheet(f"color: {title_color};")
        self._summary_label.setStyleSheet(f"""
            color: {summary_color};
            padding-left: 4px;
            line-height: 1.5;
        """)
        self._content_label.setStyleSheet(f"""
            color: {content_color};
            padding-left: 4px;
            line-height: 1.5;
        """)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def set_title(self, title: str):
        """Set the section title"""
        self._title_text = title
        chevron = "▼" if self._expanded else "▶"
        self._title_label.setText(f"{title} {chevron}")
    
    def set_summary(self, summary: str):
        """Set the summary text (shown when collapsed)"""
        self._summary_text = summary
        self._summary_label.setText(summary)
        
        # If collapsed and no content is visible, show summary
        if not self._expanded:
            self._summary_label.setVisible(True)
            self._content_label.setVisible(False)
    
    def set_content(self, content: str):
        """Set the full content text (shown when expanded)"""
        self._content_text = content
        self._content_label.setText(content)
        
        # If expanded and no summary is visible, show content
        if self._expanded:
            self._content_label.setVisible(True)
            self._summary_label.setVisible(False)
    
    def append_content(self, text: str):
        """Append text to the content"""
        self._content_text += text
        self._content_label.setText(self._content_text)
    
    def set_expanded(self, expanded: bool):
        """Set expanded state (without animation)"""
        if self._expanded != expanded:
            self._expanded = expanded
            
            chevron = "▼" if self._expanded else "▶"
            self._title_label.setText(f"{self._title_text} {chevron}")
            
            if self._expanded:
                self._summary_label.setVisible(False)
                self._content_label.setVisible(True)
                self._content_label.set_opacity(1.0)
            else:
                self._content_label.setVisible(False)
                self._summary_label.setVisible(True)
                self._summary_label.set_opacity(1.0)
            
            self.expanded_changed.emit(self._expanded)
    
    def is_expanded(self) -> bool:
        """Check if section is expanded"""
        return self._expanded
    
    def get_summary(self) -> str:
        """Get summary text"""
        return self._summary_text
    
    def get_content(self) -> str:
        """Get full content text"""
        return self._content_text
    
    def clear(self):
        """Clear all content"""
        self._summary_text = ""
        self._content_text = ""
        self._summary_label.setText("")
        self._content_label.setText("")


class StatusSection(ExploringSection):
    """
    Cursor-style status section showing agent activity.
    
    Predefined section types:
    - Exploring: "Exploring ▼" with summary of exploration
    - Planning: "Planning ▼" with planning summary
    - Executing: "Executing ▼" with execution progress
    """
    
    def __init__(self, section_type: str = "exploring", theme: str = "dark", parent=None):
        # Map section type to title
        titles = {
            "exploring": "Exploring",
            "planning": "Planning",
            "executing": "Executing",
            "thinking": "Thinking",
            "reviewing": "Reviewing",
        }
        title = titles.get(section_type, section_type.title())
        
        super().__init__(title=title, theme=theme, parent=parent)
        
        self._section_type = section_type
    
    def get_section_type(self) -> str:
        """Get the section type"""
        return self._section_type
