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
Cursor-style file change block widget.

Displays file changes with:
- Header: file icon, filename, status badge (new/modified), line count (+589)
- Green tint overlay on code preview (for additions)
- Red tint for deletions
- Collapsible code preview
"""

from enum import Enum
from typing import Optional, List
from dataclasses import dataclass

from ...qt import QtWidgets, QtCore, QtGui


class FileChangeType(Enum):
    """Type of file change"""
    NEW = "new"
    MODIFIED = "modified"
    DELETED = "deleted"


@dataclass
class FileChange:
    """Represents a file change"""
    filename: str
    change_type: FileChangeType
    lines_added: int = 0
    lines_removed: int = 0
    preview_lines: Optional[List[str]] = None
    language: str = "python"


class FileChangeBlock(QtWidgets.QWidget):
    """
    Cursor-style file change block.
    
    Structure:
    +-------------------------------------------------------+
    | ⊕ command_approval.py    (new) +589                   |
    +-------------------------------------------------------+
    | #!/usr/bin/env python                                 |
    | #                                                     |
    | # Copyright (C) 2026 GNS3 Technologies Inc.           |
    +-------------------------------------------------------+
    
    Features:
    - Collapsible header with file info
    - Green/red tint overlays for additions/deletions
    - Syntax highlighted code preview
    - Click to expand/collapse
    """
    
    # Signals
    file_clicked = QtCore.Signal(str)  # filename
    
    def __init__(self, file_change: FileChange, theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._file_change = file_change
        self._theme = theme
        self._expanded = True
        self._max_preview_lines = 5
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the file change block UI"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(0)
        
        # Header bar
        self._header = QtWidgets.QWidget()
        self._header.setObjectName("fileChangeHeader")
        header_layout = QtWidgets.QHBoxLayout(self._header)
        header_layout.setContentsMargins(10, 6, 10, 6)
        header_layout.setSpacing(8)
        
        # File icon (⊕ for new, ○ for modified, ⊖ for deleted)
        self._icon = QtWidgets.QLabel()
        self._icon.setFixedWidth(16)
        self._update_icon()
        header_layout.addWidget(self._icon)
        
        # Filename
        self._filename_label = QtWidgets.QLabel(self._file_change.filename)
        font = QtGui.QFont()
        font.setFamily("JetBrains Mono, Consolas, Monaco, monospace")
        font.setPointSize(12)
        self._filename_label.setFont(font)
        header_layout.addWidget(self._filename_label)
        
        # Status badge (new/modified)
        self._status_badge = QtWidgets.QLabel()
        self._status_badge.setObjectName("statusBadge")
        self._update_status_badge()
        header_layout.addWidget(self._status_badge)
        
        header_layout.addStretch()
        
        # Line count (+589 / -10)
        self._line_count = QtWidgets.QLabel()
        self._update_line_count()
        header_layout.addWidget(self._line_count)
        
        # Make header clickable
        self._header.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._header.mousePressEvent = lambda e: self._toggle_expanded()
        
        layout.addWidget(self._header)
        
        # Code preview container
        self._preview_container = QtWidgets.QWidget()
        self._preview_container.setObjectName("previewContainer")
        preview_layout = QtWidgets.QVBoxLayout(self._preview_container)
        preview_layout.setContentsMargins(0, 0, 0, 0)
        preview_layout.setSpacing(0)
        
        # Code preview
        self._code_preview = QtWidgets.QLabel()
        self._code_preview.setObjectName("codePreview")
        self._code_preview.setWordWrap(False)
        self._code_preview.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
        )
        font = QtGui.QFont()
        font.setFamily("JetBrains Mono, Consolas, Monaco, monospace")
        font.setPointSize(11)
        self._code_preview.setFont(font)
        self._update_preview()
        
        preview_layout.addWidget(self._code_preview)
        
        layout.addWidget(self._preview_container)
    
    def _update_icon(self):
        """Update the file icon based on change type"""
        ct = self._file_change.change_type
        if ct == FileChangeType.NEW:
            self._icon.setText("⊕")
        elif ct == FileChangeType.MODIFIED:
            self._icon.setText("○")
        elif ct == FileChangeType.DELETED:
            self._icon.setText("⊖")
    
    def _update_status_badge(self):
        """Update the status badge"""
        ct = self._file_change.change_type
        if ct == FileChangeType.NEW:
            self._status_badge.setText("(new)")
        elif ct == FileChangeType.MODIFIED:
            self._status_badge.setText("(modified)")
        elif ct == FileChangeType.DELETED:
            self._status_badge.setText("(deleted)")
    
    def _update_line_count(self):
        """Update the line count display"""
        parts = []
        if self._file_change.lines_added > 0:
            parts.append(f"+{self._file_change.lines_added}")
        if self._file_change.lines_removed > 0:
            parts.append(f"-{self._file_change.lines_removed}")
        
        self._line_count.setText(" ".join(parts) if parts else "")
    
    def _update_preview(self):
        """Update the code preview"""
        if self._file_change.preview_lines:
            lines = self._file_change.preview_lines[:self._max_preview_lines]
            # Escape HTML and format
            formatted_lines = []
            for line in lines:
                escaped = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                formatted_lines.append(escaped)
            
            preview_text = "\n".join(formatted_lines)
            if len(self._file_change.preview_lines) > self._max_preview_lines:
                preview_text += "\n..."
            
            self._code_preview.setText(preview_text)
        else:
            self._code_preview.setText("")
            self._preview_container.setVisible(False)
    
    def _toggle_expanded(self):
        """Toggle the preview visibility"""
        self._expanded = not self._expanded
        self._preview_container.setVisible(self._expanded)
        self.file_clicked.emit(self._file_change.filename)
    
    def _apply_style(self):
        """Apply Cursor-style theme with green/red tints"""
        ct = self._file_change.change_type
        
        if self._theme == "dark":
            header_bg = "#252526"
            header_text = "#cccccc"
            border = "#3c3c3c"
            preview_bg = "#1a1a1a"
            code_color = "#d4d4d4"
            badge_color = "#6e6e6e"
            
            # Tint colors based on change type
            if ct == FileChangeType.NEW:
                tint_bg = "rgba(34, 197, 94, 0.12)"  # Green tint
                icon_color = "#22c55e"
                line_color = "#22c55e"
            elif ct == FileChangeType.DELETED:
                tint_bg = "rgba(239, 68, 68, 0.12)"  # Red tint
                icon_color = "#ef4444"
                line_color = "#ef4444"
            else:
                tint_bg = "rgba(59, 130, 246, 0.08)"  # Blue tint for modified
                icon_color = "#3b82f6"
                line_color = "#60a5fa"
        else:
            header_bg = "#f6f8fa"
            header_text = "#1f2328"
            border = "#d0d7de"
            preview_bg = "#ffffff"
            code_color = "#24292f"
            badge_color = "#656d76"
            
            if ct == FileChangeType.NEW:
                tint_bg = "rgba(34, 197, 94, 0.08)"
                icon_color = "#16a34a"
                line_color = "#16a34a"
            elif ct == FileChangeType.DELETED:
                tint_bg = "rgba(239, 68, 68, 0.08)"
                icon_color = "#dc2626"
                line_color = "#dc2626"
            else:
                tint_bg = "rgba(59, 130, 246, 0.06)"
                icon_color = "#2563eb"
                line_color = "#2563eb"
        
        self.setStyleSheet(f"""
            FileChangeBlock {{
                background: transparent;
            }}
            QWidget#fileChangeHeader {{
                background-color: {header_bg};
                border: 1px solid {border};
                border-bottom: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
            }}
            QWidget#previewContainer {{
                background-color: {tint_bg};
                border: 1px solid {border};
                border-top: none;
                border-bottom-left-radius: 6px;
                border-bottom-right-radius: 6px;
            }}
            QLabel#codePreview {{
                color: {code_color};
                background: transparent;
                padding: 8px 12px;
                font-size: 11px;
            }}
            QLabel#statusBadge {{
                color: {badge_color};
                font-size: 11px;
            }}
        """)
        
        self._icon.setStyleSheet(f"color: {icon_color}; font-size: 14px;")
        self._filename_label.setStyleSheet(f"color: {header_text};")
        self._line_count.setStyleSheet(f"color: {line_color}; font-weight: bold;")
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def set_file_change(self, file_change: FileChange):
        """Update the file change data"""
        self._file_change = file_change
        self._update_icon()
        self._update_status_badge()
        self._update_line_count()
        self._update_preview()
        self._filename_label.setText(file_change.filename)
        self._apply_style()
    
    def get_file_change(self) -> FileChange:
        """Get the file change data"""
        return self._file_change
    
    def set_max_preview_lines(self, lines: int):
        """Set maximum preview lines to show"""
        self._max_preview_lines = lines
        self._update_preview()
    
    def is_expanded(self) -> bool:
        """Check if preview is expanded"""
        return self._expanded
    
    def set_expanded(self, expanded: bool):
        """Set expanded state"""
        if self._expanded != expanded:
            self._toggle_expanded()


class FileChangesGroup(QtWidgets.QWidget):
    """
    Group of file change blocks.
    
    Shows multiple file changes with a summary header:
    "3 files changed, 589 insertions(+), 10 deletions(-)"
    """
    
    def __init__(self, theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._file_changes: List[FileChange] = []
        self._blocks: List[FileChangeBlock] = []
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the group UI"""
        self._layout = QtWidgets.QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(8)
    
    def _apply_style(self):
        """Apply theme styling"""
        self.setStyleSheet("""
            FileChangesGroup {
                background: transparent;
            }
        """)
    
    def add_file_change(self, file_change: FileChange) -> FileChangeBlock:
        """Add a file change block"""
        self._file_changes.append(file_change)
        
        block = FileChangeBlock(file_change, theme=self._theme)
        self._blocks.append(block)
        self._layout.addWidget(block)
        
        return block
    
    def clear(self):
        """Clear all file changes"""
        for block in self._blocks:
            self._layout.removeWidget(block)
            block.deleteLater()
        
        self._blocks.clear()
        self._file_changes.clear()
    
    def set_theme(self, theme: str):
        """Update theme for all blocks"""
        self._theme = theme
        for block in self._blocks:
            block.set_theme(theme)
    
    def get_summary(self) -> str:
        """Get summary text for all changes"""
        total_added = sum(fc.lines_added for fc in self._file_changes)
        total_removed = sum(fc.lines_removed for fc in self._file_changes)
        
        parts = [f"{len(self._file_changes)} file{'s' if len(self._file_changes) != 1 else ''} changed"]
        if total_added > 0:
            parts.append(f"{total_added} insertion{'s' if total_added != 1 else ''}(+)")
        if total_removed > 0:
            parts.append(f"{total_removed} deletion{'s' if total_removed != 1 else ''}(-)")
        
        return ", ".join(parts)
    
    def get_file_count(self) -> int:
        """Get number of files"""
        return len(self._file_changes)
