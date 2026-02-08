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
Canvas Suggestion Overlay

Displays AI suggestions on the canvas as ghost elements:
- Suggested connections between devices
- Recommended new devices to add
- Quick actions based on current topology

Similar to Cursor's ghost text, but for network topologies.
"""

from typing import List, Dict, Optional, Callable
from enum import Enum

from ...qt import QtWidgets, QtCore, QtGui


class SuggestionType(Enum):
    """Types of suggestions"""
    NEW_DEVICE = "new_device"
    NEW_LINK = "new_link"
    CONFIGURATION = "configuration"
    LAYOUT = "layout"


class Suggestion:
    """Represents a topology suggestion"""
    
    def __init__(self,
                 suggestion_type: SuggestionType,
                 title: str,
                 description: str = "",
                 action: Optional[Callable] = None,
                 params: Optional[Dict] = None):
        self.suggestion_type = suggestion_type
        self.title = title
        self.description = description
        self.action = action
        self.params = params or {}
    
    def __repr__(self):
        return f"Suggestion({self.title})"


class SuggestionBubble(QtWidgets.QFrame):
    """A single suggestion bubble that appears near a device"""
    
    clicked = QtCore.Signal(object)  # Suggestion
    dismissed = QtCore.Signal()
    
    def __init__(self, suggestion: Suggestion, theme: str = "dark", parent=None):
        super().__init__(parent)
        self.suggestion = suggestion
        self._theme = theme
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the bubble UI"""
        self.setWindowFlags(
            QtCore.Qt.WindowType.ToolTip |
            QtCore.Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground)
        
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)
        
        # Header with icon
        header_layout = QtWidgets.QHBoxLayout()
        
        icon_map = {
            SuggestionType.NEW_DEVICE: "📦",
            SuggestionType.NEW_LINK: "🔗",
            SuggestionType.CONFIGURATION: "⚙️",
            SuggestionType.LAYOUT: "📐",
        }
        
        icon_label = QtWidgets.QLabel(icon_map.get(self.suggestion.suggestion_type, "💡"))
        header_layout.addWidget(icon_label)
        
        title_label = QtWidgets.QLabel(self.suggestion.title)
        title_label.setObjectName("suggestionTitle")
        header_layout.addWidget(title_label)
        
        header_layout.addStretch()
        layout.addLayout(header_layout)
        
        # Description
        if self.suggestion.description:
            desc_label = QtWidgets.QLabel(self.suggestion.description)
            desc_label.setObjectName("suggestionDesc")
            desc_label.setWordWrap(True)
            layout.addWidget(desc_label)
        
        # Action buttons
        btn_layout = QtWidgets.QHBoxLayout()
        
        accept_btn = QtWidgets.QPushButton("Tab to accept")
        accept_btn.setObjectName("acceptBtn")
        accept_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        accept_btn.clicked.connect(self._on_accept)
        btn_layout.addWidget(accept_btn)
        
        dismiss_btn = QtWidgets.QPushButton("Esc")
        dismiss_btn.setObjectName("dismissBtn")
        dismiss_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        dismiss_btn.clicked.connect(self._on_dismiss)
        btn_layout.addWidget(dismiss_btn)
        
        layout.addLayout(btn_layout)
    
    def _apply_style(self):
        """Apply theme styling"""
        if self._theme == "dark":
            bg_color = "#21262d"
            border_color = "#30363d"
            text_color = "#e6edf3"
            text_secondary = "#8b949e"
            accent = "#a855f7"
        else:
            bg_color = "#ffffff"
            border_color = "#d0d7de"
            text_color = "#1f2328"
            text_secondary = "#656d76"
            accent = "#8250df"
        
        self.setStyleSheet(f"""
            SuggestionBubble {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                border-left: 3px solid {accent};
                border-radius: 8px;
            }}
            
            QLabel#suggestionTitle {{
                color: {text_color};
                font-weight: bold;
                font-size: 12px;
            }}
            
            QLabel#suggestionDesc {{
                color: {text_secondary};
                font-size: 11px;
            }}
            
            QPushButton#acceptBtn {{
                background-color: {accent};
                color: white;
                border: none;
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 10px;
            }}
            
            QPushButton#dismissBtn {{
                background-color: transparent;
                color: {text_secondary};
                border: 1px solid {border_color};
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 10px;
            }}
            
            QPushButton#dismissBtn:hover {{
                background-color: {border_color};
            }}
        """)
    
    def _on_accept(self):
        """Handle accept button"""
        self.clicked.emit(self.suggestion)
    
    def _on_dismiss(self):
        """Handle dismiss button"""
        self.dismissed.emit()


