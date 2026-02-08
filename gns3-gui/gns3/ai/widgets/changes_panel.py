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
Cursor-style compact changes panel.

Single row at the bottom:
| > 17 Files            [Undo All] [Keep All] [Review] |
"""

from typing import List, Dict, Any, Optional
from enum import Enum
from dataclasses import dataclass

from ...qt import QtWidgets, QtCore, QtGui


class ChangeType(Enum):
    ADDITION = "addition"
    DELETION = "deletion"
    MODIFICATION = "modification"


@dataclass
class Change:
    id: str
    type: ChangeType
    category: str  # "node", "link", "config"
    description: str
    details: Optional[Dict[str, Any]] = None


class ChangesPanel(QtWidgets.QWidget):
    """
    Cursor-style compact changes panel - single row.
    
    Layout:
    | > 3 Nodes, 2 Links     [Undo All] [Keep All] [Review] |
    """
    
    undo_all = QtCore.Signal()
    keep_all = QtCore.Signal()
    review_requested = QtCore.Signal()
    
    def __init__(self, theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._changes: List[Change] = []
        self._expanded = False
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup single row layout"""
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)
        
        # Chevron + count - larger
        self._chevron = QtWidgets.QLabel(">")
        font = QtGui.QFont()
        font.setPointSize(12)
        font.setBold(True)
        self._chevron.setFont(font)
        self._chevron.setFixedWidth(16)
        self._chevron.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self._chevron)
        
        # Summary text - larger and bolder
        self._summary = QtWidgets.QLabel("0 Changes")
        font = QtGui.QFont()
        font.setPointSize(14)
        font.setBold(True)
        self._summary.setFont(font)
        self._summary.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self._summary)
        
        layout.addStretch()
        
        # Undo All button
        self._undo_btn = QtWidgets.QPushButton("Undo All")
        self._undo_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._undo_btn.clicked.connect(self.undo_all.emit)
        layout.addWidget(self._undo_btn)
        
        # Keep All button
        self._keep_btn = QtWidgets.QPushButton("Keep All")
        self._keep_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._keep_btn.clicked.connect(self.keep_all.emit)
        layout.addWidget(self._keep_btn)
        
        # Review button (highlighted)
        self._review_btn = QtWidgets.QPushButton("Review")
        self._review_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._review_btn.clicked.connect(self.review_requested.emit)
        layout.addWidget(self._review_btn)
        
        self.setFixedHeight(52)
    
    def _update_summary(self):
        """Update the summary text"""
        if not self._changes:
            self._summary.setText("0 Changes")
            return
        
        counts = {}
        for c in self._changes:
            cat = c.category.title()
            if not cat.endswith("s"):
                cat += "s"
            counts[cat] = counts.get(cat, 0) + 1
        
        parts = []
        for cat, n in counts.items():
            if n == 1:
                cat = cat[:-1]  # Remove trailing 's'
            parts.append(f"{n} {cat}")
        
        self._summary.setText(", ".join(parts) if parts else "0 Changes")
    
    def _apply_style(self):
        """Apply Cursor-style theme"""
        if self._theme == "dark":
            bg = "#252526"
            text = "#cccccc"
            dim = "#8b8b8b"
            border = "#3c3c3c"
            btn_bg = "#2d2d2d"
            btn_text = "#cccccc"
            btn_border = "#3c3c3c"
            review_bg = "#0e639c"
        else:
            bg = "#f6f8fa"
            text = "#1f2328"
            dim = "#656d76"
            border = "#d0d7de"
            btn_bg = "#ffffff"
            btn_text = "#1f2328"
            btn_border = "#d0d7de"
            review_bg = "#0969da"
        
        self.setStyleSheet(f"""
            ChangesPanel {{
                background-color: {bg};
                border-top: 1px solid {border};
            }}
        """)
        
        self._chevron.setStyleSheet(f"color: {dim};")
        self._summary.setStyleSheet(f"color: {text};")
        
        btn_style = f"""
            QPushButton {{
                background-color: {btn_bg};
                color: {btn_text};
                border: 1px solid {btn_border};
                border-radius: 4px;
                padding: 6px 14px;
                font-size: 13px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {border};
            }}
        """
        self._undo_btn.setStyleSheet(btn_style)
        self._keep_btn.setStyleSheet(btn_style)
        
        # Review button is highlighted
        self._review_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {review_bg};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 14px;
                font-size: 13px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {"#1177bb" if self._theme == "dark" else "#0860ca"};
            }}
        """)
    
    def set_theme(self, theme: str):
        self._theme = theme
        self._apply_style()
    
    def add_change(self, change: Change):
        """Add a change"""
        self._changes.append(change)
        self._update_summary()
    
    def set_changes(self, changes: List[Change]):
        """Set all changes"""
        self._changes = changes.copy()
        self._update_summary()
    
    def set_changes_from_preview(self, preview_data: Dict[str, Any]):
        """Set changes from preview data"""
        self.clear()
        
        # Node additions
        for node in preview_data.get("nodes", {}).get("additions", []):
            self.add_change(Change(
                id=f"add_{node.get('name', 'x')}",
                type=ChangeType.ADDITION,
                category="node",
                description=f"Create node '{node.get('name', '')}'",
                details=node
            ))
        
        # Node deletions
        for node in preview_data.get("nodes", {}).get("deletions", []):
            self.add_change(Change(
                id=f"del_{node.get('name', 'x')}",
                type=ChangeType.DELETION,
                category="node",
                description=f"Delete node '{node.get('name', '')}'",
                details=node
            ))
        
        # Link additions
        for link in preview_data.get("links", {}).get("additions", []):
            self.add_change(Change(
                id=f"add_link_{link.get('source', '')}_{link.get('dest', '')}",
                type=ChangeType.ADDITION,
                category="link",
                description=f"Create link {link.get('source', '')} → {link.get('dest', '')}",
                details=link
            ))
        
        # Link deletions
        for link in preview_data.get("links", {}).get("deletions", []):
            self.add_change(Change(
                id=f"del_link_{link.get('source', '')}_{link.get('dest', '')}",
                type=ChangeType.DELETION,
                category="link",
                description=f"Delete link {link.get('source', '')} → {link.get('dest', '')}",
                details=link
            ))
    
    def get_changes(self) -> List[Change]:
        return self._changes.copy()
    
    def get_change_count(self) -> int:
        return len(self._changes)
    
    def clear(self):
        """Clear all changes"""
        self._changes.clear()
        self._update_summary()
    
    def is_empty(self) -> bool:
        return len(self._changes) == 0


# Keep ChangeItem for backwards compatibility
class ChangeItem(QtWidgets.QWidget):
    """Individual change item - for expanded view"""
    
    def __init__(self, change: Change, theme: str = "dark", parent=None):
        super().__init__(parent)
        self._change = change
        self._theme = theme


class FilesPanel(QtWidgets.QWidget):
    """
    Cursor-style files panel - bottom bar for file changes.
    
    Layout matches Cursor exactly:
    +---------------------------------------------------------------+
    | > 3 Files              Ctrl+Shift+⌃  [Stop] [Review]          |
    +---------------------------------------------------------------+
    
    Features:
    - Expandable file count with chevron
    - Keyboard shortcut hint
    - Stop button (during active operations)
    - Review button (blue accent)
    """
    
    # Signals
    stop_requested = QtCore.Signal()
    review_requested = QtCore.Signal()
    expand_requested = QtCore.Signal()
    
    def __init__(self, theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._file_count = 0
        self._is_active = False  # Whether operation is in progress
        self._shortcut_text = "Ctrl+Shift+Enter"
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup Cursor-style files panel layout"""
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)
        
        # Chevron
        self._chevron = QtWidgets.QLabel(">")
        font = QtGui.QFont()
        font.setPointSize(12)
        font.setBold(True)
        self._chevron.setFont(font)
        self._chevron.setFixedWidth(16)
        self._chevron.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._chevron.mousePressEvent = lambda e: self.expand_requested.emit()
        layout.addWidget(self._chevron)
        
        # File count
        self._file_count_label = QtWidgets.QLabel("0 Files")
        font = QtGui.QFont()
        font.setPointSize(14)
        font.setBold(True)
        self._file_count_label.setFont(font)
        self._file_count_label.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._file_count_label.mousePressEvent = lambda e: self.expand_requested.emit()
        layout.addWidget(self._file_count_label)
        
        layout.addStretch()
        
        # Keyboard shortcut hint
        self._shortcut_label = QtWidgets.QLabel(self._shortcut_text)
        font = QtGui.QFont()
        font.setPointSize(11)
        self._shortcut_label.setFont(font)
        layout.addWidget(self._shortcut_label)
        
        # Stop button (shown during active operations)
        self._stop_btn = QtWidgets.QPushButton("Stop")
        self._stop_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._stop_btn.clicked.connect(self.stop_requested.emit)
        self._stop_btn.setVisible(False)  # Hidden by default
        layout.addWidget(self._stop_btn)
        
        # Review button (highlighted)
        self._review_btn = QtWidgets.QPushButton("Review")
        self._review_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._review_btn.clicked.connect(self.review_requested.emit)
        layout.addWidget(self._review_btn)
        
        self.setFixedHeight(52)
    
    def _apply_style(self):
        """Apply Cursor-style theme"""
        if self._theme == "dark":
            bg = "#252526"
            text = "#cccccc"
            dim = "#6e6e6e"
            border = "#3c3c3c"
            btn_bg = "#2d2d2d"
            btn_text = "#cccccc"
            btn_border = "#3c3c3c"
            review_bg = "#0e639c"
            stop_bg = "#2d2d2d"
        else:
            bg = "#f6f8fa"
            text = "#1f2328"
            dim = "#656d76"
            border = "#d0d7de"
            btn_bg = "#ffffff"
            btn_text = "#1f2328"
            btn_border = "#d0d7de"
            review_bg = "#0969da"
            stop_bg = "#ffffff"
        
        self.setStyleSheet(f"""
            FilesPanel {{
                background-color: {bg};
                border-top: 1px solid {border};
            }}
        """)
        
        self._chevron.setStyleSheet(f"color: {dim};")
        self._file_count_label.setStyleSheet(f"color: {text};")
        self._shortcut_label.setStyleSheet(f"color: {dim};")
        
        # Stop button style
        self._stop_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {stop_bg};
                color: {btn_text};
                border: 1px solid {btn_border};
                border-radius: 4px;
                padding: 6px 14px;
                font-size: 13px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {border};
            }}
        """)
        
        # Review button is highlighted (blue accent)
        self._review_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {review_bg};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 6px 14px;
                font-size: 13px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {"#1177bb" if self._theme == "dark" else "#0860ca"};
            }}
        """)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def set_file_count(self, count: int):
        """Set the file count"""
        self._file_count = count
        self._file_count_label.setText(f"{count} File{'s' if count != 1 else ''}")
    
    def get_file_count(self) -> int:
        """Get the file count"""
        return self._file_count
    
    def set_active(self, active: bool):
        """Set whether an operation is active (shows/hides Stop button)"""
        self._is_active = active
        self._stop_btn.setVisible(active)
    
    def is_active(self) -> bool:
        """Check if an operation is active"""
        return self._is_active
    
    def set_shortcut_text(self, text: str):
        """Set the keyboard shortcut hint text"""
        self._shortcut_text = text
        self._shortcut_label.setText(text)
    
    def set_review_enabled(self, enabled: bool):
        """Enable/disable the Review button"""
        self._review_btn.setEnabled(enabled)
        if self._theme == "dark":
            if enabled:
                self._review_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #0e639c;
                        color: white;
                        border: none;
                        border-radius: 4px;
                        padding: 6px 14px;
                        font-size: 13px;
                        font-weight: bold;
                    }
                    QPushButton:hover {
                        background-color: #1177bb;
                    }
                """)
            else:
                self._review_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #3c3c3c;
                        color: #6e6e6e;
                        border: none;
                        border-radius: 4px;
                        padding: 6px 14px;
                        font-size: 13px;
                        font-weight: bold;
                    }
                """)


