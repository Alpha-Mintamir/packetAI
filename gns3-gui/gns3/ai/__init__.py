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
AI Agent module for GNS3 - Natural language network design

Key Components:
- ConsoleManager: Programmatic console access with vendor detection
- VendorDetector: Automatic network OS detection (Cisco, Juniper, Arista, etc.)
- CommandTranslator: Vendor-specific command translation
- ToolExecutor: AI tool execution engine
- TerminalOutputWidget: Beautiful terminal output UI
"""

from .console_manager import ConsoleManager, get_console_manager, ConsoleSession
from .vendor_detection import (
    VendorOS, VendorDetector, CommandTranslator, VendorProfile,
    get_vendor_detector, get_command_translator
)

__all__ = [
    # Console management
    'ConsoleManager',
    'get_console_manager',
    'ConsoleSession',
    
    # Vendor detection
    'VendorOS',
    'VendorDetector',
    'CommandTranslator',
    'VendorProfile',
    'get_vendor_detector',
    'get_command_translator',
]