class SuggestionOverlay(QtWidgets.QWidget):
    """
    Overlay widget that displays AI suggestions on the canvas.
    
    Features:
    - Shows suggestions near relevant devices
    - Tab to accept, Esc to dismiss
    - Fades in/out smoothly
    - Positioned relative to canvas items
    
    Signals:
        suggestion_accepted: Emitted when a suggestion is accepted (suggestion)
        suggestion_dismissed: Emitted when suggestions are dismissed
    """
    
    suggestion_accepted = QtCore.Signal(object)  # Suggestion
    suggestion_dismissed = QtCore.Signal()
    
    def __init__(self, parent=None, theme: str = "dark"):
        super().__init__(parent)
        self._theme = theme
        self._suggestions: List[Suggestion] = []
        self._bubbles: List[SuggestionBubble] = []
        self._visible = False
        self._fade_animation = None
        
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setFocusPolicy(QtCore.Qt.FocusPolicy.StrongFocus)
        self.hide()
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        for bubble in self._bubbles:
            bubble._theme = theme
            bubble._apply_style()
    
    def show_suggestions(self, suggestions: List[Suggestion], 
                        anchor_pos: QtCore.QPoint = None):
        """
        Show suggestions at the specified position.
        
        :param suggestions: List of Suggestion objects
        :param anchor_pos: Position to anchor the suggestions (screen coords)
        """
        self._clear_bubbles()
        self._suggestions = suggestions
        
        if not suggestions:
            self.hide()
            return
        
        # Create bubbles
        for i, suggestion in enumerate(suggestions[:3]):  # Max 3 suggestions
            bubble = SuggestionBubble(suggestion, self._theme, self.parent())
            bubble.clicked.connect(self._on_suggestion_clicked)
            bubble.dismissed.connect(self._on_dismissed)
            
            # Position the bubble
            if anchor_pos:
                bubble.move(anchor_pos.x(), anchor_pos.y() + (i * 80))
            
            bubble.show()
            self._bubbles.append(bubble)
        
        self._visible = True
        self.show()
        self.setFocus()
    
    def hide_suggestions(self):
        """Hide all suggestions"""
        self._clear_bubbles()
        self._visible = False
        self.hide()
    
    def _clear_bubbles(self):
        """Clear all suggestion bubbles"""
        for bubble in self._bubbles:
            bubble.hide()
            bubble.deleteLater()
        self._bubbles.clear()
    
    def _on_suggestion_clicked(self, suggestion: Suggestion):
        """Handle suggestion click"""
        self.suggestion_accepted.emit(suggestion)
        self.hide_suggestions()
    
    def _on_dismissed(self):
        """Handle dismissal"""
        self.suggestion_dismissed.emit()
        self.hide_suggestions()
    
    def accept_current(self):
        """Accept the first suggestion"""
        if self._suggestions:
            self.suggestion_accepted.emit(self._suggestions[0])
            self.hide_suggestions()
    
    def keyPressEvent(self, event):
        """Handle keyboard shortcuts"""
        if event.key() == QtCore.Qt.Key.Key_Tab:
            self.accept_current()
            event.accept()
        elif event.key() == QtCore.Qt.Key.Key_Escape:
            self._on_dismissed()
            event.accept()
        else:
            super().keyPressEvent(event)


class SuggestionEngine:
    """
    Engine for generating topology suggestions based on context.
    
    Analyzes current topology and selection to generate relevant suggestions.
    """
    
    def __init__(self):
        self._templates = []
        self._patterns = {}
    
    def generate_suggestions(self, 
                            selected_nodes: List[str],
                            all_nodes: List[str],
                            all_links: List[tuple]) -> List[Suggestion]:
        """
        Generate suggestions based on current topology state.
        
        :param selected_nodes: Names of currently selected nodes
        :param all_nodes: Names of all nodes in topology
        :param all_links: List of (source, dest) tuples
        :returns: List of Suggestion objects
        """
        suggestions = []
        
        # If nodes are selected but not connected
        if len(selected_nodes) >= 2:
            # Check if all selected nodes are connected
            connected = self._are_nodes_connected(selected_nodes, all_links)
            if not connected:
                suggestions.append(Suggestion(
                    SuggestionType.NEW_LINK,
                    "Connect selected devices",
                    "Create links between the selected nodes",
                    params={"nodes": selected_nodes}
                ))
        
        # If a single node is selected
        if len(selected_nodes) == 1:
            node = selected_nodes[0]
            
            # Suggest adding a switch if it's a router without LAN
            if self._looks_like_router(node):
                suggestions.append(Suggestion(
                    SuggestionType.NEW_DEVICE,
                    "Add switch for LAN",
                    f"Add a switch connected to {node}",
                    params={"device": "switch", "connect_to": node}
                ))
            
            # Suggest redundant connection
            connections = self._count_connections(node, all_links)
            if connections == 1:
                suggestions.append(Suggestion(
                    SuggestionType.NEW_LINK,
                    "Add redundant link",
                    f"Create a backup connection for {node}",
                    params={"node": node}
                ))
        
        # If topology is empty
        if not all_nodes:
            suggestions.append(Suggestion(
                SuggestionType.NEW_DEVICE,
                "Add a router",
                "Start building your topology with a router",
                params={"device": "router"}
            ))
        
        # If nodes exist but no links
        if len(all_nodes) >= 2 and not all_links:
            suggestions.append(Suggestion(
                SuggestionType.NEW_LINK,
                "Connect your devices",
                "Create links between devices to build a network",
            ))
        
        return suggestions[:3]  # Max 3 suggestions
    
    def _are_nodes_connected(self, nodes: List[str], links: List[tuple]) -> bool:
        """Check if all nodes are interconnected"""
        if len(nodes) < 2:
            return True
        
        # Simple check: at least one link between any pair
        for source, dest in links:
            if source in nodes and dest in nodes:
                return True
        return False
    
    def _looks_like_router(self, name: str) -> bool:
        """Heuristic to check if node name suggests a router"""
        name_lower = name.lower()
        return any(x in name_lower for x in ['r', 'router', 'rtr', 'core', 'edge'])
    
    def _count_connections(self, node: str, links: List[tuple]) -> int:
        """Count connections to a node"""
        count = 0
        for source, dest in links:
            if source == node or dest == node:
                count += 1
        return count
