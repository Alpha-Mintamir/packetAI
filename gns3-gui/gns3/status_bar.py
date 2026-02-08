#!/usr/bin/env python
#
# Copyright (C) 2017 GNS3 Technologies Inc.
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
Cursor-style Status Bar.

Modern, minimal status bar with clean indicators.
"""

import logging

from .qt import QtWidgets, QtGui, QtCore, qslot
from .ai.widgets.cursor_theme import get_theme


class StatusBarHandler(logging.StreamHandler):
    """Handler to route log messages to status bar"""

    def __init__(self, widget):
        super().__init__()
        self._widget = widget
        self.setLevel(logging.WARNING)

    def emit(self, record):
        if record.levelno > logging.WARNING:
            self._widget.addError()
        else:
            self._widget.addWarning()


class StatusBar(QtWidgets.QStatusBar):
    """
    Cursor-style Status Bar.
    
    Modern, minimal design with:
    - Clean error/warning indicators
    - AI status indicator
    - Dark/light theme support
    """

    def __init__(self, parent, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self._parent = parent
        self._errors = 0
        self._warnings = 0
        self._ai_indicator = None
        self._theme = "dark"

        # Apply initial theme
        self._apply_theme()

        # AI Status Indicator (added first, appears on the right)
        self._setup_ai_indicator()

        # Error/Warning button with modern styling
        self._errors_button = QtWidgets.QPushButton()
        self._errors_button.setFlat(True)
        self._errors_button.setIcon(QtGui.QIcon(":/icons/warning.svg"))
        self._errors_button.clicked.connect(self._errorButtonPushedSlot)
        self._errors_button.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.addPermanentWidget(self._errors_button)

        self._refresh()
    
    def set_theme(self, theme: str):
        """Set the theme (dark/light)"""
        self._theme = theme
        self._apply_theme()
        if self._ai_indicator:
            self._ai_indicator.set_theme(theme)
    
    def _apply_theme(self):
        """Apply modern Cursor-style theme to status bar"""
        c = get_theme(self._theme)
        
        self.setStyleSheet(f"""
            StatusBar {{
                background-color: {c['surface']};
                border-top: 1px solid {c['border']};
                min-height: 24px;
                padding: 0 8px;
            }}
            StatusBar QLabel {{
                color: {c['text_secondary']};
                font-size: 12px;
                padding: 0 8px;
            }}
            StatusBar QPushButton {{
                background-color: transparent;
                color: {c['text_secondary']};
                border: none;
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 12px;
            }}
            StatusBar QPushButton:hover {{
                background-color: {c['surface_hover']};
                color: {c['text_primary']};
            }}
        """)
    
    def _setup_ai_indicator(self):
        """Setup the AI status indicator widget"""
        try:
            from .ai.widgets.ai_status import AIStatusIndicator, AIStatusManager
            
            # Determine theme from parent settings
            theme = "light"
            if hasattr(self._parent, 'settings'):
                settings = self._parent.settings()
                if settings.get("style", "").startswith("Charcoal"):
                    theme = "dark"
            
            self._ai_indicator = AIStatusIndicator(theme=theme)
            self._ai_indicator.clicked.connect(self._ai_indicator_clicked)
            
            # Register with global manager
            AIStatusManager.instance().register_indicator(self._ai_indicator)
            
            # Add to status bar
            self.addPermanentWidget(self._ai_indicator)
            
        except Exception as e:
            logging.getLogger().debug(f"Could not setup AI status indicator: {e}")
    
    def _ai_indicator_clicked(self):
        """Handle AI indicator click - show/focus chat panel"""
        if hasattr(self._parent, 'uiChatDockWidget'):
            # Toggle chat dock visibility
            chat_dock = self._parent.uiChatDockWidget
            if chat_dock.isVisible():
                chat_dock.raise_()
            else:
                chat_dock.show()
    
    def set_ai_theme(self, theme: str):
        """Update AI indicator theme"""
        if self._ai_indicator:
            self._ai_indicator.set_theme(theme)
    
    def get_ai_indicator(self):
        """Get the AI status indicator widget"""
        return self._ai_indicator

    def addError(self):
        """
        Increment error count
        """
        self._errors += 1
        self._refresh()

    def addWarning(self):
        """
        Increment warning count
        """
        self._warnings += 1
        self._refresh()

    def _refresh(self):
        if self._errors == 0 and self._warnings == 0:
            self._errors_button.setText("")
            self._errors_button.hide()
            return
        self._errors_button.show()
        text = ""
        if self._errors == 1:
            text += "1 error"
        elif self._errors > 1:
            text += "{} errors".format(self._errors)
        if self._warnings == 1:
            text += " 1 warning"
        elif self._warnings > 1:
            text += " {} warnings".format(self._warnings)
        self._errors_button.setText(text)

    @qslot
    def _errorButtonPushedSlot(self, *args, **kwargs):
        self._parent.uiConsoleDockWidget.toggleViewAction().trigger()
        self._warnings = 0
        self._errors = 0
        self._refresh()
