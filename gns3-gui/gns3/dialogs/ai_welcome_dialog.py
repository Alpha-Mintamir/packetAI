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
AI-Forward Welcome Dialog

Modern welcome dialog that puts AI first:
- Natural language input to describe desired network
- Example prompts for inspiration
- Quick access to templates and recent projects
"""

import logging
import os

from ..qt import QtWidgets, QtCore, QtGui

log = logging.getLogger(__name__)


class AIWelcomeDialog(QtWidgets.QDialog):
    """
    AI-forward welcome dialog for GNS3.
    
    Features:
    - Natural language input for network description
    - Example prompts
    - Recent projects
    - Template selection
    
    Signals:
        ai_prompt_submitted: Emitted when user submits an AI prompt (text)
        open_project_requested: Emitted when user wants to open a project
        new_blank_project_requested: Emitted when user wants a blank canvas
    """
    
    ai_prompt_submitted = QtCore.Signal(str)
    open_project_requested = QtCore.Signal()
    new_blank_project_requested = QtCore.Signal()
    
    EXAMPLE_PROMPTS = [
        "3 routers in a triangle with OSPF",
        "Campus network with core, distribution, access layers",
        "Simple lab with 2 Cisco routers connected via serial",
        "Data center spine-leaf topology",
        "BGP peering between two autonomous systems",
    ]
    
    def __init__(self, parent=None, theme: str = "dark"):
        super().__init__(parent)
        self._theme = theme
        self._setup_ui()
        self._apply_theme()
    
    def _setup_ui(self):
        """Setup the dialog UI"""
        self.setWindowTitle("Welcome to GNS3 AI Studio")
        self.setMinimumSize(650, 500)
        self.setModal(True)
        
        # Remove window frame for modern look
        self.setWindowFlags(
            QtCore.Qt.WindowType.Dialog |
            QtCore.Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground)
        
        # Main layout
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        # Container with rounded corners
        self._container = QtWidgets.QFrame()
        self._container.setObjectName("welcomeContainer")
        container_layout = QtWidgets.QVBoxLayout(self._container)
        container_layout.setContentsMargins(40, 40, 40, 40)
        container_layout.setSpacing(24)
        
        # Close button in corner
        close_btn = QtWidgets.QPushButton("✕")
        close_btn.setFixedSize(32, 32)
        close_btn.setObjectName("closeButton")
        close_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.reject)
        
        # Header with title and close button
        header_layout = QtWidgets.QHBoxLayout()
        header_layout.addStretch()
        header_layout.addWidget(close_btn)
        container_layout.addLayout(header_layout)
        
        # Logo and title
        title_layout = QtWidgets.QVBoxLayout()
        title_layout.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        
        # Logo
        logo_label = QtWidgets.QLabel("🌐")
        logo_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        logo_font = logo_label.font()
        logo_font.setPointSize(48)
        logo_label.setFont(logo_font)
        title_layout.addWidget(logo_label)
        
        # Title
        title_label = QtWidgets.QLabel("GNS3 AI Studio")
        title_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        title_label.setObjectName("titleLabel")
        title_font = title_label.font()
        title_font.setPointSize(24)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_layout.addWidget(title_label)
        
        # Subtitle
        subtitle_label = QtWidgets.QLabel("Design networks with AI assistance")
        subtitle_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        subtitle_label.setObjectName("subtitleLabel")
        title_layout.addWidget(subtitle_label)
        
        container_layout.addLayout(title_layout)
        
        # AI Input section
        input_section = self._create_ai_input_section()
        container_layout.addWidget(input_section)
        
        # Divider with "or"
        divider_layout = QtWidgets.QHBoxLayout()
        line1 = QtWidgets.QFrame()
        line1.setFrameShape(QtWidgets.QFrame.Shape.HLine)
        line1.setObjectName("dividerLine")
        divider_layout.addWidget(line1)
        
        or_label = QtWidgets.QLabel("or")
        or_label.setObjectName("orLabel")
        divider_layout.addWidget(or_label)
        
        line2 = QtWidgets.QFrame()
        line2.setFrameShape(QtWidgets.QFrame.Shape.HLine)
        line2.setObjectName("dividerLine")
        divider_layout.addWidget(line2)
        
        container_layout.addLayout(divider_layout)
        
        # Action buttons
        buttons_layout = QtWidgets.QHBoxLayout()
        buttons_layout.setSpacing(16)
        
        # Open existing project
        open_btn = QtWidgets.QPushButton("Open Existing Project")
        open_btn.setObjectName("actionButton")
        open_btn.setMinimumHeight(44)
        open_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        open_btn.clicked.connect(self._on_open_project)
        buttons_layout.addWidget(open_btn)
        
        # Blank canvas
        blank_btn = QtWidgets.QPushButton("Blank Canvas")
        blank_btn.setObjectName("actionButton")
        blank_btn.setMinimumHeight(44)
        blank_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        blank_btn.clicked.connect(self._on_blank_canvas)
        buttons_layout.addWidget(blank_btn)
        
        container_layout.addLayout(buttons_layout)
        
        # Spacer
        container_layout.addStretch()
        
        # Footer
        footer = QtWidgets.QLabel("Press Ctrl+K anytime for quick AI commands")
        footer.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        footer.setObjectName("footerLabel")
        container_layout.addWidget(footer)
        
        main_layout.addWidget(self._container)
    
    def _create_ai_input_section(self):
        """Create the AI input section"""
        section = QtWidgets.QFrame()
        section.setObjectName("aiInputSection")
        layout = QtWidgets.QVBoxLayout(section)
        layout.setSpacing(12)
        
        # Input field
        self._ai_input = QtWidgets.QTextEdit()
        self._ai_input.setPlaceholderText("Describe your network and I'll build it...")
        self._ai_input.setObjectName("aiInputField")
        self._ai_input.setMinimumHeight(80)
        self._ai_input.setMaximumHeight(100)
        layout.addWidget(self._ai_input)
        
        # Submit button
        submit_btn = QtWidgets.QPushButton("✨ Build with AI")
        submit_btn.setObjectName("primaryButton")
        submit_btn.setMinimumHeight(44)
        submit_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        submit_btn.clicked.connect(self._on_submit)
        layout.addWidget(submit_btn)
        
        # Example prompts
        examples_label = QtWidgets.QLabel("Examples:")
        examples_label.setObjectName("examplesLabel")
        layout.addWidget(examples_label)
        
        examples_layout = QtWidgets.QVBoxLayout()
        examples_layout.setSpacing(6)
        
        for prompt in self.EXAMPLE_PROMPTS[:3]:
            example_btn = QtWidgets.QPushButton(f"  • {prompt}")
            example_btn.setObjectName("exampleButton")
            example_btn.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
            example_btn.clicked.connect(lambda checked, p=prompt: self._use_example(p))
            examples_layout.addWidget(example_btn)
        
        layout.addLayout(examples_layout)
        
        return section
    
    def _apply_theme(self):
        """Apply theme styling"""
        if self._theme == "dark":
            bg_primary = "#0d1117"
            bg_secondary = "#161b22"
            bg_tertiary = "#21262d"
            border_color = "#30363d"
            text_primary = "#e6edf3"
            text_secondary = "#8b949e"
            accent = "#58a6ff"
            accent_ai = "#a855f7"
        else:
            bg_primary = "#ffffff"
            bg_secondary = "#f6f8fa"
            bg_tertiary = "#f0f0f0"
            border_color = "#d0d7de"
            text_primary = "#1f2328"
            text_secondary = "#656d76"
            accent = "#0969da"
            accent_ai = "#8250df"
        
        self.setStyleSheet(f"""
            AIWelcomeDialog {{
                background-color: transparent;
            }}
            
            QFrame#welcomeContainer {{
                background-color: {bg_primary};
                border: 1px solid {border_color};
                border-radius: 16px;
            }}
            
            QPushButton#closeButton {{
                background-color: transparent;
                border: none;
                color: {text_secondary};
                font-size: 18px;
                border-radius: 16px;
            }}
            
            QPushButton#closeButton:hover {{
                background-color: {bg_tertiary};
                color: {text_primary};
            }}
            
            QLabel#titleLabel {{
                color: {text_primary};
            }}
            
            QLabel#subtitleLabel {{
                color: {text_secondary};
                font-size: 14px;
            }}
            
            QFrame#aiInputSection {{
                background-color: {bg_secondary};
                border: 1px solid {border_color};
                border-radius: 12px;
                padding: 16px;
            }}
            
            QTextEdit#aiInputField {{
                background-color: {bg_primary};
                color: {text_primary};
                border: 1px solid {border_color};
                border-radius: 8px;
                padding: 12px;
                font-size: 14px;
            }}
            
            QTextEdit#aiInputField:focus {{
                border-color: {accent_ai};
            }}
            
            QPushButton#primaryButton {{
                background-color: {accent_ai};
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 14px;
                font-weight: bold;
            }}
            
            QPushButton#primaryButton:hover {{
                background-color: #9333ea;
            }}
            
            QLabel#examplesLabel {{
                color: {text_secondary};
                font-size: 12px;
            }}
            
            QPushButton#exampleButton {{
                background-color: transparent;
                color: {text_secondary};
                border: none;
                text-align: left;
                padding: 4px 0;
                font-size: 12px;
            }}
            
            QPushButton#exampleButton:hover {{
                color: {accent_ai};
            }}
            
            QFrame#dividerLine {{
                background-color: {border_color};
                max-height: 1px;
            }}
            
            QLabel#orLabel {{
                color: {text_secondary};
                padding: 0 16px;
            }}
            
            QPushButton#actionButton {{
                background-color: {bg_tertiary};
                color: {text_primary};
                border: 1px solid {border_color};
                border-radius: 8px;
                font-size: 13px;
            }}
            
            QPushButton#actionButton:hover {{
                background-color: {bg_secondary};
                border-color: {accent};
            }}
            
            QLabel#footerLabel {{
                color: {text_secondary};
                font-size: 11px;
            }}
        """)
    
    def _on_submit(self):
        """Handle AI prompt submission"""
        text = self._ai_input.toPlainText().strip()
        if text:
            self.ai_prompt_submitted.emit(text)
            self.accept()
    
    def _use_example(self, prompt: str):
        """Use an example prompt"""
        self._ai_input.setPlainText(prompt)
        self._ai_input.setFocus()
    
    def _on_open_project(self):
        """Handle open project button"""
        self.open_project_requested.emit()
        self.accept()
    
    def _on_blank_canvas(self):
        """Handle blank canvas button"""
        self.new_blank_project_requested.emit()
        self.accept()
    
    def keyPressEvent(self, event):
        """Handle key press events"""
        if event.key() == QtCore.Qt.Key.Key_Escape:
            self.reject()
        elif event.key() in (QtCore.Qt.Key.Key_Return, QtCore.Qt.Key.Key_Enter):
            if event.modifiers() != QtCore.Qt.KeyboardModifier.ShiftModifier:
                self._on_submit()
        else:
            super().keyPressEvent(event)
    
    def mousePressEvent(self, event):
        """Enable dragging the frameless window"""
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
    
    def mouseMoveEvent(self, event):
        """Handle window dragging"""
        if event.buttons() == QtCore.Qt.MouseButton.LeftButton and hasattr(self, '_drag_pos'):
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
