# -*- coding: utf-8 -*-
#
# Copyright (C) 2014 GNS3 Technologies Inc.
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
Cursor-style Compute Summary View.

Modern server list showing all compute servers, their status, and resource usage.
"""

from .qt import QtGui, QtCore, QtWidgets
from .compute_manager import ComputeManager
from .topology import Topology
from .node import Node
from .ai.widgets.cursor_theme import get_theme, get_scrollbar_style

import logging
log = logging.getLogger(__name__)


class ComputeItem(QtWidgets.QTreeWidgetItem):
    """
    Custom item for the QTreeWidget instance
    (topology summary view).

    :param parent: parent widget
    :param compute: Compute instance
    """

    def __init__(self, parent, compute):

        super().__init__(parent)
        self._compute = compute
        self._parent = parent
        self._status = "unknown"

        self._refreshStatusSlot()

    def _refreshStatusSlot(self):
        """
        Changes the icon to show the node status (started, stopped etc.)
        """

        if self is None:
            return

        usage = None
        text = self._compute.name()

        if self._compute.cpuUsagePercent() is not None:
            text = "{} CPU {}%, RAM {}%".format(text, self._compute.cpuUsagePercent(), self._compute.memoryUsagePercent())

        self.setText(0, text)
        if self._compute.connected():
            self._status = "connected"
            self.setToolTip(0, "Server {} version {} running on {}".format(self._compute.name(),
                                                                           self._compute.capabilities().get("version", "n/a"),
                                                                           self._compute.capabilities().get("platform", "")))
            if usage is None or (self._compute.cpuUsagePercent() < 90 and self._compute.memoryUsagePercent() < 90):
                self.setIcon(0, QtGui.QIcon(':/icons/led_green.svg'))
            else:
                self.setIcon(0, QtGui.QIcon(':/icons/led_yellow.svg'))
        else:
            last_error = self._compute.lastError()
            if last_error:
                self.setToolTip(0, "Failed to connect to {}: {}".format(self._compute.name(), last_error))
                self.setIcon(0, QtGui.QIcon(':/icons/led_red.svg'))
            elif self._status == "unknown":
                self.setToolTip(0, "Discovering or connecting to {}...".format(self._compute.name()))
                self.setIcon(0, QtGui.QIcon(':/icons/led_gray.svg'))
            else:
                self._status = "stopped"
                self.setToolTip(0, "{} is stopped or cannot be reached".format(self._compute.name()))
                self.setIcon(0, QtGui.QIcon(':/icons/led_red.svg'))
        self._parent.sortItems(0, QtCore.Qt.SortOrder.AscendingOrder)

        # add nodes belonging to this compute
        self.takeChildren()
        nodes = Topology.instance().nodes()
        for node in nodes:
            if node.compute().id() == self._compute.id():
                item = QtWidgets.QTreeWidgetItem()
                item.setText(0, node.name())
                if node.status() == Node.started:
                    item.setIcon(0, QtGui.QIcon(':/icons/led_green.svg'))
                elif node.status() == Node.suspended:
                    item.setIcon(0, QtGui.QIcon(':/icons/led_yellow.svg'))
                else:
                    item.setIcon(0, QtGui.QIcon(':/icons/led_red.svg'))
                self.addChild(item)
        self.sortChildren(0, QtCore.Qt.SortOrder.AscendingOrder)


class ComputeSummaryView(QtWidgets.QTreeWidget):
    """
    Cursor-style Compute Summary View.
    
    Modern tree widget showing:
    - All compute servers with connection status
    - CPU/RAM usage indicators
    - Nodes running on each server
    
    :param parent: parent widget
    """

    def __init__(self, parent):
        super().__init__(parent)
        self._computes = {}
        self._theme = "dark"
        
        # Connect signals
        ComputeManager.instance().created_signal.connect(self._computeAddedSlot)
        ComputeManager.instance().updated_signal.connect(self._computeUpdatedSlot)
        ComputeManager.instance().deleted_signal.connect(self._computeRemovedSlot)
        
        # Modern styling
        self.setHeaderHidden(True)
        self.setAnimated(True)
        self.setIndentation(16)
        self.setUniformRowHeights(True)
        
        # Apply theme
        self._apply_theme()
        
        # Load existing computes
        for compute in ComputeManager.instance().computes():
            self._computeAddedSlot(compute.id())
    
    def set_theme(self, theme: str):
        """Set theme (dark/light)"""
        self._theme = theme
        self._apply_theme()
    
    def _apply_theme(self):
        """Apply modern Cursor-style theme"""
        c = get_theme(self._theme)
        
        self.setStyleSheet(f"""
            ComputeSummaryView {{
                background-color: {c['background']};
                color: {c['text_primary']};
                border: none;
                outline: none;
                font-size: 13px;
            }}
            ComputeSummaryView::item {{
                padding: 6px 8px;
                border-radius: 4px;
                margin: 1px 4px;
            }}
            ComputeSummaryView::item:hover {{
                background-color: {c['surface_hover']};
            }}
            ComputeSummaryView::item:selected {{
                background-color: {c['accent_primary']};
                color: {c['text_inverse']};
            }}
            ComputeSummaryView::item:selected:hover {{
                background-color: {c['accent_primary']}dd;
            }}
            ComputeSummaryView::branch {{
                background-color: transparent;
            }}
            ComputeSummaryView::branch:has-children:!has-siblings:closed,
            ComputeSummaryView::branch:closed:has-children:has-siblings {{
                border-image: none;
                image: url(:/icons/chevron-right.svg);
            }}
            ComputeSummaryView::branch:open:has-children:!has-siblings,
            ComputeSummaryView::branch:open:has-children:has-siblings {{
                border-image: none;
                image: url(:/icons/chevron-down.svg);
            }}
            {get_scrollbar_style(self._theme)}
        """)

    def _computeAddedSlot(self, compute_id):
        """
        Called when a compute is added to the list of computes

        :params url: URL of the compute
        """

        compute = ComputeManager.instance().getCompute(compute_id)
        if ComputeManager.instance().computeIsTheRemoteGNS3VM(compute):
            return
        self._computes[compute_id] = ComputeItem(self, compute)

    def _computeUpdatedSlot(self, compute_id):
        """
        Called when a compute is updated

        :params url: URL of the compute
        """

        if compute_id in self._computes:
            compute = ComputeManager.instance().getCompute(compute_id)
            # We hide the remote GNS3 VM
            if ComputeManager.instance().computeIsTheRemoteGNS3VM(compute):
                self._computeRemovedSlot(compute_id)
            else:
                self._computes[compute_id]._refreshStatusSlot()
        else:
            self._computeAddedSlot(compute_id)

    def _computeRemovedSlot(self, compute_id):
        """
        Called when a compute is removed to the list of computes

        :params url: URL of the compute
        """

        if compute_id in self._computes:
            self.takeTopLevelItem(self.indexOfTopLevelItem(self._computes[compute_id]))
            del self._computes[compute_id]
