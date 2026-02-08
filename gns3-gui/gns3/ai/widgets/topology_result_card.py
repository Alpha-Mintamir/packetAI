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
Compact result card for displaying topology operation results.

Shows created devices, links, and other topology changes in a
visually appealing, compact format.
"""

from typing import List, Dict, Optional
from ...qt import QtWidgets, QtCore, QtGui


class DeviceChip(QtWidgets.QFrame):
    """
    Compact chip/tag showing a single device with icon and name.
    """
    
    def __init__(self, name: str, device_type: str = "generic", 
                 position: tuple = None, theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._name = name
        self._device_type = device_type.lower()
        self._position = position
        self._theme = theme
        
        self._setup_ui()
        self._apply_style()
    
    def _get_device_icon(self) -> str:
        """Get icon emoji based on device type"""
        icons = {
            "router": "🔀",
            "switch": "🔗",
            "hub": "⭕",
            "cloud": "☁️",
            "nat": "🌐",
            "host": "💻",
            "vpc": "💻",
            "vpcs": "💻",
            "pc": "🖥️",
            "server": "🖥️",
            "firewall": "🛡️",
            "docker": "🐳",
            "qemu": "📦",
            "generic": "📍"
        }
        
        # Check for matches
        for key, icon in icons.items():
            if key in self._device_type:
                return icon
        
        # Default icon
        return "📍"
    
    def _get_type_color(self) -> str:
        """Get accent color based on device type"""
        colors_dark = {
            "router": "#4fc3f7",
            "switch": "#81c784",
            "hub": "#fff176",
            "cloud": "#ce93d8",
            "nat": "#ffb74d",
            "host": "#90a4ae",
            "vpc": "#90a4ae",
            "vpcs": "#90a4ae",
            "pc": "#90a4ae",
            "server": "#64b5f6",
            "firewall": "#ef5350",
            "docker": "#4fc3f7",
            "qemu": "#ba68c8",
            "generic": "#78909c"
        }
        colors_light = {
            "router": "#0277bd",
            "switch": "#2e7d32",
            "hub": "#f57f17",
            "cloud": "#7b1fa2",
            "nat": "#ef6c00",
            "host": "#546e7a",
            "vpc": "#546e7a",
            "vpcs": "#546e7a",
            "pc": "#546e7a",
            "server": "#1565c0",
            "firewall": "#c62828",
            "docker": "#0277bd",
            "qemu": "#7b1fa2",
            "generic": "#455a64"
        }
        
        colors = colors_dark if self._theme == "dark" else colors_light
        
        for key, color in colors.items():
            if key in self._device_type:
                return color
        
        return colors["generic"]
    
    def _setup_ui(self):
        """Setup chip UI"""
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(6)
        
        # Icon
        icon_label = QtWidgets.QLabel(self._get_device_icon())
        icon_label.setFont(QtGui.QFont("", 11))
        layout.addWidget(icon_label)
        
        # Name (bold)
        name_label = QtWidgets.QLabel(self._name)
        font = QtGui.QFont()
        font.setBold(True)
        font.setPointSize(10)
        name_label.setFont(font)
        layout.addWidget(name_label)
        
        # Position (subtle)
        if self._position:
            pos_label = QtWidgets.QLabel(f"({self._position[0]}, {self._position[1]})")
            pos_font = QtGui.QFont()
            pos_font.setPointSize(9)
            pos_label.setFont(pos_font)
            pos_label.setStyleSheet("color: #888888;")
            layout.addWidget(pos_label)
        
        self.setFixedHeight(28)
    
    def _apply_style(self):
        """Apply chip styling"""
        accent = self._get_type_color()
        
        if self._theme == "dark":
            bg_color = "#2d2d2d"
            text_color = "#e0e0e0"
            border_color = "#444444"
        else:
            bg_color = "#ffffff"
            text_color = "#1f2328"
            border_color = "#d0d7de"
        
        self.setStyleSheet(f"""
            DeviceChip {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                border-left: 3px solid {accent};
                border-radius: 4px;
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


class TopologyResultCard(QtWidgets.QFrame):
    """
    Compact card showing topology operation results.
    
    Displays created devices in a clean grid/flow layout.
    """
    
    def __init__(self, title: str = "Topology Created", 
                 devices: List[Dict] = None,
                 theme: str = "dark", parent=None):
        """
        Initialize result card.
        
        :param title: Card title/header
        :param devices: List of device dicts with 'name', 'type', 'x', 'y'
        :param theme: 'light' or 'dark'
        """
        super().__init__(parent)
        
        self._title = title
        self._devices = devices or []
        self._theme = theme
        self._device_chips: List[DeviceChip] = []
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup card UI"""
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(12, 10, 12, 10)
        main_layout.setSpacing(8)
        
        # Header row with icon and title
        header = QtWidgets.QHBoxLayout()
        header.setSpacing(8)
        
        # Success icon
        icon_label = QtWidgets.QLabel("✓")
        icon_label.setStyleSheet("color: #4caf50; font-size: 14px; font-weight: bold;")
        header.addWidget(icon_label)
        
        # Title
        title_label = QtWidgets.QLabel(self._title)
        font = QtGui.QFont()
        font.setPointSize(11)
        font.setBold(True)
        title_label.setFont(font)
        header.addWidget(title_label)
        
        # Device count badge
        if self._devices:
            count_badge = QtWidgets.QLabel(f"{len(self._devices)} devices")
            count_font = QtGui.QFont()
            count_font.setPointSize(9)
            count_badge.setFont(count_font)
            count_badge.setStyleSheet("""
                background-color: #333333;
                color: #aaaaaa;
                padding: 2px 8px;
                border-radius: 10px;
            """)
            header.addWidget(count_badge)
        
        header.addStretch()
        main_layout.addLayout(header)
        
        # Devices flow layout
        if self._devices:
            devices_widget = QtWidgets.QWidget()
            # Use a flow layout approximation with wrap
            self._flow_layout = FlowLayout(devices_widget)
            self._flow_layout.setContentsMargins(0, 4, 0, 0)
            self._flow_layout.setSpacing(6)
            
            for device in self._devices:
                chip = DeviceChip(
                    name=device.get('name', 'Unknown'),
                    device_type=device.get('type', 'generic'),
                    position=(device.get('x'), device.get('y')) if 'x' in device else None,
                    theme=self._theme
                )
                self._flow_layout.addWidget(chip)
                self._device_chips.append(chip)
            
            main_layout.addWidget(devices_widget)
        
        self.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
    
    def _apply_style(self):
        """Apply card styling"""
        if self._theme == "dark":
            bg_color = "#252526"
            border_color = "#3c3c3c"
            text_color = "#cccccc"
        else:
            bg_color = "#f8f9fa"
            border_color = "#d0d7de"
            text_color = "#1f2328"
        
        self.setStyleSheet(f"""
            TopologyResultCard {{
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
        for chip in self._device_chips:
            chip.set_theme(theme)
    
    def add_device(self, name: str, device_type: str = "generic", 
                   x: int = 0, y: int = 0):
        """Add a device to the card"""
        chip = DeviceChip(
            name=name,
            device_type=device_type,
            position=(x, y),
            theme=self._theme
        )
        self._flow_layout.addWidget(chip)
        self._device_chips.append(chip)


class FlowLayout(QtWidgets.QLayout):
    """
    Flow layout that wraps widgets to the next line when needed.
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._items: List[QtWidgets.QLayoutItem] = []
        self._hspacing = 6
        self._vspacing = 6
    
    def __del__(self):
        item = self.takeAt(0)
        while item:
            item = self.takeAt(0)
    
    def addItem(self, item):
        self._items.append(item)
    
    def horizontalSpacing(self):
        return self._hspacing
    
    def verticalSpacing(self):
        return self._vspacing
    
    def setSpacing(self, spacing):
        self._hspacing = spacing
        self._vspacing = spacing
    
    def count(self):
        return len(self._items)
    
    def itemAt(self, index):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None
    
    def takeAt(self, index):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None
    
    def expandingDirections(self):
        return QtCore.Qt.Orientation(0)
    
    def hasHeightForWidth(self):
        return True
    
    def heightForWidth(self, width):
        return self._do_layout(QtCore.QRect(0, 0, width, 0), True)
    
    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, False)
    
    def sizeHint(self):
        return self.minimumSize()
    
    def minimumSize(self):
        size = QtCore.QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        
        margins = self.contentsMargins()
        size += QtCore.QSize(margins.left() + margins.right(),
                            margins.top() + margins.bottom())
        return size
    
    def _do_layout(self, rect, test_only):
        left, top, right, bottom = self.getContentsMargins()
        effective_rect = rect.adjusted(left, top, -right, -bottom)
        x = effective_rect.x()
        y = effective_rect.y()
        line_height = 0
        
        for item in self._items:
            widget = item.widget()
            hspace = self._hspacing
            vspace = self._vspacing
            
            next_x = x + item.sizeHint().width() + hspace
            
            if next_x - hspace > effective_rect.right() and line_height > 0:
                x = effective_rect.x()
                y = y + line_height + vspace
                next_x = x + item.sizeHint().width() + hspace
                line_height = 0
            
            if not test_only:
                item.setGeometry(QtCore.QRect(
                    QtCore.QPoint(x, y), 
                    item.sizeHint()
                ))
            
            x = next_x
            line_height = max(line_height, item.sizeHint().height())
        
        return y + line_height - rect.y() + bottom
