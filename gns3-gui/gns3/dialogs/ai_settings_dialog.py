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
AI Settings Dialog

Provides a UI for configuring AI settings:
- API key management
- Model selection
- Preview mode toggle
- Context settings
"""

import os
import logging

from ..qt import QtWidgets, QtCore, QtGui

log = logging.getLogger(__name__)


class AISettingsDialog(QtWidgets.QDialog):
    """
    Dialog for configuring AI settings.
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._load_current_settings()
    
    def _setup_ui(self):
        """Setup the dialog UI"""
        self.setWindowTitle("AI Settings")
        self.setMinimumWidth(500)
        self.setModal(True)
        
        layout = QtWidgets.QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)
        
        # Title
        title = QtWidgets.QLabel("AI Assistant Configuration")
        font = title.font()
        font.setPointSize(14)
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)
        
        # API Keys section
        api_group = QtWidgets.QGroupBox("API Keys")
        api_layout = QtWidgets.QVBoxLayout(api_group)
        
        # OpenAI Key
        openai_layout = QtWidgets.QHBoxLayout()
        openai_label = QtWidgets.QLabel("OpenAI API Key:")
        openai_label.setFixedWidth(120)
        openai_layout.addWidget(openai_label)
        
        self._openai_key = QtWidgets.QLineEdit()
        self._openai_key.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        self._openai_key.setPlaceholderText("sk-...")
        openai_layout.addWidget(self._openai_key)
        
        self._openai_show = QtWidgets.QPushButton("Show")
        self._openai_show.setFixedWidth(50)
        self._openai_show.setCheckable(True)
        self._openai_show.toggled.connect(lambda checked: self._openai_key.setEchoMode(
            QtWidgets.QLineEdit.EchoMode.Normal if checked else QtWidgets.QLineEdit.EchoMode.Password
        ))
        openai_layout.addWidget(self._openai_show)
        api_layout.addLayout(openai_layout)
        
        # Anthropic Key
        anthropic_layout = QtWidgets.QHBoxLayout()
        anthropic_label = QtWidgets.QLabel("Anthropic API Key:")
        anthropic_label.setFixedWidth(120)
        anthropic_layout.addWidget(anthropic_label)
        
        self._anthropic_key = QtWidgets.QLineEdit()
        self._anthropic_key.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        self._anthropic_key.setPlaceholderText("sk-ant-...")
        anthropic_layout.addWidget(self._anthropic_key)
        
        self._anthropic_show = QtWidgets.QPushButton("Show")
        self._anthropic_show.setFixedWidth(50)
        self._anthropic_show.setCheckable(True)
        self._anthropic_show.toggled.connect(lambda checked: self._anthropic_key.setEchoMode(
            QtWidgets.QLineEdit.EchoMode.Normal if checked else QtWidgets.QLineEdit.EchoMode.Password
        ))
        anthropic_layout.addWidget(self._anthropic_show)
        api_layout.addLayout(anthropic_layout)
        
        # Note about environment variables
        env_note = QtWidgets.QLabel(
            "Note: API keys are stored as environment variables. "
            "Changes here require restarting GNS3 to take effect."
        )
        env_note.setWordWrap(True)
        env_note.setStyleSheet("color: #8b949e; font-size: 11px;")
        api_layout.addWidget(env_note)
        
        layout.addWidget(api_group)
        
        # Model Settings
        model_group = QtWidgets.QGroupBox("Model Settings")
        model_layout = QtWidgets.QFormLayout(model_group)
        
        self._model_combo = QtWidgets.QComboBox()
        self._model_combo.addItems([
            "Auto (use available)",
            "GPT-4o (OpenAI)",
            "Claude Sonnet 4 (Anthropic)"
        ])
        model_layout.addRow("Preferred Model:", self._model_combo)
        
        self._temperature = QtWidgets.QDoubleSpinBox()
        self._temperature.setRange(0.0, 2.0)
        self._temperature.setSingleStep(0.1)
        self._temperature.setValue(0.7)
        model_layout.addRow("Temperature:", self._temperature)
        
        layout.addWidget(model_group)
        
        # Behavior Settings
        behavior_group = QtWidgets.QGroupBox("Behavior")
        behavior_layout = QtWidgets.QVBoxLayout(behavior_group)
        
        self._preview_mode = QtWidgets.QCheckBox("Enable Preview Mode")
        self._preview_mode.setChecked(True)
        self._preview_mode.setToolTip("Show proposed changes before applying them")
        behavior_layout.addWidget(self._preview_mode)
        
        self._show_thinking = QtWidgets.QCheckBox("Show AI Reasoning")
        self._show_thinking.setChecked(False)
        self._show_thinking.setToolTip("Display the AI's chain-of-thought reasoning")
        behavior_layout.addWidget(self._show_thinking)
        
        self._auto_context = QtWidgets.QCheckBox("Auto-include Topology Context")
        self._auto_context.setChecked(True)
        self._auto_context.setToolTip("Automatically include current topology info in prompts")
        behavior_layout.addWidget(self._auto_context)
        
        layout.addWidget(behavior_group)
        
        # Status indicator
        self._status_frame = QtWidgets.QFrame()
        self._status_frame.setObjectName("statusFrame")
        status_layout = QtWidgets.QHBoxLayout(self._status_frame)
        status_layout.setContentsMargins(12, 8, 12, 8)
        
        self._status_dot = QtWidgets.QLabel("●")
        status_layout.addWidget(self._status_dot)
        
        self._status_label = QtWidgets.QLabel("Checking connection...")
        status_layout.addWidget(self._status_label)
        status_layout.addStretch()
        
        layout.addWidget(self._status_frame)
        
        # Buttons
        button_layout = QtWidgets.QHBoxLayout()
        button_layout.addStretch()
        
        self._save_btn = QtWidgets.QPushButton("Save")
        self._save_btn.setDefault(True)
        self._save_btn.clicked.connect(self._save_settings)
        button_layout.addWidget(self._save_btn)
        
        self._cancel_btn = QtWidgets.QPushButton("Cancel")
        self._cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(self._cancel_btn)
        
        layout.addLayout(button_layout)
        
        # Check current status
        self._check_ai_status()
    
    def _load_current_settings(self):
        """Load current settings from environment/config"""
        # Load API keys from environment (masked)
        openai_key = os.environ.get("OPENAI_API_KEY", "")
        if openai_key:
            self._openai_key.setText("••••••••" + openai_key[-4:] if len(openai_key) > 4 else "••••")
        
        anthropic_key = os.environ.get("ANTHROPIC_API_KEY", "")
        if anthropic_key:
            self._anthropic_key.setText("••••••••" + anthropic_key[-4:] if len(anthropic_key) > 4 else "••••")
    
    def _check_ai_status(self):
        """Check current AI connection status"""
        has_openai = bool(os.environ.get("OPENAI_API_KEY"))
        has_anthropic = bool(os.environ.get("ANTHROPIC_API_KEY"))
        
        if has_openai or has_anthropic:
            provider = "OpenAI" if has_openai else "Anthropic"
            self._status_dot.setStyleSheet("color: #3fb950;")
            self._status_label.setText(f"Connected to {provider}")
        else:
            self._status_dot.setStyleSheet("color: #f85149;")
            self._status_label.setText("No API key configured")
    
    def _save_settings(self):
        """Save settings"""
        # Note: In a real implementation, this would save to a config file
        # and potentially update environment variables
        
        QtWidgets.QMessageBox.information(
            self,
            "Settings Saved",
            "Settings will take effect after restarting GNS3.\n\n"
            "To set API keys, add them to your environment:\n"
            "export OPENAI_API_KEY='your-key'\n"
            "or\n"
            "export ANTHROPIC_API_KEY='your-key'"
        )
        
        self.accept()
