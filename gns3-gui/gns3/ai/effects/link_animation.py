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
Animation effect for AI-created links
"""

import logging
from ...qt import QtWidgets, QtCore, QtGui

log = logging.getLogger(__name__)


class LinkAnimationEffect(QtCore.QObject):
    """
    Animated dash effect for highlighting AI-created links
    """
    
    def __init__(self, link_item, parent=None):
        super().__init__(parent)
        
        self._link_item = link_item
        self._original_pen = None
        self._animation_timer = None
        self._dash_offset = 0
        self._highlight_color = QtGui.QColor("#00FF64")  # Green
        self._duration = 3000  # ms before fade
        
        self._is_animating = False
    
    def start(self, auto_fade: bool = True):
        """Start the link animation"""
        try:
            # Store original pen
            self._original_pen = self._link_item.pen()
            
            # Create animated pen
            self._update_pen()
            
            # Start animation timer
            self._animation_timer = QtCore.QTimer(self)
            self._animation_timer.timeout.connect(self._animate)
            self._animation_timer.start(50)  # 20 FPS
            
            self._is_animating = True
            
            # Setup auto-fade
            if auto_fade:
                QtCore.QTimer.singleShot(self._duration, self.fade_out)
            
            log.debug(f"Started link animation: {self._link_item}")
            
        except Exception as e:
            log.error(f"Failed to start link animation: {e}")
    
    def _update_pen(self):
        """Update link pen with current dash offset"""
        pen = QtGui.QPen(self._highlight_color)
        pen.setWidth(3)
        pen.setStyle(QtCore.Qt.PenStyle.DashLine)
        pen.setDashOffset(self._dash_offset)
        
        self._link_item.setPen(pen)
    
    def _animate(self):
        """Animation frame update"""
        self._dash_offset += 0.5
        if self._dash_offset > 12:
            self._dash_offset = 0
        
        self._update_pen()
    
    def stop(self):
        """Stop the animation immediately"""
        if self._animation_timer:
            self._animation_timer.stop()
            self._animation_timer = None
        
        # Restore original pen
        if self._original_pen and self._link_item:
            self._link_item.setPen(self._original_pen)
        
        self._is_animating = False
    
    def fade_out(self):
        """Fade out the animation"""
        if not self._is_animating:
            return
        
        # Stop animation
        if self._animation_timer:
            self._animation_timer.stop()
        
        # Gradually restore original color
        self._fade_step = 0
        self._fade_timer = QtCore.QTimer(self)
        self._fade_timer.timeout.connect(self._fade_step_callback)
        self._fade_timer.start(50)
    
    def _fade_step_callback(self):
        """Fade step callback"""
        self._fade_step += 1
        
        if self._fade_step >= 10:
            # Animation complete, restore original
            self._fade_timer.stop()
            if self._original_pen and self._link_item:
                self._link_item.setPen(self._original_pen)
            self._is_animating = False
            return
        
        # Interpolate color
        progress = self._fade_step / 10.0
        
        if self._original_pen:
            orig_color = self._original_pen.color()
            r = int(self._highlight_color.red() * (1 - progress) + orig_color.red() * progress)
            g = int(self._highlight_color.green() * (1 - progress) + orig_color.green() * progress)
            b = int(self._highlight_color.blue() * (1 - progress) + orig_color.blue() * progress)
            
            pen = QtGui.QPen(QtGui.QColor(r, g, b))
            pen.setWidth(int(3 * (1 - progress) + self._original_pen.width() * progress))
            pen.setStyle(QtCore.Qt.PenStyle.SolidLine)
            
            self._link_item.setPen(pen)
    
    def set_color(self, color: str):
        """Set highlight color"""
        self._highlight_color = QtGui.QColor(color)
    
    def set_duration(self, duration_ms: int):
        """Set animation duration before fade"""
        self._duration = duration_ms
    
    def is_animating(self) -> bool:
        """Check if animation is running"""
        return self._is_animating


def apply_animation_to_link(link_item, color: str = "#00FF64", auto_fade: bool = True) -> LinkAnimationEffect:
    """
    Apply animation effect to a link item
    
    :param link_item: The LinkItem to apply animation to
    :param color: Highlight color (hex string)
    :param auto_fade: Whether to auto-fade after 3 seconds
    :return: The animation effect object
    """
    try:
        effect = LinkAnimationEffect(link_item)
        effect.set_color(color)
        effect.start(auto_fade)
        
        # Store reference on link for later removal
        link_item._ai_animation_effect = effect
        
        log.debug(f"Applied animation to link: {link_item}")
        return effect
    
    except Exception as e:
        log.error(f"Failed to apply link animation: {e}")
        return None


def remove_animation_from_link(link_item):
    """
    Remove animation effect from a link item
    
    :param link_item: The LinkItem to remove animation from
    """
    try:
        if hasattr(link_item, '_ai_animation_effect'):
            effect = link_item._ai_animation_effect
            if effect:
                effect.stop()
            link_item._ai_animation_effect = None
            
    except Exception as e:
        log.error(f"Failed to remove link animation: {e}")
