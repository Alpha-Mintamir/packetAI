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
Inline configuration editor for quick device configuration on the canvas.

Features:
- Floating editor near selected device
- Cisco IOS syntax highlighting
- Apply button to send config to device console
- AI Assist button for configuration help
"""

from typing import Optional, Callable

from ...qt import QtWidgets, QtCore, QtGui
from .syntax_highlighter import NetworkConfigHighlighter


class InlineConfigEditor(QtWidgets.QFrame):
    """
    Floating editor for quick device configuration.
    
    Appears near a selected device on the canvas and allows
    quick configuration entry with syntax highlighting.
    
    Signals:
        config_applied: Emitted when config is applied (device_name, config_text)
        ai_assist_requested: Emitted when AI assist is requested (device_name, context)
        editor_closed: Emitted when editor is closed
    """
    
    config_applied = QtCore.Signal(str, str)  # (device_name, config_text)
    ai_assist_requested = QtCore.Signal(str, str)  # (device_name, context)
    editor_closed = QtCore.Signal()
    
    def __init__(self, theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._device_name = ""
        self._device_type = ""
        
        self.setWindowFlags(
            QtCore.Qt.WindowType.Popup |
            QtCore.Qt.WindowType.FramelessWindowHint
        )
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the editor UI"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        
        # Header
        header_layout = QtWidgets.QHBoxLayout()
        
        # Device name
        self._device_label = QtWidgets.QLabel("Configure Device")
        font = QtGui.QFont()
        font.setBold(True)
        font.setPointSize(10)
        self._device_label.setFont(font)
        header_layout.addWidget(self._device_label)
        
        header_layout.addStretch()
        
        # Close button
        close_btn = QtWidgets.QPushButton("×")
        close_btn.setFixedSize(24, 24)
        close_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.close)
        close_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                font-size: 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: rgba(0, 0, 0, 0.1);
                border-radius: 12px;
            }
        """)
        header_layout.addWidget(close_btn)
        
        layout.addLayout(header_layout)
        
        # Config templates dropdown
        templates_layout = QtWidgets.QHBoxLayout()
        
        templates_label = QtWidgets.QLabel("Template:")
        templates_layout.addWidget(templates_label)
        
        self._templates_combo = QtWidgets.QComboBox()
        self._templates_combo.addItems([
            "-- Select Template --",
            "Basic Interface Config",
            "OSPF Configuration",
            "BGP Configuration",
            "EIGRP Configuration",
            "Static Routes",
            "VLAN Configuration",
            "ACL Configuration",
        ])
        self._templates_combo.currentIndexChanged.connect(self._on_template_selected)
        templates_layout.addWidget(self._templates_combo, stretch=1)
        
        layout.addLayout(templates_layout)
        
        # Config text editor
        self._config_editor = QtWidgets.QPlainTextEdit()
        self._config_editor.setPlaceholderText(
            "Enter configuration commands here...\n\n"
            "Example:\n"
            "interface GigabitEthernet0/0\n"
            "  ip address 10.0.0.1 255.255.255.0\n"
            "  no shutdown"
        )
        self._config_editor.setMinimumSize(350, 200)
        self._config_editor.setFont(QtGui.QFont("Consolas", 10))
        
        # Apply syntax highlighting
        self._highlighter = NetworkConfigHighlighter(self._config_editor.document())
        
        layout.addWidget(self._config_editor)
        
        # Button row
        button_layout = QtWidgets.QHBoxLayout()
        
        # AI Assist button
        self._ai_assist_btn = QtWidgets.QPushButton("AI Assist")
        self._ai_assist_btn.setFixedHeight(32)
        self._ai_assist_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._ai_assist_btn.clicked.connect(self._on_ai_assist)
        button_layout.addWidget(self._ai_assist_btn)
        
        button_layout.addStretch()
        
        # Cancel button
        cancel_btn = QtWidgets.QPushButton("Cancel")
        cancel_btn.setFixedSize(80, 32)
        cancel_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.close)
        button_layout.addWidget(cancel_btn)
        
        # Apply button
        self._apply_btn = QtWidgets.QPushButton("Apply Config")
        self._apply_btn.setFixedSize(100, 32)
        self._apply_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._apply_btn.clicked.connect(self._on_apply)
        button_layout.addWidget(self._apply_btn)
        
        layout.addLayout(button_layout)
        
        self.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
    
    def _apply_style(self):
        """Apply theme styling with AI-native aesthetics"""
        if self._theme == "dark":
            bg_color = "#0d1117"
            bg_secondary = "#161b22"
            text_color = "#e6edf3"
            text_secondary = "#8b949e"
            border_color = "#30363d"
            editor_bg = "#0d1117"
            apply_bg = "#3fb950"
            ai_bg = "#a855f7"  # Purple for AI
        else:
            bg_color = "#FFFFFF"
            bg_secondary = "#f6f8fa"
            text_color = "#1f2328"
            text_secondary = "#656d76"
            border_color = "#d0d7de"
            editor_bg = "#FFFFFF"
            apply_bg = "#2da44e"
            ai_bg = "#8250df"  # Purple for AI
        
        self.setStyleSheet(f"""
            InlineConfigEditor {{
                background-color: {bg_color};
                border: 2px solid {border_color};
                border-radius: 8px;
            }}
            QLabel {{
                color: {text_color};
                background: transparent;
            }}
            QPlainTextEdit {{
                background-color: {editor_bg};
                color: {text_color};
                border: 1px solid {border_color};
                border-radius: 4px;
                padding: 8px;
            }}
            QComboBox {{
                background-color: {editor_bg};
                color: {text_color};
                border: 1px solid {border_color};
                border-radius: 4px;
                padding: 4px 8px;
            }}
            QPushButton {{
                background-color: {border_color};
                color: {text_color};
                border: none;
                border-radius: 6px;
                padding: 6px 12px;
            }}
            QPushButton:hover {{
                background-color: {bg_color};
                border: 1px solid {border_color};
            }}
            QPushButton#applyBtn {{
                background-color: {apply_bg};
                color: white;
            }}
            QPushButton#applyBtn:hover {{
                background-color: #388E3C;
            }}
            QPushButton#aiBtn {{
                background-color: {ai_bg};
                color: white;
            }}
            QPushButton#aiBtn:hover {{
                background-color: #1565C0;
            }}
        """)
        
        self._apply_btn.setObjectName("applyBtn")
        self._ai_assist_btn.setObjectName("aiBtn")
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def show_for_device(self, device_name: str, device_type: str = "", 
                        position: QtCore.QPoint = None):
        """
        Show the editor for a specific device.
        
        :param device_name: Name of the device
        :param device_type: Type of device (router, switch, etc.)
        :param position: Screen position to show the editor
        """
        self._device_name = device_name
        self._device_type = device_type
        
        self._device_label.setText(f"Configure: {device_name}")
        
        # Clear previous content
        self._config_editor.clear()
        self._templates_combo.setCurrentIndex(0)
        
        # Position the editor
        if position:
            self.move(position)
        
        self.show()
        self._config_editor.setFocus()
    
    def _on_template_selected(self, index: int):
        """Handle template selection"""
        if index <= 0:
            return
        
        template = self._templates_combo.currentText()
        config = self._get_template_config(template)
        
        if config:
            self._config_editor.setPlainText(config)
    
    def _get_template_config(self, template_name: str) -> str:
        """Get configuration template"""
        templates = {
            "Basic Interface Config": f"""\
! Basic interface configuration for {self._device_name}
interface GigabitEthernet0/0
 description Connected to [NETWORK]
 ip address 10.0.0.1 255.255.255.0
 no shutdown
!
""",
            "OSPF Configuration": f"""\
! OSPF configuration for {self._device_name}
router ospf 1
 router-id 1.1.1.1
 network 10.0.0.0 0.0.0.255 area 0
 passive-interface default
 no passive-interface GigabitEthernet0/0
!
""",
            "BGP Configuration": f"""\
! BGP configuration for {self._device_name}
router bgp 65000
 bgp router-id 1.1.1.1
 neighbor 10.0.0.2 remote-as 65001
 !
 address-family ipv4 unicast
  network 10.0.0.0 mask 255.255.255.0
  neighbor 10.0.0.2 activate
 exit-address-family
!
""",
            "EIGRP Configuration": f"""\
! EIGRP configuration for {self._device_name}
router eigrp 100
 network 10.0.0.0 0.0.0.255
 passive-interface default
 no passive-interface GigabitEthernet0/0
!
""",
            "Static Routes": f"""\
! Static routes for {self._device_name}
ip route 0.0.0.0 0.0.0.0 10.0.0.254
ip route 192.168.0.0 255.255.255.0 10.0.0.2
!
""",
            "VLAN Configuration": f"""\
! VLAN configuration for {self._device_name}
vlan 10
 name USERS
!
vlan 20
 name SERVERS
!
interface Vlan10
 ip address 10.10.0.1 255.255.255.0
!
interface Vlan20
 ip address 10.20.0.1 255.255.255.0
!
""",
            "ACL Configuration": f"""\
! ACL configuration for {self._device_name}
ip access-list extended PERMIT_WEB
 permit tcp any any eq 80
 permit tcp any any eq 443
 deny ip any any log
!
interface GigabitEthernet0/0
 ip access-group PERMIT_WEB in
!
""",
        }
        
        return templates.get(template_name, "")
    
    def _on_apply(self):
        """Handle apply button click"""
        config = self._config_editor.toPlainText().strip()
        
        if not config:
            QtWidgets.QMessageBox.warning(
                self, "No Configuration",
                "Please enter configuration commands."
            )
            return
        
        self.config_applied.emit(self._device_name, config)
        self.close()
    
    def _on_ai_assist(self):
        """Handle AI assist button click"""
        current_config = self._config_editor.toPlainText()
        
        context = f"Device: {self._device_name}\n"
        if self._device_type:
            context += f"Type: {self._device_type}\n"
        if current_config:
            context += f"Current draft:\n{current_config}"
        
        self.ai_assist_requested.emit(self._device_name, context)
    
    def get_config(self) -> str:
        """Get the current configuration text"""
        return self._config_editor.toPlainText()
    
    def set_config(self, config: str):
        """Set the configuration text"""
        self._config_editor.setPlainText(config)
    
    def closeEvent(self, event):
        """Handle close event"""
        self.editor_closed.emit()
        super().closeEvent(event)
    
    def keyPressEvent(self, event):
        """Handle key presses"""
        if event.key() == QtCore.Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)
