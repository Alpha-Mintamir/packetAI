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
Device hover card widget for showing device info
"""

from typing import Optional, Dict
from ...qt import QtWidgets, QtCore, QtGui


class DeviceHoverCard(QtWidgets.QFrame):
    """
    Popup card showing device information on hover
    """
    
    select_clicked = QtCore.Signal(str)  # node_id
    console_clicked = QtCore.Signal(str)  # node_id
    
    def __init__(self, theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._node_data: Optional[Dict] = None
        
        # Window flags for popup behavior
        self.setWindowFlags(
            QtCore.Qt.WindowType.ToolTip |
            QtCore.Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        
        self._setup_ui()
        self._apply_style()
        
        # Auto-hide timer
        self._hide_timer = QtCore.QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)
    
    def _setup_ui(self):
        """Setup card UI"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)
        
        # Header with icon and name
        header_layout = QtWidgets.QHBoxLayout()
        
        # Status indicator
        self._status_dot = QtWidgets.QLabel()
        self._status_dot.setFixedSize(10, 10)
        header_layout.addWidget(self._status_dot)
        
        # Device name
        self._name_label = QtWidgets.QLabel()
        font = QtGui.QFont()
        font.setBold(True)
        font.setPointSize(11)
        self._name_label.setFont(font)
        header_layout.addWidget(self._name_label)
        
        header_layout.addStretch()
        layout.addLayout(header_layout)
        
        # Type
        self._type_label = QtWidgets.QLabel()
        self._type_label.setFont(QtGui.QFont("", 9))
        layout.addWidget(self._type_label)
        
        # Separator
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.Shape.HLine)
        sep.setFixedHeight(1)
        layout.addWidget(sep)
        
        # Details
        self._details_layout = QtWidgets.QVBoxLayout()
        self._details_layout.setSpacing(2)
        layout.addLayout(self._details_layout)
        
        # Buttons
        button_layout = QtWidgets.QHBoxLayout()
        button_layout.setSpacing(8)
        
        self._select_btn = QtWidgets.QPushButton("Select")
        self._select_btn.setFixedSize(70, 24)
        self._select_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._select_btn.clicked.connect(self._on_select)
        button_layout.addWidget(self._select_btn)
        
        self._console_btn = QtWidgets.QPushButton("Console")
        self._console_btn.setFixedSize(70, 24)
        self._console_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._console_btn.clicked.connect(self._on_console)
        button_layout.addWidget(self._console_btn)
        
        button_layout.addStretch()
        layout.addLayout(button_layout)
        
        self.setFixedWidth(220)
    
    def _apply_style(self):
        """Apply theme styling"""
        if self._theme == "dark":
            bg_color = "#424242"
            text_color = "#DEDEDE"
            secondary_text = "#AAAAAA"
            border_color = "#666666"
            btn_bg = "#555555"
        else:
            bg_color = "#FFFFFF"
            text_color = "#333333"
            secondary_text = "#666666"
            border_color = "#E0E0E0"
            btn_bg = "#F0F0F0"
        
        self.setStyleSheet(f"""
            DeviceHoverCard {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                border-radius: 8px;
            }}
            QLabel {{
                color: {text_color};
                background: transparent;
            }}
            QFrame {{
                background-color: {border_color};
            }}
            QPushButton {{
                background-color: {btn_bg};
                color: {text_color};
                border: 1px solid {border_color};
                border-radius: 4px;
                font-size: 10px;
            }}
            QPushButton:hover {{
                background-color: {border_color};
            }}
        """)
        
        # Secondary text color for type label
        self._type_label.setStyleSheet(f"color: {secondary_text};")
    
    def show_for_device(self, node_data: Dict, pos: QtCore.QPoint):
        """
        Show the hover card for a device
        
        :param node_data: Dict with {name, type, status, ports, node_id, ...}
        :param pos: Global position to show at
        """
        self._node_data = node_data
        
        # Update name
        name = node_data.get('name', 'Unknown')
        self._name_label.setText(name)
        
        # Update type
        device_type = node_data.get('type', 'Unknown')
        self._type_label.setText(device_type)
        
        # Update status indicator
        status = node_data.get('status', 'stopped')
        self._update_status_dot(status)
        
        # Clear and add details
        while self._details_layout.count():
            item = self._details_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        # Add port info
        ports = node_data.get('ports', [])
        if ports:
            ports_text = f"Ports: {len(ports)}"
            connected = sum(1 for p in ports if p.get('connected', False))
            if connected:
                ports_text += f" ({connected} connected)"
            port_label = QtWidgets.QLabel(ports_text)
            port_label.setFont(QtGui.QFont("", 9))
            self._details_layout.addWidget(port_label)
        
        # Add IP addresses if available
        ips = node_data.get('ip_addresses', [])
        if ips:
            for ip in ips[:3]:  # Limit to 3
                ip_label = QtWidgets.QLabel(f"IP: {ip}")
                ip_label.setFont(QtGui.QFont("", 9))
                self._details_layout.addWidget(ip_label)
        
        # Enable/disable console button based on status
        self._console_btn.setEnabled(status == 'started')
        
        # Position and show
        self.move(pos)
        self.show()
        
        # Start hide timer
        self._hide_timer.start(3000)  # Auto-hide after 3 seconds
    
    def _update_status_dot(self, status: str):
        """Update status indicator"""
        if status == 'started':
            color = "#4CAF50"  # Green
        elif status == 'suspended':
            color = "#FFC107"  # Yellow
        else:
            color = "#9E9E9E"  # Gray
        
        pixmap = QtGui.QPixmap(10, 10)
        pixmap.fill(QtCore.Qt.GlobalColor.transparent)
        
        painter = QtGui.QPainter(pixmap)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setBrush(QtGui.QBrush(QtGui.QColor(color)))
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.drawEllipse(0, 0, 10, 10)
        painter.end()
        
        self._status_dot.setPixmap(pixmap)
    
    def enterEvent(self, event):
        """Keep card visible when mouse enters"""
        self._hide_timer.stop()
        super().enterEvent(event)
    
    def leaveEvent(self, event):
        """Start hide timer when mouse leaves"""
        self._hide_timer.start(500)  # Hide after 0.5s
        super().leaveEvent(event)
    
    def _on_select(self):
        """Handle select button click"""
        if self._node_data:
            node_id = self._node_data.get('node_id', '')
            if node_id:
                self.select_clicked.emit(node_id)
        self.hide()
    
    def _on_console(self):
        """Handle console button click"""
        if self._node_data:
            node_id = self._node_data.get('node_id', '')
            if node_id:
                self.console_clicked.emit(node_id)
        self.hide()
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()