class ProgressStatusBar(QtWidgets.QWidget):
    """
    Cursor-style progress bar with status text.
    
    Layout:
    +-----------------------------------------------+
    | [===========================                ] |
    | Planning next moves                           |
    +-----------------------------------------------+
    """
    
    def __init__(self, theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._progress = 0
        self._status_text = ""
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup progress bar with status"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(4)
        
        # Progress bar (thin style)
        self._progress_bar = QtWidgets.QProgressBar()
        self._progress_bar.setFixedHeight(4)
        self._progress_bar.setTextVisible(False)
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        layout.addWidget(self._progress_bar)
        
        # Status text
        self._status_label = QtWidgets.QLabel("")
        font = QtGui.QFont()
        font.setPointSize(12)
        self._status_label.setFont(font)
        layout.addWidget(self._status_label)
    
    def _apply_style(self):
        """Apply Cursor-style theme"""
        if self._theme == "dark":
            text_color = "#6e6e6e"
            progress_bg = "#3c3c3c"
            progress_fill = "#0e639c"
        else:
            text_color = "#656d76"
            progress_bg = "#d0d7de"
            progress_fill = "#0969da"
        
        self.setStyleSheet(f"""
            ProgressStatusBar {{
                background: transparent;
            }}
        """)
        
        self._status_label.setStyleSheet(f"color: {text_color};")
        
        self._progress_bar.setStyleSheet(f"""
            QProgressBar {{
                background-color: {progress_bg};
                border: none;
                border-radius: 2px;
            }}
            QProgressBar::chunk {{
                background-color: {progress_fill};
                border-radius: 2px;
            }}
        """)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def set_progress(self, value: int):
        """Set progress value (0-100)"""
        self._progress = max(0, min(100, value))
        self._progress_bar.setValue(self._progress)
    
    def get_progress(self) -> int:
        """Get progress value"""
        return self._progress
    
    def set_status(self, text: str):
        """Set status text"""
        self._status_text = text
        self._status_label.setText(text)
    
    def get_status(self) -> str:
        """Get status text"""
        return self._status_text
    
    def set_indeterminate(self, indeterminate: bool):
        """Set indeterminate mode (animated progress)"""
        if indeterminate:
            self._progress_bar.setRange(0, 0)
        else:
            self._progress_bar.setRange(0, 100)
    
    def clear(self):
        """Clear progress and status"""
        self._progress = 0
        self._status_text = ""
        self._progress_bar.setValue(0)
        self._status_label.setText("")
