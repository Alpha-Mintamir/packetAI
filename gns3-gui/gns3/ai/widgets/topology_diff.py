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
Topology diff widget for showing before/after preview of AI changes.

Displays proposed topology changes with visual indicators:
- Green: New nodes/links to be added
- Red: Nodes/links to be deleted
- Yellow: Nodes/links to be modified
"""

import math
from typing import List, Dict, Any, Optional
from enum import Enum

from ...qt import QtWidgets, QtCore, QtGui


class DiffType(Enum):
    """Type of diff for an item"""
    UNCHANGED = "unchanged"
    ADDITION = "addition"
    DELETION = "deletion"
    MODIFICATION = "modification"


class TopologyDiffWidget(QtWidgets.QFrame):
    """
    Widget showing before/after diff of topology changes.
    
    Features:
    - Side-by-side or overlay view
    - Color-coded changes (green=new, red=deleted, yellow=modified)
    - Summary of changes
    - Apply/Cancel buttons
    
    Signals:
        apply_clicked: User confirmed changes
        cancel_clicked: User cancelled changes
    """
    
    apply_clicked = QtCore.Signal()
    cancel_clicked = QtCore.Signal()
    
    # Colors for different change types
    COLORS = {
        "light": {
            "addition": "#4CAF50",
            "addition_bg": "#E8F5E9",
            "deletion": "#F44336",
            "deletion_bg": "#FFEBEE",
            "modification": "#FF9800",
            "modification_bg": "#FFF3E0",
            "unchanged": "#757575",
            "unchanged_bg": "#FAFAFA",
        },
        "dark": {
            "addition": "#81C784",
            "addition_bg": "#1B5E20",
            "deletion": "#E57373",
            "deletion_bg": "#B71C1C",
            "modification": "#FFB74D",
            "modification_bg": "#E65100",
            "unchanged": "#9E9E9E",
            "unchanged_bg": "#424242",
        }
    }
    
    def __init__(self, theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._preview_data: Dict[str, Any] = {}
        self._existing_nodes: List[Dict] = []
        self._existing_links: List[Dict] = []
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the diff widget UI"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)
        
        # Header
        header_layout = QtWidgets.QHBoxLayout()
        
        title = QtWidgets.QLabel("Topology Changes Preview")
        font = QtGui.QFont()
        font.setBold(True)
        font.setPointSize(11)
        title.setFont(font)
        header_layout.addWidget(title)
        
        header_layout.addStretch()
        
        # View mode toggle (future: side-by-side vs overlay)
        self._view_mode_btn = QtWidgets.QPushButton("Overlay View")
        self._view_mode_btn.setFixedWidth(100)
        self._view_mode_btn.setVisible(False)  # For future use
        header_layout.addWidget(self._view_mode_btn)
        
        layout.addLayout(header_layout)
        
        # Legend
        legend = self._create_legend()
        layout.addWidget(legend)
        
        # Changes summary
        self._summary_label = QtWidgets.QLabel()
        self._summary_label.setWordWrap(True)
        layout.addWidget(self._summary_label)
        
        # Diff canvas
        self._canvas = DiffCanvas(self._theme)
        self._canvas.setMinimumSize(400, 250)
        layout.addWidget(self._canvas, stretch=1)
        
        # Changes list
        self._changes_list = QtWidgets.QListWidget()
        self._changes_list.setMaximumHeight(120)
        self._changes_list.setAlternatingRowColors(True)
        layout.addWidget(self._changes_list)
        
        # Buttons
        button_layout = QtWidgets.QHBoxLayout()
        button_layout.addStretch()
        
        self._cancel_btn = QtWidgets.QPushButton("Cancel")
        self._cancel_btn.setFixedSize(100, 32)
        self._cancel_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._cancel_btn.clicked.connect(self._on_cancel)
        button_layout.addWidget(self._cancel_btn)
        
        self._apply_btn = QtWidgets.QPushButton("Apply Changes")
        self._apply_btn.setFixedSize(120, 32)
        self._apply_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._apply_btn.clicked.connect(self._on_apply)
        button_layout.addWidget(self._apply_btn)
        
        layout.addLayout(button_layout)
        
        self.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
    
    def _create_legend(self) -> QtWidgets.QWidget:
        """Create the color legend"""
        legend = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(legend)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        
        colors = self.COLORS[self._theme]
        
        # Addition
        add_dot = QtWidgets.QLabel("●")
        add_dot.setStyleSheet(f"color: {colors['addition']};")
        layout.addWidget(add_dot)
        layout.addWidget(QtWidgets.QLabel("New"))
        
        # Deletion
        del_dot = QtWidgets.QLabel("●")
        del_dot.setStyleSheet(f"color: {colors['deletion']};")
        layout.addWidget(del_dot)
        layout.addWidget(QtWidgets.QLabel("Deleted"))
        
        # Modification
        mod_dot = QtWidgets.QLabel("●")
        mod_dot.setStyleSheet(f"color: {colors['modification']};")
        layout.addWidget(mod_dot)
        layout.addWidget(QtWidgets.QLabel("Modified"))
        
        # Unchanged
        unc_dot = QtWidgets.QLabel("○")
        unc_dot.setStyleSheet(f"color: {colors['unchanged']};")
        layout.addWidget(unc_dot)
        layout.addWidget(QtWidgets.QLabel("Existing"))
        
        layout.addStretch()
        
        return legend
    
    def _apply_style(self):
        """Apply theme styling"""
        if self._theme == "dark":
            bg_color = "#2D2D2D"
            text_color = "#DEDEDE"
            border_color = "#555555"
            apply_bg = "#43A047"
            cancel_bg = "#555555"
            list_bg = "#3E3E3E"
        else:
            bg_color = "#FFFFFF"
            text_color = "#333333"
            border_color = "#E0E0E0"
            apply_bg = "#4CAF50"
            cancel_bg = "#E0E0E0"
            list_bg = "#FAFAFA"
        
        self.setStyleSheet(f"""
            TopologyDiffWidget {{
                background-color: {bg_color};
                border: 2px solid {border_color};
                border-radius: 8px;
            }}
            QLabel {{
                color: {text_color};
                background: transparent;
            }}
            QListWidget {{
                background-color: {list_bg};
                border: 1px solid {border_color};
                border-radius: 4px;
                color: {text_color};
            }}
            QPushButton#applyBtn {{
                background-color: {apply_bg};
                color: white;
                border: none;
                border-radius: 6px;
                font-weight: bold;
            }}
            QPushButton#applyBtn:hover {{
                background-color: #388E3C;
            }}
            QPushButton#cancelBtn {{
                background-color: {cancel_bg};
                color: {text_color};
                border: 1px solid {border_color};
                border-radius: 6px;
            }}
            QPushButton#cancelBtn:hover {{
                background-color: {border_color};
            }}
        """)
        
        self._apply_btn.setObjectName("applyBtn")
        self._cancel_btn.setObjectName("cancelBtn")
        self._canvas.set_theme(self._theme)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
        self._update_legend_colors()
    
    def _update_legend_colors(self):
        """Update legend colors for theme"""
        # Legend is recreated on theme change
        pass
    
    def set_existing_topology(self, nodes: List[Dict], links: List[Dict]):
        """
        Set the existing topology state for comparison.
        
        :param nodes: List of existing nodes with {name, x, y, type}
        :param links: List of existing links with {source, dest}
        """
        self._existing_nodes = nodes
        self._existing_links = links
    
    def set_preview_data(self, preview_data: Dict[str, Any]):
        """
        Set the preview data from StagedExecutor.
        
        :param preview_data: Preview data with nodes/links additions/deletions
        """
        self._preview_data = preview_data
        self._update_display()
    
    def _update_display(self):
        """Update the display based on preview data"""
        if not self._preview_data:
            return
        
        # Update summary
        summary = self._preview_data.get("summary", {})
        summary_text = []
        
        if summary.get("node_additions"):
            summary_text.append(f"+{summary['node_additions']} node(s)")
        if summary.get("node_deletions"):
            summary_text.append(f"-{summary['node_deletions']} node(s)")
        if summary.get("link_additions"):
            summary_text.append(f"+{summary['link_additions']} link(s)")
        if summary.get("link_deletions"):
            summary_text.append(f"-{summary['link_deletions']} link(s)")
        
        self._summary_label.setText(
            f"Changes: {', '.join(summary_text) if summary_text else 'None'}"
        )
        
        # Update changes list
        self._changes_list.clear()
        colors = self.COLORS[self._theme]
        
        # Add node additions
        for node in self._preview_data.get("nodes", {}).get("additions", []):
            item = QtWidgets.QListWidgetItem(f"+ Create node '{node.get('name')}'")
            item.setForeground(QtGui.QColor(colors["addition"]))
            self._changes_list.addItem(item)
        
        # Add node deletions
        for node in self._preview_data.get("nodes", {}).get("deletions", []):
            item = QtWidgets.QListWidgetItem(f"- Delete node '{node.get('name')}'")
            item.setForeground(QtGui.QColor(colors["deletion"]))
            self._changes_list.addItem(item)
        
        # Add link additions
        for link in self._preview_data.get("links", {}).get("additions", []):
            item = QtWidgets.QListWidgetItem(
                f"+ Create link {link.get('source')} → {link.get('dest')}"
            )
            item.setForeground(QtGui.QColor(colors["addition"]))
            self._changes_list.addItem(item)
        
        # Add link deletions
        for link in self._preview_data.get("links", {}).get("deletions", []):
            item = QtWidgets.QListWidgetItem(
                f"- Delete link {link.get('source')} → {link.get('dest')}"
            )
            item.setForeground(QtGui.QColor(colors["deletion"]))
            self._changes_list.addItem(item)
        
        # Add modifications
        for node in self._preview_data.get("nodes", {}).get("modifications", []):
            action = node.get("action", "modify")
            item = QtWidgets.QListWidgetItem(
                f"~ {action.title()} node '{node.get('name')}'"
            )
            item.setForeground(QtGui.QColor(colors["modification"]))
            self._changes_list.addItem(item)
        
        # Update canvas
        self._canvas.set_data(
            existing_nodes=self._existing_nodes,
            existing_links=self._existing_links,
            new_nodes=self._preview_data.get("nodes", {}).get("additions", []),
            deleted_nodes=self._preview_data.get("nodes", {}).get("deletions", []),
            new_links=self._preview_data.get("links", {}).get("additions", []),
            deleted_links=self._preview_data.get("links", {}).get("deletions", [])
        )
    
    def _on_apply(self):
        """Handle apply button click"""
        self.apply_clicked.emit()
    
    def _on_cancel(self):
        """Handle cancel button click"""
        self.cancel_clicked.emit()
    
    def clear(self):
        """Clear the preview"""
        self._preview_data = {}
        self._changes_list.clear()
        self._summary_label.setText("")
        self._canvas.clear()


class DiffCanvas(QtWidgets.QWidget):
    """
    Canvas widget for drawing topology diff visualization.
    Shows existing and proposed topology with color coding.
    """
    
    def __init__(self, theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._existing_nodes: List[Dict] = []
        self._existing_links: List[Dict] = []
        self._new_nodes: List[Dict] = []
        self._deleted_nodes: List[Dict] = []
        self._new_links: List[Dict] = []
        self._deleted_links: List[Dict] = []
        
        self.setMinimumSize(300, 200)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self.update()
    
    def set_data(self, existing_nodes: List[Dict], existing_links: List[Dict],
                 new_nodes: List[Dict], deleted_nodes: List[Dict],
                 new_links: List[Dict], deleted_links: List[Dict]):
        """Set all data for display"""
        self._existing_nodes = existing_nodes
        self._existing_links = existing_links
        self._new_nodes = new_nodes
        self._deleted_nodes = deleted_nodes
        self._new_links = new_links
        self._deleted_links = deleted_links
        
        self._auto_layout()
        self.update()
    
    def clear(self):
        """Clear all data"""
        self._existing_nodes = []
        self._existing_links = []
        self._new_nodes = []
        self._deleted_nodes = []
        self._new_links = []
        self._deleted_links = []
        self.update()
    
    def _auto_layout(self):
        """Auto-arrange nodes if positions not provided"""
        all_nodes = (
            self._existing_nodes + 
            self._new_nodes + 
            [n for n in self._deleted_nodes if n not in self._existing_nodes]
        )
        
        if not all_nodes:
            return
        
        # Check if nodes have positions
        needs_layout = any(
            'x' not in n or 'y' not in n 
            for n in all_nodes
        )
        
        if needs_layout:
            center_x = self.width() // 2
            center_y = self.height() // 2
            radius = min(center_x, center_y) - 40
            
            for i, node in enumerate(all_nodes):
                if 'x' not in node or 'y' not in node:
                    angle = (2 * math.pi * i) / len(all_nodes) - math.pi / 2
                    node['x'] = center_x + int(radius * math.cos(angle))
                    node['y'] = center_y + int(radius * math.sin(angle))
    
    def paintEvent(self, event):
        """Paint the diff visualization"""
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        
        colors = TopologyDiffWidget.COLORS[self._theme]
        
        # Background
        if self._theme == "dark":
            bg_color = QtGui.QColor("#2D2D2D")
        else:
            bg_color = QtGui.QColor("#FAFAFA")
        painter.fillRect(self.rect(), bg_color)
        
        # Draw grid
        grid_color = QtGui.QColor("#E0E0E0" if self._theme == "light" else "#444444")
        painter.setPen(QtGui.QPen(grid_color, 1))
        for x in range(0, self.width(), 25):
            painter.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 25):
            painter.drawLine(0, y, self.width(), y)
        
        # Build node position map
        node_positions = {}
        
        for node in self._existing_nodes:
            node_positions[node.get('name', '')] = (
                node.get('x', 0), 
                node.get('y', 0)
            )
        
        for node in self._new_nodes:
            node_positions[node.get('name', '')] = (
                node.get('x', 0), 
                node.get('y', 0)
            )
        
        # Draw deleted links (red, strikethrough)
        deleted_node_names = {n.get('name') for n in self._deleted_nodes}
        for link in self._deleted_links:
            self._draw_link(painter, link, node_positions, 
                           QtGui.QColor(colors["deletion"]), 
                           is_deleted=True)
        
        # Draw existing links (gray)
        for link in self._existing_links:
            self._draw_link(painter, link, node_positions,
                           QtGui.QColor(colors["unchanged"]))
        
        # Draw new links (green, dashed)
        for link in self._new_links:
            self._draw_link(painter, link, node_positions,
                           QtGui.QColor(colors["addition"]),
                           is_new=True)
        
        # Draw deleted nodes (red, with X)
        for node in self._deleted_nodes:
            self._draw_node(painter, node, QtGui.QColor(colors["deletion"]),
                           is_deleted=True)
        
        # Draw existing nodes (gray)
        for node in self._existing_nodes:
            if node.get('name') not in deleted_node_names:
                self._draw_node(painter, node, QtGui.QColor(colors["unchanged"]))
        
        # Draw new nodes (green)
        for node in self._new_nodes:
            self._draw_node(painter, node, QtGui.QColor(colors["addition"]),
                           is_new=True)
        
        painter.end()
    
    def _draw_node(self, painter: QtGui.QPainter, node: Dict, 
                   color: QtGui.QColor, is_new: bool = False, 
                   is_deleted: bool = False):
        """Draw a single node"""
        x = node.get('x', 0)
        y = node.get('y', 0)
        name = node.get('name', '?')
        radius = 18
        
        # Draw glow for new nodes
        if is_new:
            glow = QtGui.QRadialGradient(x, y, radius + 8)
            glow.setColorAt(0, QtGui.QColor(color.red(), color.green(), color.blue(), 100))
            glow.setColorAt(1, QtGui.QColor(color.red(), color.green(), color.blue(), 0))
            painter.setBrush(QtGui.QBrush(glow))
            painter.setPen(QtCore.Qt.PenStyle.NoPen)
            painter.drawEllipse(x - radius - 8, y - radius - 8, 
                               (radius + 8) * 2, (radius + 8) * 2)
        
        # Node circle
        painter.setBrush(QtGui.QBrush(color))
        painter.setPen(QtGui.QPen(color.darker(120), 2))
        painter.drawEllipse(x - radius, y - radius, radius * 2, radius * 2)
        
        # Draw X for deleted nodes
        if is_deleted:
            painter.setPen(QtGui.QPen(QtGui.QColor("#FFFFFF"), 3))
            offset = radius // 2
            painter.drawLine(x - offset, y - offset, x + offset, y + offset)
            painter.drawLine(x - offset, y + offset, x + offset, y - offset)
        
        # Node label
        if self._theme == "dark":
            text_color = QtGui.QColor("#DEDEDE")
        else:
            text_color = QtGui.QColor("#333333")
        
        painter.setPen(text_color)
        font = QtGui.QFont()
        font.setPointSize(9)
        font.setBold(True)
        painter.setFont(font)
        
        text_rect = QtCore.QRect(x - 45, y + radius + 4, 90, 20)
        painter.drawText(text_rect, QtCore.Qt.AlignmentFlag.AlignHCenter, name)
    
    def _draw_link(self, painter: QtGui.QPainter, link: Dict,
                   node_positions: Dict, color: QtGui.QColor,
                   is_new: bool = False, is_deleted: bool = False):
        """Draw a single link"""
        source = link.get('source', '')
        dest = link.get('dest', '')
        
        if source not in node_positions or dest not in node_positions:
            return
        
        x1, y1 = node_positions[source]
        x2, y2 = node_positions[dest]
        
        pen = QtGui.QPen(color, 2)
        
        if is_new:
            pen.setStyle(QtCore.Qt.PenStyle.DashLine)
        elif is_deleted:
            pen.setStyle(QtCore.Qt.PenStyle.DotLine)
        
        painter.setPen(pen)
        painter.drawLine(x1, y1, x2, y2)
    
    def resizeEvent(self, event):
        """Handle resize"""
        super().resizeEvent(event)
        self._auto_layout()