class DeviceReferenceDetector:
    """
    Detects device name references in text
    """
    
    # Common device naming patterns
    PATTERNS = [
        r'\b(R\d+)\b',           # R1, R2, etc.
        r'\b(SW\d+)\b',          # SW1, SW2, etc.
        r'\b(Router\d*)\b',      # Router, Router1, etc.
        r'\b(Switch\d*)\b',      # Switch, Switch1, etc.
        r'\b(PC\d+)\b',          # PC1, PC2, etc.
        r'\b(Server\d*)\b',      # Server, Server1, etc.
        r'\b(FW\d+)\b',          # FW1, FW2, etc.
        r'\b(Firewall\d*)\b',    # Firewall, Firewall1, etc.
        r'\b(Core[-_]?\d*)\b',   # Core, Core1, Core-1
        r'\b(Dist[-_]?\d*)\b',   # Dist, Dist1
        r'\b(Access[-_]?\d*)\b', # Access, Access1
    ]
    
    def __init__(self, known_devices: list = None):
        """
        :param known_devices: List of known device names in topology
        """
        self._known_devices = set(known_devices or [])
        self._patterns = [re.compile(p, re.IGNORECASE) for p in self.PATTERNS]
    
    def update_known_devices(self, devices: list):
        """Update list of known devices"""
        self._known_devices = set(devices)
    
    def find_references(self, text: str) -> list:
        """
        Find device references in text
        
        :param text: Text to search
        :return: List of (device_name, start, end) tuples
        """
        import re
        
        references = []
        
        # First check for known devices
        for device in self._known_devices:
            pattern = re.compile(r'\b' + re.escape(device) + r'\b', re.IGNORECASE)
            for match in pattern.finditer(text):
                references.append((device, match.start(), match.end()))
        
        # Then check patterns
        for pattern in self._patterns:
            for match in pattern.finditer(text):
                name = match.group(1)
                if name not in [r[0] for r in references]:  # Avoid duplicates
                    references.append((name, match.start(), match.end()))
        
        # Sort by position
        references.sort(key=lambda r: r[1])
        
        return references
