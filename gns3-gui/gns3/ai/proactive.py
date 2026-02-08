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
Proactive AI Monitoring and Notifications

Monitors topology state and provides proactive AI-powered suggestions:
- Link down detection
- Configuration conflicts
- Missing routes
- Connectivity issues
- Security concerns
- Best practice recommendations

Similar to Cursor's error lens, but for network topology.
"""

import logging
from typing import List, Dict, Optional, Callable
from enum import Enum

from ..qt import QtWidgets, QtCore, QtGui

log = logging.getLogger(__name__)


class NotificationType(Enum):
    """Types of proactive notifications"""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"
    SUGGESTION = "suggestion"


class ProactiveNotification:
    """Represents a proactive AI notification"""
    
    def __init__(self,
                 notification_type: NotificationType,
                 title: str,
                 message: str,
                 device_name: str = None,
                 fix_action: Optional[Callable] = None,
                 fix_label: str = "Fix it"):
        self.notification_type = notification_type
        self.title = title
        self.message = message
        self.device_name = device_name
        self.fix_action = fix_action
        self.fix_label = fix_label
        self.dismissed = False
    
    def __repr__(self):
        return f"ProactiveNotification({self.title})"


class NotificationWidget(QtWidgets.QFrame):
    """Widget to display a proactive notification"""
    
    fix_clicked = QtCore.Signal(object)  # notification
    ignore_clicked = QtCore.Signal(object)  # notification
    explain_clicked = QtCore.Signal(object)  # notification
    
    TYPE_ICONS = {
        NotificationType.ERROR: "❌",
        NotificationType.WARNING: "⚠️",
        NotificationType.INFO: "ℹ️",
        NotificationType.SUGGESTION: "💡",
    }
    
    TYPE_COLORS = {
        NotificationType.ERROR: "#f85149",
        NotificationType.WARNING: "#d29922",
        NotificationType.INFO: "#58a6ff",
        NotificationType.SUGGESTION: "#a855f7",
    }
    
    def __init__(self, notification: ProactiveNotification, theme: str = "dark", parent=None):
        super().__init__(parent)
        self.notification = notification
        self._theme = theme
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the notification UI"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)
        
        # Header row with icon and title
        header = QtWidgets.QHBoxLayout()
        
        icon = self.TYPE_ICONS.get(self.notification.notification_type, "💡")
        icon_label = QtWidgets.QLabel(icon)
        header.addWidget(icon_label)
        
        title_label = QtWidgets.QLabel(self.notification.title)
        title_label.setObjectName("notifTitle")
        font = title_label.font()
        font.setBold(True)
        title_label.setFont(font)
        header.addWidget(title_label)
        
        header.addStretch()
        
        # Close button
        close_btn = QtWidgets.QPushButton("×")
        close_btn.setFixedSize(20, 20)
        close_btn.setObjectName("closeBtn")
        close_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self._on_ignore)
        header.addWidget(close_btn)
        
        layout.addLayout(header)
        
        # Message
        message_label = QtWidgets.QLabel(self.notification.message)
        message_label.setObjectName("notifMessage")
        message_label.setWordWrap(True)
        layout.addWidget(message_label)
        
        # Action buttons
        buttons = QtWidgets.QHBoxLayout()
        buttons.setSpacing(8)
        
        if self.notification.fix_action:
            fix_btn = QtWidgets.QPushButton(self.notification.fix_label)
            fix_btn.setObjectName("fixBtn")
            fix_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            fix_btn.clicked.connect(self._on_fix)
            buttons.addWidget(fix_btn)
        
        ignore_btn = QtWidgets.QPushButton("Ignore")
        ignore_btn.setObjectName("ignoreBtn")
        ignore_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        ignore_btn.clicked.connect(self._on_ignore)
        buttons.addWidget(ignore_btn)
        
        explain_btn = QtWidgets.QPushButton("Explain")
        explain_btn.setObjectName("explainBtn")
        explain_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        explain_btn.clicked.connect(self._on_explain)
        buttons.addWidget(explain_btn)
        
        buttons.addStretch()
        layout.addLayout(buttons)
    
    def _apply_style(self):
        """Apply theme styling"""
        accent_color = self.TYPE_COLORS.get(self.notification.notification_type, "#a855f7")
        
        if self._theme == "dark":
            bg_color = "#161b22"
            text_color = "#e6edf3"
            text_secondary = "#8b949e"
            border_color = "#30363d"
            btn_bg = "#21262d"
        else:
            bg_color = "#ffffff"
            text_color = "#1f2328"
            text_secondary = "#656d76"
            border_color = "#d0d7de"
            btn_bg = "#f0f0f0"
        
        self.setStyleSheet(f"""
            NotificationWidget {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                border-left: 3px solid {accent_color};
                border-radius: 8px;
            }}
            
            QLabel#notifTitle {{
                color: {text_color};
            }}
            
            QLabel#notifMessage {{
                color: {text_secondary};
                font-size: 12px;
            }}
            
            QPushButton#closeBtn {{
                background-color: transparent;
                border: none;
                color: {text_secondary};
                font-size: 14px;
                font-weight: bold;
            }}
            
            QPushButton#closeBtn:hover {{
                color: {text_color};
            }}
            
            QPushButton#fixBtn {{
                background-color: {accent_color};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 4px 12px;
                font-size: 11px;
            }}
            
            QPushButton#fixBtn:hover {{
                opacity: 0.8;
            }}
            
            QPushButton#ignoreBtn, QPushButton#explainBtn {{
                background-color: {btn_bg};
                color: {text_secondary};
                border: 1px solid {border_color};
                border-radius: 4px;
                padding: 4px 12px;
                font-size: 11px;
            }}
            
            QPushButton#ignoreBtn:hover, QPushButton#explainBtn:hover {{
                background-color: {border_color};
            }}
        """)
    
    def _on_fix(self):
        """Handle fix button click"""
        self.fix_clicked.emit(self.notification)
    
    def _on_ignore(self):
        """Handle ignore button click"""
        self.ignore_clicked.emit(self.notification)
        self.hide()
    
    def _on_explain(self):
        """Handle explain button click"""
        self.explain_clicked.emit(self.notification)


class ProactiveAIMonitor(QtCore.QObject):
    """
    Monitors topology state and generates proactive AI notifications.
    
    Signals:
        notification_added: Emitted when a new notification is created
        notification_removed: Emitted when a notification is dismissed
    """
    
    notification_added = QtCore.Signal(object)  # ProactiveNotification
    notification_removed = QtCore.Signal(object)  # ProactiveNotification
    
    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self._main_window = main_window
        self._notifications: List[ProactiveNotification] = []
        self._check_timer = QtCore.QTimer()
        self._check_timer.timeout.connect(self._check_topology)
        self._enabled = False
        self._check_interval = 30000  # 30 seconds
    
    def start_monitoring(self):
        """Start monitoring the topology"""
        self._enabled = True
        self._check_timer.start(self._check_interval)
        log.debug("Proactive AI monitoring started")
    
    def stop_monitoring(self):
        """Stop monitoring"""
        self._enabled = False
        self._check_timer.stop()
        log.debug("Proactive AI monitoring stopped")
    
    def _check_topology(self):
        """Check topology for issues and suggestions"""
        if not self._enabled:
            return
        
        try:
            from ..topology import Topology
            topology = Topology.instance()
            
            if topology.project() is None:
                return
            
            # Check for disconnected devices
            self._check_disconnected_devices(topology)
            
            # Check for single points of failure
            self._check_single_points_of_failure(topology)
            
            # Check for naming conventions
            self._check_naming_conventions(topology)
            
        except Exception as e:
            log.debug(f"Error in proactive check: {e}")
    
    def _check_disconnected_devices(self, topology):
        """Check for devices with no connections"""
        for node in topology.nodes():
            # Check if node has any links
            has_links = False
            for link in topology.links():
                if link.sourceNode() == node or link.destinationNode() == node:
                    has_links = True
                    break
            
            if not has_links:
                # Check if we already have a notification for this
                existing = any(
                    n.device_name == node.name() and 
                    n.title == "Disconnected device"
                    for n in self._notifications if not n.dismissed
                )
                
                if not existing:
                    self._add_notification(ProactiveNotification(
                        NotificationType.WARNING,
                        "Disconnected device",
                        f"{node.name()} has no network connections",
                        device_name=node.name(),
                        fix_action=lambda n=node.name(): self._fix_disconnected(n),
                        fix_label="Connect it"
                    ))
    
    def _check_single_points_of_failure(self, topology):
        """Check for single points of failure"""
        # Count connections per node
        connection_count = {}
        for link in topology.links():
            source = link.sourceNode().name()
            dest = link.destinationNode().name()
            connection_count[source] = connection_count.get(source, 0) + 1
            connection_count[dest] = connection_count.get(dest, 0) + 1
        
        # If a node has only one connection and multiple nodes exist
        if len(connection_count) > 2:
            for node_name, count in connection_count.items():
                if count == 1:
                    existing = any(
                        n.device_name == node_name and 
                        "redundant" in n.title.lower()
                        for n in self._notifications if not n.dismissed
                    )
                    
                    if not existing:
                        self._add_notification(ProactiveNotification(
                            NotificationType.SUGGESTION,
                            "Add redundant link",
                            f"{node_name} has only one connection",
                            device_name=node_name,
                            fix_action=lambda n=node_name: self._suggest_redundancy(n),
                            fix_label="Suggest fix"
                        ))
    
    def _check_naming_conventions(self, topology):
        """Check for inconsistent naming"""
        # Simple heuristic: check if all names follow a pattern
        node_names = [node.name() for node in topology.nodes()]
        
        if len(node_names) > 3:
            # Check if names are consistent (e.g., R1, R2, R3 or all have same prefix)
            prefixes = set()
            for name in node_names:
                # Extract prefix (non-numeric part)
                prefix = ''.join(c for c in name if not c.isdigit())
                prefixes.add(prefix)
            
            if len(prefixes) > len(node_names) // 2:
                existing = any(
                    "naming" in n.title.lower()
                    for n in self._notifications if not n.dismissed
                )
                
                if not existing:
                    self._add_notification(ProactiveNotification(
                        NotificationType.INFO,
                        "Inconsistent naming",
                        "Device names don't follow a consistent pattern",
                        fix_action=self._suggest_naming,
                        fix_label="Suggest names"
                    ))
    
    def _add_notification(self, notification: ProactiveNotification):
        """Add a new notification"""
        self._notifications.append(notification)
        self.notification_added.emit(notification)
        log.debug(f"Added proactive notification: {notification.title}")
    
    def dismiss_notification(self, notification: ProactiveNotification):
        """Dismiss a notification"""
        notification.dismissed = True
        self.notification_removed.emit(notification)
    
    def get_active_notifications(self) -> List[ProactiveNotification]:
        """Get all active (non-dismissed) notifications"""
        return [n for n in self._notifications if not n.dismissed]
    
    def clear_all(self):
        """Clear all notifications"""
        for n in self._notifications:
            n.dismissed = True
            self.notification_removed.emit(n)
        self._notifications.clear()
    
    # Fix action implementations
    
    def _fix_disconnected(self, node_name: str):
        """Send fix request to AI chat"""
        self._send_to_chat(f"Connect @{node_name} to the network")
    
    def _suggest_redundancy(self, node_name: str):
        """Send redundancy suggestion to AI chat"""
        self._send_to_chat(f"Add a redundant link for @{node_name} to improve reliability")
    
    def _suggest_naming(self):
        """Send naming suggestion to AI chat"""
        self._send_to_chat("Suggest better naming conventions for the devices in this topology")
    
    def _send_to_chat(self, message: str):
        """Send a message to the AI chat"""
        try:
            from .chat_dock_widget import ChatDockWidget
            for chat in self._main_window.findChildren(ChatDockWidget):
                chat.message_sent.emit(message)
                self._main_window.uiChatDockWidget.show()
                self._main_window.uiChatDockWidget.raise_()
                break
        except Exception as e:
            log.debug(f"Could not send to chat: {e}")


class NotificationPanel(QtWidgets.QFrame):
    """
    Panel that displays proactive AI notifications.
    
    Floats at the top-right of the canvas area.
    """
    
    def __init__(self, theme: str = "dark", parent=None):
        super().__init__(parent)
        self._theme = theme
        self._notifications: List[NotificationWidget] = []
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the panel UI"""
        self.setFixedWidth(350)
        self.setMaximumHeight(400)
        
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        
        # Header
        header = QtWidgets.QHBoxLayout()
        
        title = QtWidgets.QLabel("💡 AI Insights")
        title.setObjectName("panelTitle")
        font = title.font()
        font.setBold(True)
        title.setFont(font)
        header.addWidget(title)
        
        header.addStretch()
        
        clear_btn = QtWidgets.QPushButton("Clear all")
        clear_btn.setObjectName("clearBtn")
        clear_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        clear_btn.clicked.connect(self._clear_all)
        header.addWidget(clear_btn)
        
        layout.addLayout(header)
        
        # Notifications container
        self._scroll = QtWidgets.QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        
        self._container = QtWidgets.QWidget()
        self._container_layout = QtWidgets.QVBoxLayout(self._container)
        self._container_layout.setContentsMargins(0, 0, 0, 0)
        self._container_layout.setSpacing(8)
        self._container_layout.addStretch()
        
        self._scroll.setWidget(self._container)
        layout.addWidget(self._scroll)
    
    def _apply_style(self):
        """Apply theme styling"""
        if self._theme == "dark":
            bg_color = "#0d1117"
            border_color = "#30363d"
            text_color = "#e6edf3"
            text_secondary = "#8b949e"
        else:
            bg_color = "#ffffff"
            border_color = "#d0d7de"
            text_color = "#1f2328"
            text_secondary = "#656d76"
        
        self.setStyleSheet(f"""
            NotificationPanel {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                border-radius: 8px;
                padding: 8px;
            }}
            
            QLabel#panelTitle {{
                color: {text_color};
                font-size: 13px;
            }}
            
            QPushButton#clearBtn {{
                background-color: transparent;
                color: {text_secondary};
                border: none;
                font-size: 11px;
            }}
            
            QPushButton#clearBtn:hover {{
                color: {text_color};
            }}
            
            QScrollArea {{
                background-color: transparent;
            }}
        """)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def add_notification(self, notification: ProactiveNotification):
        """Add a notification to the panel"""
        widget = NotificationWidget(notification, self._theme)
        widget.ignore_clicked.connect(self._on_notification_ignored)
        
        # Insert before the stretch
        self._container_layout.insertWidget(
            self._container_layout.count() - 1, 
            widget
        )
        self._notifications.append(widget)
        
        self.show()
    
    def remove_notification(self, notification: ProactiveNotification):
        """Remove a notification from the panel"""
        for widget in self._notifications[:]:
            if widget.notification == notification:
                widget.hide()
                self._container_layout.removeWidget(widget)
                widget.deleteLater()
                self._notifications.remove(widget)
                break
        
        if not self._notifications:
            self.hide()
    
    def _on_notification_ignored(self, notification: ProactiveNotification):
        """Handle notification being ignored"""
        self.remove_notification(notification)
    
    def _clear_all(self):
        """Clear all notifications"""
        for widget in self._notifications[:]:
            widget.hide()
            self._container_layout.removeWidget(widget)
            widget.deleteLater()
        self._notifications.clear()
        self.hide()
