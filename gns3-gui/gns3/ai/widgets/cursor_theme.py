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
Cursor IDE-style theme colors for GNS3 AI chat interface.

These colors match Cursor's dark and light themes for a consistent look.
"""

from typing import Dict

# Cursor Dark Theme Colors
CURSOR_DARK = {
    # Backgrounds
    "background": "#1e1e1e",           # Main background
    "surface": "#252526",              # Panels, cards
    "surface_elevated": "#2d2d2d",     # Elevated surfaces (modals, dropdowns)
    "surface_hover": "#2a2d2e",        # Hover state
    
    # Borders
    "border": "#3c3c3c",               # Default border
    "border_subtle": "#2d2d2d",        # Subtle border
    "border_accent": "#0078d4",        # Accent border (focus)
    
    # Text
    "text_primary": "#cccccc",         # Primary text
    "text_secondary": "#8b8b8b",       # Secondary/muted text
    "text_tertiary": "#6e6e6e",        # Tertiary text
    "text_inverse": "#ffffff",         # Inverse text (on accent bg)
    
    # Accent colors
    "accent_primary": "#0078d4",       # Primary accent (blue)
    "accent_secondary": "#a855f7",     # Secondary accent (purple - AI)
    
    # Semantic colors
    "success": "#4ec9b0",              # Success (green-cyan)
    "error": "#f44747",                # Error (red)
    "warning": "#dcdcaa",              # Warning (yellow)
    "info": "#569cd6",                 # Info (blue)
    
    # Terminal colors
    "terminal_bg": "#1e1e1e",          # Terminal background
    "terminal_prompt": "#569cd6",      # $ prompt
    "terminal_command": "#dcdcaa",     # Command text
    "terminal_output": "#d4d4d4",      # Output text
    
    # Button colors
    "button_bg": "#2d2d2d",
    "button_hover": "#3c3c3c",
    "button_active": "#0078d4",
    "button_text": "#cccccc",
    
    # Special
    "selection": "#264f78",            # Selection highlight
    "scrollbar": "#4a4a4a",            # Scrollbar
    "scrollbar_hover": "#5a5a5a",      # Scrollbar hover
}

# Cursor Light Theme Colors
CURSOR_LIGHT = {
    # Backgrounds
    "background": "#ffffff",
    "surface": "#f6f8fa",
    "surface_elevated": "#ffffff",
    "surface_hover": "#f0f0f0",
    
    # Borders
    "border": "#d0d7de",
    "border_subtle": "#e8e8e8",
    "border_accent": "#0969da",
    
    # Text
    "text_primary": "#1f2328",
    "text_secondary": "#656d76",
    "text_tertiary": "#8b949e",
    "text_inverse": "#ffffff",
    
    # Accent colors
    "accent_primary": "#0969da",
    "accent_secondary": "#8250df",
    
    # Semantic colors
    "success": "#2e7d32",
    "error": "#cf222e",
    "warning": "#9a6700",
    "info": "#0550ae",
    
    # Terminal colors
    "terminal_bg": "#f6f8fa",
    "terminal_prompt": "#0550ae",
    "terminal_command": "#795e26",
    "terminal_output": "#1f2328",
    
    # Button colors
    "button_bg": "#f0f0f0",
    "button_hover": "#e0e0e0",
    "button_active": "#0969da",
    "button_text": "#1f2328",
    
    # Special
    "selection": "#add6ff",
    "scrollbar": "#c4c4c4",
    "scrollbar_hover": "#a8a8a8",
}


def get_theme(theme: str) -> Dict[str, str]:
    """
    Get theme colors for the specified theme.
    
    :param theme: "dark" or "light"
    :return: Dictionary of color values
    """
    return CURSOR_DARK if theme == "dark" else CURSOR_LIGHT


def get_color(theme: str, key: str, default: str = "#000000") -> str:
    """
    Get a specific color from the theme.
    
    :param theme: "dark" or "light"
    :param key: Color key (e.g., "background", "text_primary")
    :param default: Default color if key not found
    :return: Color value (hex string)
    """
    colors = get_theme(theme)
    return colors.get(key, default)


# Common stylesheet snippets
def get_scrollbar_style(theme: str) -> str:
    """Get scrollbar stylesheet for the theme"""
    c = get_theme(theme)
    return f"""
        QScrollBar:vertical {{
            background: {c['background']};
            width: 10px;
            margin: 0;
        }}
        QScrollBar::handle:vertical {{
            background: {c['scrollbar']};
            min-height: 20px;
            border-radius: 5px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {c['scrollbar_hover']};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}
        QScrollBar:horizontal {{
            background: {c['background']};
            height: 10px;
            margin: 0;
        }}
        QScrollBar::handle:horizontal {{
            background: {c['scrollbar']};
            min-width: 20px;
            border-radius: 5px;
        }}
        QScrollBar::handle:horizontal:hover {{
            background: {c['scrollbar_hover']};
        }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
            width: 0;
        }}
    """


def get_button_style(theme: str, accent: bool = False) -> str:
    """Get button stylesheet for the theme"""
    c = get_theme(theme)
    
    if accent:
        return f"""
            QPushButton {{
                background-color: {c['accent_primary']};
                color: {c['text_inverse']};
                border: none;
                border-radius: 6px;
                padding: 6px 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {c['accent_primary']}dd;
            }}
            QPushButton:pressed {{
                background-color: {c['accent_primary']}bb;
            }}
        """
    else:
        return f"""
            QPushButton {{
                background-color: {c['button_bg']};
                color: {c['button_text']};
                border: 1px solid {c['border']};
                border-radius: 6px;
                padding: 6px 12px;
            }}
            QPushButton:hover {{
                background-color: {c['button_hover']};
            }}
            QPushButton:pressed {{
                background-color: {c['border']};
            }}
        """


def get_input_style(theme: str) -> str:
    """Get text input stylesheet for the theme"""
    c = get_theme(theme)
    return f"""
        QTextEdit, QLineEdit {{
            background-color: {c['surface']};
            color: {c['text_primary']};
            border: 1px solid {c['border']};
            border-radius: 8px;
            padding: 8px;
            font-size: 13px;
            selection-background-color: {c['selection']};
        }}
        QTextEdit:focus, QLineEdit:focus {{
            border-color: {c['accent_secondary']};
        }}
    """


def get_menu_style(theme: str) -> str:
    """Get menu stylesheet for the theme"""
    c = get_theme(theme)
    return f"""
        QMenu {{
            background-color: {c['surface_elevated']};
            border: 1px solid {c['border']};
            border-radius: 6px;
            padding: 4px;
        }}
        QMenu::item {{
            color: {c['text_primary']};
            padding: 6px 24px;
            border-radius: 4px;
        }}
        QMenu::item:selected {{
            background-color: {c['accent_primary']};
            color: {c['text_inverse']};
        }}
        QMenu::separator {{
            height: 1px;
            background: {c['border']};
            margin: 4px 8px;
        }}
    """
