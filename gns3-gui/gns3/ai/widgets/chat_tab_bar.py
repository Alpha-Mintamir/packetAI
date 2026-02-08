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
Cursor-style minimal tab bar for chat sessions.

Just text tabs with minimal styling - no boxes, just underline on active.
"""

from typing import List, Optional
from dataclasses import dataclass
import uuid

from ...qt import QtWidgets, QtCore, QtGui


@dataclass
class ChatSession:
    """Represents a chat session"""
    id: str
    title: str
    is_active: bool = False
    
    @staticmethod
    def create(title: str = "New Chat") -> "ChatSession":
        return ChatSession(id=str(uuid.uuid4()), title=title)


class ChatTab(QtWidgets.QWidget):
    """Single tab - just text, minimal styling"""
    
    clicked = QtCore.Signal(str)
    close_clicked = QtCore.Signal(str)
    
    def __init__(self, session: ChatSession, theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._session = session
        self._theme = theme
        self._is_active = session.is_active
        
        self._setup_ui()
        self._apply_style()
        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
    
    def _setup_ui(self):
        """Setup minimal tab UI"""
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 10, 10)
        layout.setSpacing(8)
        
        # Tab title - larger and bolder
        self._title = QtWidgets.QLabel(self._session.title)
        font = QtGui.QFont()
        font.setPointSize(13)
        font.setBold(True)
        self._title.setFont(font)
        layout.addWidget(self._title)
        
        # Close button - larger
        self._close = QtWidgets.QPushButton("×")
        self._close.setFixedSize(20, 20)
        self._close.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._close.clicked.connect(lambda: self.close_clicked.emit(self._session.id))
        self._close.setVisible(False)
        layout.addWidget(self._close)
    
    def _apply_style(self):
        """Apply Cursor-style minimal theme"""
        if self._theme == "dark":
            if self._is_active:
                text = "#ffffff"
                border = "3px solid #0078d4"
            else:
                text = "#aaaaaa"
                border = "3px solid transparent"
            close_color = "#888888"
            hover_bg = "#3c3c3c"
        else:
            if self._is_active:
                text = "#1f2328"
                border = "3px solid #0969da"
            else:
                text = "#656d76"
                border = "3px solid transparent"
            close_color = "#656d76"
            hover_bg = "#e0e0e0"
        
        self.setStyleSheet(f"""
            ChatTab {{
                background: transparent;
                border: none;
                border-bottom: {border};
            }}
            ChatTab:hover {{
                background-color: {hover_bg};
            }}
            QLabel {{
                color: {text};
                background: transparent;
                font-size: 13px;
            }}
            QPushButton {{
                background: transparent;
                border: none;
                color: {close_color};
                font-size: 16px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                color: {"#ffffff" if self._theme == "dark" else "#1f2328"};
                background-color: {"#555555" if self._theme == "dark" else "#cccccc"};
                border-radius: 3px;
            }}
        """)
    
    def set_active(self, active: bool):
        """Set active state"""
        self._is_active = active
        self._session.is_active = active
        self._apply_style()
    
    def set_title(self, title: str):
        """Set tab title"""
        self._session.title = title
        display = title if len(title) <= 18 else title[:15] + "..."
        self._title.setText(display)
        self._title.setToolTip(title)
    
    def get_session(self) -> ChatSession:
        return self._session
    
    def set_theme(self, theme: str):
        self._theme = theme
        self._apply_style()
    
    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self.clicked.emit(self._session.id)
        super().mousePressEvent(event)
    
    def enterEvent(self, event):
        self._close.setVisible(True)
        super().enterEvent(event)
    
    def leaveEvent(self, event):
        self._close.setVisible(False)
        super().leaveEvent(event)


class ChatTabBar(QtWidgets.QWidget):
    """
    Cursor-style minimal tab bar.
    
    Just text tabs with underline on active.
    Plus and history buttons on right.
    """
    
    tab_selected = QtCore.Signal(str)
    tab_closed = QtCore.Signal(str)
    new_tab_requested = QtCore.Signal()
    history_requested = QtCore.Signal()
    
    def __init__(self, theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._sessions: List[ChatSession] = []
        self._tabs: List[ChatTab] = []
        self._active_id: Optional[str] = None
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup minimal tab bar"""
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 12, 0)
        layout.setSpacing(4)
        
        # Tabs container
        self._tabs_widget = QtWidgets.QWidget()
        self._tabs_layout = QtWidgets.QHBoxLayout(self._tabs_widget)
        self._tabs_layout.setContentsMargins(0, 0, 0, 0)
        self._tabs_layout.setSpacing(0)
        layout.addWidget(self._tabs_widget)
        
        layout.addStretch()
        
        # Gear/settings button - LARGER
        self._settings = QtWidgets.QPushButton("⚙")
        self._settings.setFixedSize(36, 36)
        self._settings.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._settings.setToolTip("Settings")
        layout.addWidget(self._settings)
        
        # Plus button - LARGER
        self._new = QtWidgets.QPushButton("+")
        self._new.setFixedSize(36, 36)
        self._new.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._new.setToolTip("New Chat")
        self._new.clicked.connect(self.new_tab_requested.emit)
        layout.addWidget(self._new)
        
        # History button - LARGER
        self._history = QtWidgets.QPushButton("⏱")
        self._history.setFixedSize(36, 36)
        self._history.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._history.setToolTip("History")
        self._history.clicked.connect(self.history_requested.emit)
        layout.addWidget(self._history)
        
        self.setFixedHeight(48)
    
    def _apply_style(self):
        """Apply Cursor-style minimal theme"""
        if self._theme == "dark":
            bg = "#252526"
            border = "#3c3c3c"
            btn_color = "#cccccc"
            btn_hover = "#ffffff"
        else:
            bg = "#f6f8fa"
            border = "#d0d7de"
            btn_color = "#1f2328"
            btn_hover = "#000000"
        
        self.setStyleSheet(f"""
            ChatTabBar {{
                background-color: {bg};
                border-bottom: 1px solid {border};
            }}
            QPushButton {{
                background: transparent;
                border: none;
                color: {btn_color};
                font-size: 18px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                color: {btn_hover};
                background-color: {"#3c3c3c" if self._theme == "dark" else "#e0e0e0"};
                border-radius: 4px;
            }}
        """)
    
    def set_theme(self, theme: str):
        self._theme = theme
        self._apply_style()
        for tab in self._tabs:
            tab.set_theme(theme)
    
    def add_session(self, session: ChatSession) -> ChatTab:
        """Add a session tab"""
        tab = ChatTab(session, self._theme)
        tab.clicked.connect(self._on_tab_clicked)
        tab.close_clicked.connect(self._on_tab_close)
        
        self._tabs_layout.addWidget(tab)
        self._sessions.append(session)
        self._tabs.append(tab)
        
        if len(self._tabs) == 1 or session.is_active:
            self.select_session(session.id)
        
        return tab
    
    def new_session(self, title: str = "New Chat") -> ChatSession:
        """Create and add a new session"""
        session = ChatSession.create(title)
        self.add_session(session)
        self.select_session(session.id)
        return session
    
    def remove_session(self, session_id: str):
        """Remove a session"""
        for i, session in enumerate(self._sessions):
            if session.id == session_id:
                tab = self._tabs[i]
                self._tabs_layout.removeWidget(tab)
                tab.deleteLater()
                
                self._sessions.pop(i)
                self._tabs.pop(i)
                
                if self._active_id == session_id and self._tabs:
                    self.select_session(self._sessions[max(0, i-1)].id)
                break
    
    def select_session(self, session_id: str):
        """Select a session"""
        self._active_id = session_id
        for tab in self._tabs:
            tab.set_active(tab.get_session().id == session_id)
        self.tab_selected.emit(session_id)
    
    def get_active_session(self) -> Optional[ChatSession]:
        """Get active session"""
        for s in self._sessions:
            if s.id == self._active_id:
                return s
        return None
    
    def get_session_count(self) -> int:
        return len(self._sessions)
    
    def update_session_title(self, session_id: str, title: str):
        """Update session title"""
        for i, s in enumerate(self._sessions):
            if s.id == session_id:
                s.title = title
                self._tabs[i].set_title(title)
                break
    
    def _on_tab_clicked(self, session_id: str):
        self.select_session(session_id)
    
    def _on_tab_close(self, session_id: str):
        self.tab_closed.emit(session_id)
