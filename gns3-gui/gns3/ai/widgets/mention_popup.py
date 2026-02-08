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
Mention popup widget for @ autocomplete in chat input.
Provides autocomplete for devices, interfaces, links, and templates.
"""

from enum import Enum
from typing import List, Dict, Optional, Callable

from ...qt import QtWidgets, QtCore, QtGui


class MentionType(Enum):
    """Types of mentionable items"""
    DEVICE = "device"
    INTERFACE = "interface"
    LINK = "link"
    TEMPLATE = "template"
    GROUP = "group"


class MentionItem:
    """Represents a mentionable item"""
    
    def __init__(self, name: str, mention_type: MentionType, 
                 display_name: str = None, description: str = None,
                 icon: str = None, parent: str = None):
        self.name = name
        self.mention_type = mention_type
        self.display_name = display_name or name
        self.description = description or ""
        self.icon = icon
        self.parent = parent  # For interfaces: parent device name
    
    def get_mention_text(self) -> str:
        """Get the text to insert when this item is selected"""
        if self.mention_type == MentionType.INTERFACE and self.parent:
            return f"@{self.parent}:{self.name}"
        elif self.mention_type == MentionType.LINK:
            return f"@{self.name}"
        else:
            return f"@{self.name}"
    
    def __repr__(self):
        return f"MentionItem({self.name}, {self.mention_type})"


class MentionPopup(QtWidgets.QListWidget):
    """
    Popup widget for @ mention autocomplete.
    
    Shows a filtered list of mentionable items based on query.
    Supports keyboard navigation (up/down, Enter, Escape).
    
    Signals:
        mention_selected: Emitted when an item is selected (mention_text, item)
        popup_closed: Emitted when popup is closed without selection
    """
    
    mention_selected = QtCore.Signal(str, object)  # (mention_text, MentionItem)
    popup_closed = QtCore.Signal()
    
    # Icons for different mention types
    TYPE_ICONS = {
        MentionType.DEVICE: "🖥",
        MentionType.INTERFACE: "🔌",
        MentionType.LINK: "🔗",
        MentionType.TEMPLATE: "📦",
        MentionType.GROUP: "📁",
    }
    
    TYPE_COLORS = {
        MentionType.DEVICE: "#2196F3",
        MentionType.INTERFACE: "#9C27B0",
        MentionType.LINK: "#4CAF50",
        MentionType.TEMPLATE: "#FF9800",
        MentionType.GROUP: "#795548",
    }
    
    def __init__(self, theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._all_items: List[MentionItem] = []
        self._filtered_items: List[MentionItem] = []
        self._query = ""
        self._max_visible_items = 8
        self._item_height = 36
        
        self._setup_ui()
        self._apply_style()
        
        # Connect signals
        self.itemClicked.connect(self._on_item_clicked)
        self.itemDoubleClicked.connect(self._on_item_double_clicked)
    
    def _setup_ui(self):
        """Setup the popup UI"""
        self.setWindowFlags(
            QtCore.Qt.WindowType.Popup | 
            QtCore.Qt.WindowType.FramelessWindowHint |
            QtCore.Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
        
        # Fixed width, dynamic height
        self.setFixedWidth(300)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        # Enable keyboard navigation
        self.setFocusPolicy(QtCore.Qt.FocusPolicy.StrongFocus)
    
    def _apply_style(self):
        """Apply theme styling"""
        if self._theme == "dark":
            bg_color = "#3E3E3E"
            text_color = "#DEDEDE"
            border_color = "#555555"
            hover_color = "#4E4E4E"
            selected_color = "#5E5E5E"
            desc_color = "#888888"
        else:
            bg_color = "#FFFFFF"
            text_color = "#333333"
            border_color = "#E0E0E0"
            hover_color = "#F5F5F5"
            selected_color = "#E3F2FD"
            desc_color = "#888888"
        
        self.setStyleSheet(f"""
            MentionPopup {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                border-radius: 8px;
                padding: 4px;
            }}
            MentionPopup::item {{
                color: {text_color};
                padding: 8px 12px;
                border-radius: 4px;
            }}
            MentionPopup::item:hover {{
                background-color: {hover_color};
            }}
            MentionPopup::item:selected {{
                background-color: {selected_color};
            }}
        """)
        
        self._desc_color = desc_color
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
        self._refresh_items()
    
    def set_items(self, items: List[MentionItem]):
        """Set the available items for autocomplete"""
        self._all_items = items
        self._refresh_items()
    
    def add_items_from_topology(self, topology):
        """
        Populate items from a GNS3 topology.
        
        :param topology: GNS3 Topology instance
        """
        items = []
        
        try:
            # Add nodes
            for node in topology.nodes():
                items.append(MentionItem(
                    name=node.name(),
                    mention_type=MentionType.DEVICE,
                    description=f"{node.symbol()} • {node.compute().name() if node.compute() else 'Local'}",
                ))
                
                # Add interfaces for this node
                for port in node.ports():
                    items.append(MentionItem(
                        name=port.name(),
                        mention_type=MentionType.INTERFACE,
                        parent=node.name(),
                        description=f"Interface on {node.name()}",
                    ))
            
            # Add links
            for link in topology.links():
                source_port = link.sourcePort()
                dest_port = link.destinationPort()
                if source_port and dest_port:
                    source_node = source_port.node().name() if source_port.node() else "?"
                    dest_node = dest_port.node().name() if dest_port.node() else "?"
                    link_name = f"{source_node}--{dest_node}"
                    items.append(MentionItem(
                        name=link_name,
                        mention_type=MentionType.LINK,
                        description=f"{source_port.name()} ↔ {dest_port.name()}",
                    ))
        
        except Exception as e:
            # If topology access fails, just use empty items
            pass
        
        self._all_items = items
        self._refresh_items()
    
    def add_templates(self, templates: List[Dict]):
        """
        Add template items.
        
        :param templates: List of template dicts with 'name' and optionally 'category'
        """
        for tmpl in templates:
            self._all_items.append(MentionItem(
                name=tmpl.get("name", "Unknown"),
                mention_type=MentionType.TEMPLATE,
                description=tmpl.get("category", "Template"),
            ))
        self._refresh_items()
    
    def show_for_query(self, query: str, position: QtCore.QPoint):
        """
        Show popup for the given query at the given position.
        
        :param query: The search query (text after @)
        :param position: Screen position to show popup
        """
        self._query = query.lower()
        self._filter_items()
        
        if not self._filtered_items:
            self.hide()
            return
        
        # Adjust position to be below cursor
        self.move(position)
        
        # Calculate height based on items
        visible_count = min(len(self._filtered_items), self._max_visible_items)
        height = visible_count * self._item_height + 10
        self.setFixedHeight(height)
        
        # Select first item
        if self.count() > 0:
            self.setCurrentRow(0)
        
        self.show()
        self.setFocus()
    
    def update_query(self, query: str):
        """Update the filter query"""
        self._query = query.lower()
        self._filter_items()
        
        if not self._filtered_items:
            self.hide()
            return
        
        # Select first item if nothing selected
        if self.currentRow() < 0 and self.count() > 0:
            self.setCurrentRow(0)
    
    def _filter_items(self):
        """Filter items based on current query"""
        if not self._query:
            self._filtered_items = self._all_items[:self._max_visible_items * 2]
        else:
            self._filtered_items = []
            for item in self._all_items:
                # Match by name or parent
                if (self._query in item.name.lower() or 
                    self._query in item.display_name.lower() or
                    (item.parent and self._query in item.parent.lower())):
                    self._filtered_items.append(item)
                
                if len(self._filtered_items) >= self._max_visible_items * 2:
                    break
        
        self._refresh_items()
    
    def _refresh_items(self):
        """Refresh the list display"""
        self.clear()
        
        for item in self._filtered_items:
            list_item = QtWidgets.QListWidgetItem()
            list_item.setData(QtCore.Qt.ItemDataRole.UserRole, item)
            
            # Create rich text display
            icon = self.TYPE_ICONS.get(item.mention_type, "•")
            color = self.TYPE_COLORS.get(item.mention_type, "#888888")
            
            # Format display text
            display_text = item.display_name
            if item.parent:
                display_text = f"{item.parent}:{item.name}"
            
            list_item.setText(f"{icon}  {display_text}")
            list_item.setToolTip(item.description)
            
            # Set item height
            list_item.setSizeHint(QtCore.QSize(0, self._item_height))
            
            self.addItem(list_item)
    
    def _on_item_clicked(self, item: QtWidgets.QListWidgetItem):
        """Handle item click"""
        self._select_current_item()
    
    def _on_item_double_clicked(self, item: QtWidgets.QListWidgetItem):
        """Handle item double click"""
        self._select_current_item()
    
    def _select_current_item(self):
        """Select the current item and emit signal"""
        current = self.currentItem()
        if current:
            mention_item = current.data(QtCore.Qt.ItemDataRole.UserRole)
            if mention_item:
                self.mention_selected.emit(mention_item.get_mention_text(), mention_item)
                self.hide()
    
    def select_next(self):
        """Select next item in list"""
        current = self.currentRow()
        if current < self.count() - 1:
            self.setCurrentRow(current + 1)
    
    def select_previous(self):
        """Select previous item in list"""
        current = self.currentRow()
        if current > 0:
            self.setCurrentRow(current - 1)
    
    def confirm_selection(self):
        """Confirm the current selection"""
        self._select_current_item()
    
    def cancel(self):
        """Cancel and close popup"""
        self.hide()
        self.popup_closed.emit()
    
    def keyPressEvent(self, event):
        """Handle keyboard navigation"""
        key = event.key()
        
        if key == QtCore.Qt.Key.Key_Up:
            self.select_previous()
            event.accept()
        elif key == QtCore.Qt.Key.Key_Down:
            self.select_next()
            event.accept()
        elif key in (QtCore.Qt.Key.Key_Return, QtCore.Qt.Key.Key_Enter, QtCore.Qt.Key.Key_Tab):
            self.confirm_selection()
            event.accept()
        elif key == QtCore.Qt.Key.Key_Escape:
            self.cancel()
            event.accept()
        else:
            super().keyPressEvent(event)
    
    def focusOutEvent(self, event):
        """Handle focus loss"""
        # Hide popup when focus is lost
        QtCore.QTimer.singleShot(100, self._check_focus)
        super().focusOutEvent(event)
    
    def _check_focus(self):
        """Check if we should hide (delayed to allow click handling)"""
        if not self.isActiveWindow() and not self.underMouse():
            self.cancel()
