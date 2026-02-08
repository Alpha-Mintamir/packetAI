#!/usr/bin/env python
#
# Copyright (C) 2016 GNS3 Technologies Inc.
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
Cursor-style Nodes Dock Widget - Modern template browser.
"""

from .qt import QtWidgets, QtGui, QtCore
from .settings import NODES_VIEW_SETTINGS
from .local_config import LocalConfig
from .ai.widgets.cursor_theme import get_theme, get_scrollbar_style


class NodesDockWidget(QtWidgets.QDockWidget):
    """
    Modern Cursor-style Nodes Dock Widget.
    
    Features:
    - Clean dark/light theme support
    - Modern search input styling
    - Smooth tree view with hover effects
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._settings = LocalConfig.instance().loadSectionSettings("NodesView", NODES_VIEW_SETTINGS)
        self._theme = "dark"
        
        # Apply initial theme after parent is set
        QtCore.QTimer.singleShot(100, self._apply_theme)

    def _filterTextChangedSlot(self, text):
        self.parent().uiNodesView.setCurrentSearch(text)
        self.parent().uiNodesView.refresh()

    def populateNodesView(self, category):
        self.parent().uiNodesFilterLineEdit.textChanged.connect(self._filterTextChangedSlot)
        self.parent().uiNodesView.clear()
        text = self.parent().uiNodesFilterLineEdit.text().strip().lower()
        self.parent().uiNodesView.populateNodesView(category, text)
    
    def set_theme(self, theme: str):
        """Set the theme (dark/light)"""
        self._theme = theme
        self._apply_theme()
    
    def _apply_theme(self):
        """Apply modern Cursor-style theme"""
        c = get_theme(self._theme)
        
        # Style the dock widget and its contents
        self.setStyleSheet(f"""
            NodesDockWidget {{
                background-color: {c['background']};
                border: none;
            }}
            NodesDockWidget::title {{
                background-color: {c['surface']};
                color: {c['text_primary']};
                padding: 8px;
                font-weight: bold;
            }}
            QWidget {{
                background-color: {c['background']};
                color: {c['text_primary']};
            }}
            QLineEdit {{
                background-color: {c['surface']};
                color: {c['text_primary']};
                border: 1px solid {c['border']};
                border-radius: 6px;
                padding: 8px 12px;
                font-size: 13px;
                selection-background-color: {c['selection']};
            }}
            QLineEdit:focus {{
                border-color: {c['accent_primary']};
            }}
            QLineEdit::placeholder {{
                color: {c['text_tertiary']};
            }}
            QTreeWidget {{
                background-color: {c['background']};
                color: {c['text_primary']};
                border: none;
                outline: none;
                font-size: 13px;
            }}
            QTreeWidget::item {{
                padding: 6px 4px;
                border-radius: 4px;
                margin: 1px 4px;
            }}
            QTreeWidget::item:hover {{
                background-color: {c['surface_hover']};
            }}
            QTreeWidget::item:selected {{
                background-color: {c['accent_primary']};
                color: {c['text_inverse']};
            }}
            QTreeWidget::branch {{
                background-color: transparent;
            }}
            QTreeWidget::branch:has-children:!has-siblings:closed,
            QTreeWidget::branch:closed:has-children:has-siblings {{
                border-image: none;
                image: url(:/icons/chevron-right.svg);
            }}
            QTreeWidget::branch:open:has-children:!has-siblings,
            QTreeWidget::branch:open:has-children:has-siblings {{
                border-image: none;
                image: url(:/icons/chevron-down.svg);
            }}
            QHeaderView::section {{
                background-color: {c['surface']};
                color: {c['text_secondary']};
                border: none;
                border-bottom: 1px solid {c['border']};
                padding: 6px 8px;
                font-weight: 600;
                font-size: 11px;
                text-transform: uppercase;
            }}
            {get_scrollbar_style(self._theme)}
        """)