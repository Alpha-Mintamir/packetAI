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
Mini topology preview widget for showing proposed changes
"""

import math
from typing import List, Dict, Tuple
from ...qt import QtWidgets, QtCore, QtGui


class TopologyPreviewWidget(QtWidgets.QFrame):
    """
    Mini topology preview showing proposed nodes and links
    with Apply/Cancel buttons
    """
    
    apply_clicked = QtCore.Signal()
    cancel_clicked = QtCore.Signal()
    
    def __init__(self, theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._nodes: List[Dict] = []  # [{name, x, y, type, is_new}]
        self._links: List[Dict] = []  # [{source, dest, is_new}]
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup preview UI"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)
        
        # Header
        header_layout = QtWidgets.QHBoxLayout()
        
        title = QtWidgets.QLabel("Topology Preview")
        font = QtGui.QFont()
        font.setBold(True)
        font.setPointSize(10)
        title.setFont(font)
        header_layout.addWidget(title)
        
        header_layout.addStretch()
        
        # Legend
        legend = QtWidgets.QLabel("● New  ○ Existing")
        legend.setFont(QtGui.QFont("", 9))
        header_layout.addWidget(legend)
        
        layout.addLayout(header_layout)
        
        # Preview canvas
        self._canvas = PreviewCanvas(self._theme)
        self._canvas.setMinimumSize(280, 180)
        layout.addWidget(self._canvas)
        
        # Summary
        self._summary_label = QtWidgets.QLabel()
        self._summary_label.setFont(QtGui.QFont("", 9))
        layout.addWidget(self._summary_label)
        
        # Buttons
        button_layout = QtWidgets.QHBoxLayout()
        button_layout.addStretch()
        
        self._cancel_btn = QtWidgets.QPushButton("Cancel")
        self._cancel_btn.setFixedSize(80, 28)
        self._cancel_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._cancel_btn.clicked.connect(self._on_cancel)
        button_layout.addWidget(self._cancel_btn)
        
        self._apply_btn = QtWidgets.QPushButton("Apply Changes")
        self._apply_btn.setFixedSize(100, 28)
        self._apply_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._apply_btn.clicked.connect(self._on_apply)
        button_layout.addWidget(self._apply_btn)
        
        layout.addLayout(button_layout)
        
        self.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
    
    def _apply_style(self):
        """Apply theme styling"""
        if self._theme == "dark":
            bg_color = "#383838"
            text_color = "#DEDEDE"
            border_color = "#555555"
            btn_apply_bg = "#43A047"
            btn_cancel_bg = "#555555"
        else:
            bg_color = "#FFFFFF"
            text_color = "#333333"
            border_color = "#E0E0E0"
            btn_apply_bg = "#4CAF50"
            btn_cancel_bg = "#E0E0E0"
        
        self.setStyleSheet(f"""
            TopologyPreviewWidget {{
                background-color: {bg_color};
                border: 2px solid {border_color};
                border-radius: 8px;
            }}
            QLabel {{
                color: {text_color};
                background: transparent;
            }}
            QPushButton {{
                border-radius: 6px;
                font-weight: bold;
            }}
            QPushButton#applyBtn {{
                background-color: {btn_apply_bg};
                color: white;
                border: none;
            }}
            QPushButton#applyBtn:hover {{
                background-color: #388E3C;
            }}
            QPushButton#cancelBtn {{
                background-color: {btn_cancel_bg};
                color: {text_color};
                border: 1px solid {border_color};
            }}
            QPushButton#cancelBtn:hover {{
                background-color: {border_color};
            }}
        """)
        
        self._apply_btn.setObjectName("applyBtn")
        self._cancel_btn.setObjectName("cancelBtn")
        self._canvas.set_theme(self._theme)
    
    def set_topology(self, nodes: List[Dict], links: List[Dict]):
        """
        Set the topology to preview
        
        :param nodes: List of node dicts with {name, x, y, type, is_new}
        :param links: List of link dicts with {source, dest, is_new}
        """
        self._nodes = nodes
        self._links = links
        
        # Update canvas
        self._canvas.set_topology(nodes, links)
        
        # Update summary
        new_nodes = sum(1 for n in nodes if n.get('is_new', True))
        new_links = sum(1 for l in links if l.get('is_new', True))
        
        summary = f"Creating {new_nodes} node(s) and {new_links} link(s)"
        self._summary_label.setText(summary)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def _on_apply(self):
        """Handle apply button"""
        self.apply_clicked.emit()
    
    def _on_cancel(self):
        """Handle cancel button"""
        self.cancel_clicked.emit()


class PreviewCanvas(QtWidgets.QWidget):
    """
    Canvas widget for drawing topology preview
    """
    
    def __init__(self, theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._nodes: List[Dict] = []
        self._links: List[Dict] = []
        
        self.setMinimumSize(200, 150)
    
    def set_topology(self, nodes: List[Dict], links: List[Dict]):
        """Set topology data"""
        self._nodes = nodes
        self._links = links
        self._auto_layout()
        self.update()
    
    def _auto_layout(self):
        """Auto-arrange nodes if positions not provided"""
        if not self._nodes:
            return
        
        # Check if nodes have positions
        has_positions = all('x' in n and 'y' in n for n in self._nodes)
        
        if not has_positions:
            # Arrange in a circle
            center_x = self.width() // 2
            center_y = self.height() // 2
            radius = min(center_x, center_y) - 30
            
            for i, node in enumerate(self._nodes):
                angle = (2 * math.pi * i) / len(self._nodes) - math.pi / 2
                node['x'] = center_x + int(radius * math.cos(angle))
                node['y'] = center_y + int(radius * math.sin(angle))
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self.update()
    
    def paintEvent(self, event):
        """Paint the topology preview"""
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        
        # Colors based on theme
        if self._theme == "dark":
            bg_color = QtGui.QColor("#2D2D2D")
            new_color = QtGui.QColor("#4CAF50")
            existing_color = QtGui.QColor("#888888")
            text_color = QtGui.QColor("#DEDEDE")
            link_new_color = QtGui.QColor("#81C784")
            link_existing_color = QtGui.QColor("#666666")
        else:
            bg_color = QtGui.QColor("#FAFAFA")
            new_color = QtGui.QColor("#43A047")
            existing_color = QtGui.QColor("#9E9E9E")
            text_color = QtGui.QColor("#333333")
            link_new_color = QtGui.QColor("#4CAF50")
            link_existing_color = QtGui.QColor("#BDBDBD")
        
        # Draw background
        painter.fillRect(self.rect(), bg_color)
        
        # Draw grid pattern
        painter.setPen(QtGui.QPen(QtGui.QColor("#E0E0E0" if self._theme == "light" else "#444444"), 1))
        for x in range(0, self.width(), 20):
            painter.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 20):
            painter.drawLine(0, y, self.width(), y)
        
        # Create node position lookup
        node_positions = {}
        for node in self._nodes:
            node_positions[node['name']] = (node.get('x', 0), node.get('y', 0))
        
        # Draw links
        for link in self._links:
            source = link.get('source', '')
            dest = link.get('dest', '')
            is_new = link.get('is_new', True)
            
            if source in node_positions and dest in node_positions:
                x1, y1 = node_positions[source]
                x2, y2 = node_positions[dest]
                
                color = link_new_color if is_new else link_existing_color
                pen = QtGui.QPen(color, 2)
                if is_new:
                    pen.setStyle(QtCore.Qt.PenStyle.DashLine)
                painter.setPen(pen)
                painter.drawLine(x1, y1, x2, y2)
        
        # Draw nodes
        node_radius = 15
        for node in self._nodes:
            x = node.get('x', 0)
            y = node.get('y', 0)
            name = node.get('name', '')
            is_new = node.get('is_new', True)
            
            # Node circle
            color = new_color if is_new else existing_color
            painter.setBrush(QtGui.QBrush(color))
            painter.setPen(QtGui.QPen(color.darker(120), 2))
            painter.drawEllipse(x - node_radius, y - node_radius, 
                              node_radius * 2, node_radius * 2)
            
            # Node label
            painter.setPen(text_color)
            font = QtGui.QFont()
            font.setPointSize(8)
            font.setBold(True)
            painter.setFont(font)
            
            # Draw label below node
            text_rect = QtCore.QRect(x - 40, y + node_radius + 2, 80, 20)
            painter.drawText(text_rect, QtCore.Qt.AlignmentFlag.AlignHCenter, name)
        
        painter.end()
    
    def resizeEvent(self, event):
        """Handle resize"""
        super().resizeEvent(event)
        self._auto_layout()
