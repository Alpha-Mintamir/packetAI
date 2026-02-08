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
Pulsing glow effect for AI-created nodes
"""

import logging
from ...qt import QtWidgets, QtCore, QtGui

log = logging.getLogger(__name__)


class NodeGlowEffect(QtWidgets.QGraphicsDropShadowEffect):
    """
    Pulsing glow effect for highlighting AI-created nodes
    """
    
    def __init__(self, color: str = "#00FF64", parent=None):
        super().__init__(parent)
        
        self._base_color = QtGui.QColor(color)
        self._min_blur = 10
        self._max_blur = 25
        self._pulse_duration = 1000  # ms
        self._fade_duration = 5000  # ms before auto-fade
        
        # Setup effect properties
        self.setColor(self._base_color)
        self.setBlurRadius(self._min_blur)
        self.setOffset(0, 0)
        
        # Pulse animation
        self._pulse_animation = None
        self._fade_timer = None
        
        self._setup_animations()
    
    def _setup_animations(self):
        """Setup pulse animation"""
        self._pulse_animation = QtCore.QPropertyAnimation(self, b"blurRadius")
        self._pulse_animation.setDuration(self._pulse_duration)
        self._pulse_animation.setStartValue(self._min_blur)
        self._pulse_animation.setEndValue(self._max_blur)
        self._pulse_animation.setEasingCurve(QtCore.QEasingCurve.Type.InOutSine)
        self._pulse_animation.setLoopCount(-1)  # Infinite
        
        # Make it ping-pong
        self._pulse_animation.finished.connect(self._reverse_animation)
    
    def _reverse_animation(self):
        """Reverse animation direction for ping-pong effect"""
        if self._pulse_animation:
            start = self._pulse_animation.startValue()
            end = self._pulse_animation.endValue()
            self._pulse_animation.setStartValue(end)
            self._pulse_animation.setEndValue(start)
            self._pulse_animation.start()
    
    def start(self, auto_fade: bool = True):
        """Start the glow effect"""
        self.setEnabled(True)
        
        if self._pulse_animation:
            self._pulse_animation.start()
        
        # Setup auto-fade timer
        if auto_fade:
            self._fade_timer = QtCore.QTimer()
            self._fade_timer.setSingleShot(True)
            self._fade_timer.timeout.connect(self.fade_out)
            self._fade_timer.start(self._fade_duration)
    
    def stop(self):
        """Stop the glow effect immediately"""
        if self._pulse_animation:
            self._pulse_animation.stop()
        
        if self._fade_timer:
            self._fade_timer.stop()
            self._fade_timer = None
        
        self.setEnabled(False)
    
    def fade_out(self):
        """Fade out the glow effect"""
        if self._pulse_animation:
            self._pulse_animation.stop()
        
        # Create fade animation
        fade_anim = QtCore.QPropertyAnimation(self, b"blurRadius")
        fade_anim.setDuration(500)
        fade_anim.setStartValue(self.blurRadius())
        fade_anim.setEndValue(0)
        fade_anim.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        fade_anim.finished.connect(lambda: self.setEnabled(False))
        fade_anim.start()
        
        # Keep reference
        self._fade_animation = fade_anim
    
    def set_color(self, color: str):
        """Change the glow color"""
        self._base_color = QtGui.QColor(color)
        self.setColor(self._base_color)
    
    def set_pulse_duration(self, duration_ms: int):
        """Set pulse duration in milliseconds"""
        self._pulse_duration = duration_ms
        if self._pulse_animation:
            self._pulse_animation.setDuration(duration_ms)
    
    def set_fade_duration(self, duration_ms: int):
        """Set auto-fade duration in milliseconds"""
        self._fade_duration = duration_ms


def apply_glow_to_node(node_item, color: str = "#00FF64", auto_fade: bool = True) -> NodeGlowEffect:
    """
    Apply glow effect to a node item
    
    :param node_item: The NodeItem to apply glow to
    :param color: Glow color (hex string)
    :param auto_fade: Whether to auto-fade after 5 seconds
    :return: The glow effect object
    """
    try:
        # Remove any existing glow effect
        remove_glow_from_node(node_item)
        
        # Create and apply new glow effect
        glow = NodeGlowEffect(color, node_item)
        node_item.setGraphicsEffect(glow)
        glow.start(auto_fade)
        
        # Store reference on node for later removal
        node_item._ai_glow_effect = glow
        
        log.debug(f"Applied glow effect to node: {node_item}")
        return glow
    
    except Exception as e:
        log.error(f"Failed to apply glow effect: {e}")
        return None


def remove_glow_from_node(node_item):
    """
    Remove glow effect from a node item
    
    :param node_item: The NodeItem to remove glow from
    """
    try:
        if hasattr(node_item, '_ai_glow_effect'):
            effect = node_item._ai_glow_effect
            if effect:
                effect.stop()
            node_item._ai_glow_effect = None
        
        # Restore original effect if any, or set to None
        # GNS3 uses QGraphicsColorizeEffect for selection
        current = node_item.graphicsEffect()
        if isinstance(current, NodeGlowEffect):
            node_item.setGraphicsEffect(None)
            
    except Exception as e:
        log.error(f"Failed to remove glow effect: {e}")


class CreationAnimation:
    """
    Animation for node creation (scale + fade in)
    """
    
    @staticmethod
    def apply(node_item, duration_ms: int = 300):
        """
        Apply creation animation to a node item
        
        :param node_item: The NodeItem to animate
        :param duration_ms: Animation duration in milliseconds
        """
        try:
            # Store original transform
            original_scale = node_item.scale()
            
            # Start small and transparent
            node_item.setScale(0.1)
            node_item.setOpacity(0.0)
            
            # Create scale animation
            scale_anim = QtCore.QPropertyAnimation(node_item, b"scale")
            scale_anim.setDuration(duration_ms)
            scale_anim.setStartValue(0.1)
            scale_anim.setEndValue(original_scale)
            scale_anim.setEasingCurve(QtCore.QEasingCurve.Type.OutBack)
            
            # Create opacity animation
            opacity_anim = QtCore.QPropertyAnimation(node_item, b"opacity")
            opacity_anim.setDuration(duration_ms)
            opacity_anim.setStartValue(0.0)
            opacity_anim.setEndValue(1.0)
            opacity_anim.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
            
            # Run both together
            group = QtCore.QParallelAnimationGroup()
            group.addAnimation(scale_anim)
            group.addAnimation(opacity_anim)
            group.start()
            
            # Keep reference to prevent garbage collection
            node_item._creation_animation = group
            
            log.debug(f"Applied creation animation to node: {node_item}")
            
        except Exception as e:
            log.error(f"Failed to apply creation animation: {e}")
            # Ensure node is visible even if animation fails
            node_item.setScale(1.0)
            node_item.setOpacity(1.0)
