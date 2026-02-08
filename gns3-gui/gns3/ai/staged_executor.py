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
Staged executor for collecting topology changes before applying.

This enables the preview system by:
1. Collecting proposed changes without executing them
2. Validating changes before execution
3. Providing a preview of what will change
4. Allowing apply/cancel workflow
"""

import logging
from typing import Dict, List, Any, Optional, Callable
from enum import Enum
from dataclasses import dataclass, field

from ..qt import QtCore

log = logging.getLogger(__name__)


class ChangeType(Enum):
    """Types of topology changes"""
    CREATE_NODE = "create_node"
    DELETE_NODE = "delete_node"
    CREATE_LINK = "create_link"
    DELETE_LINK = "delete_link"
    START_NODE = "start_node"
    STOP_NODE = "stop_node"
    CONFIGURE_DEVICE = "configure_device"
    MODIFY_NODE = "modify_node"


class ChangeStatus(Enum):
    """Status of a staged change"""
    PENDING = "pending"
    VALIDATED = "validated"
    APPLIED = "applied"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class StagedChange:
    """Represents a single staged change"""
    change_type: ChangeType
    params: Dict[str, Any]
    status: ChangeStatus = ChangeStatus.PENDING
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    order: int = 0  # Execution order
    
    # Preview metadata
    preview_data: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "type": self.change_type.value,
            "params": self.params,
            "status": self.status.value,
            "preview": self.preview_data,
            "error": self.error
        }


class StagedExecutor(QtCore.QObject):
    """
    Collects and validates topology changes before applying them.
    
    Workflow:
    1. AI proposes changes via stage_* methods
    2. Changes are collected and validated
    3. Preview is shown to user
    4. User confirms or cancels
    5. If confirmed, changes are applied in order
    
    Signals:
        changes_staged: Emitted when new changes are staged
        preview_ready: Emitted when all changes are ready for preview
        change_applied: Emitted when a single change is applied
        all_applied: Emitted when all changes are applied
        changes_cancelled: Emitted when changes are cancelled
        validation_error: Emitted when validation fails
    """
    
    changes_staged = QtCore.Signal(list)  # List of StagedChange
    preview_ready = QtCore.Signal(dict)  # Preview data
    change_applied = QtCore.Signal(dict)  # Applied change info
    all_applied = QtCore.Signal(list)  # All results
    changes_cancelled = QtCore.Signal()
    validation_error = QtCore.Signal(str)  # Error message
    
    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        
        self._main_window = main_window
        self._staged_changes: List[StagedChange] = []
        self._is_preview_mode = False
        self._executor = None  # Reference to actual ToolExecutor
        self._change_counter = 0
    
    def set_executor(self, executor):
        """Set the actual executor for applying changes"""
        self._executor = executor
    
    def is_preview_mode(self) -> bool:
        """Check if we're in preview mode"""
        return self._is_preview_mode
    
    def has_staged_changes(self) -> bool:
        """Check if there are staged changes"""
        return len(self._staged_changes) > 0
    
    def get_staged_changes(self) -> List[StagedChange]:
        """Get all staged changes"""
        return self._staged_changes.copy()
    
    def clear_staged(self):
        """Clear all staged changes"""
        self._staged_changes = []
        self._change_counter = 0
        self._is_preview_mode = False
    
    # ========== Staging Methods ==========
    
    def stage_create_node(self, params: Dict[str, Any]) -> StagedChange:
        """
        Stage a node creation.
        
        :param params: Node creation parameters (name, template_name, x, y)
        :return: The staged change
        """
        # Validate parameters
        if not params.get("name"):
            raise ValueError("Node name is required")
        if not params.get("template_name"):
            raise ValueError("Template name is required")
        
        # Generate preview data
        preview_data = {
            "name": params.get("name"),
            "template": params.get("template_name"),
            "x": params.get("x", 0),
            "y": params.get("y", 0),
            "is_new": True
        }
        
        change = StagedChange(
            change_type=ChangeType.CREATE_NODE,
            params=params,
            status=ChangeStatus.VALIDATED,
            order=self._change_counter,
            preview_data=preview_data
        )
        
        self._staged_changes.append(change)
        self._change_counter += 1
        self._is_preview_mode = True
        
        log.info(f"Staged node creation: {params.get('name')}")
        return change
    
    def stage_delete_node(self, params: Dict[str, Any]) -> StagedChange:
        """
        Stage a node deletion.
        
        :param params: Node deletion parameters (name or node_id)
        :return: The staged change
        """
        if not params.get("name") and not params.get("node_id"):
            raise ValueError("Node name or ID is required")
        
        preview_data = {
            "name": params.get("name"),
            "is_deletion": True
        }
        
        change = StagedChange(
            change_type=ChangeType.DELETE_NODE,
            params=params,
            status=ChangeStatus.VALIDATED,
            order=self._change_counter,
            preview_data=preview_data
        )
        
        self._staged_changes.append(change)
        self._change_counter += 1
        self._is_preview_mode = True
        
        log.info(f"Staged node deletion: {params.get('name')}")
        return change
    
    def stage_create_link(self, params: Dict[str, Any]) -> StagedChange:
        """
        Stage a link creation.
        
        :param params: Link creation parameters 
                       (source_node, source_port, dest_node, dest_port)
        :return: The staged change
        """
        required = ["source_node", "dest_node"]
        for req in required:
            if not params.get(req):
                raise ValueError(f"{req} is required")
        
        preview_data = {
            "source": params.get("source_node"),
            "source_port": params.get("source_port", "auto"),
            "dest": params.get("dest_node"),
            "dest_port": params.get("dest_port", "auto"),
            "is_new": True
        }
        
        change = StagedChange(
            change_type=ChangeType.CREATE_LINK,
            params=params,
            status=ChangeStatus.VALIDATED,
            order=self._change_counter,
            preview_data=preview_data
        )
        
        self._staged_changes.append(change)
        self._change_counter += 1
        self._is_preview_mode = True
        
        log.info(f"Staged link creation: {params.get('source_node')} → {params.get('dest_node')}")
        return change
    
    def stage_delete_link(self, params: Dict[str, Any]) -> StagedChange:
        """
        Stage a link deletion.
        
        :param params: Link deletion parameters
        :return: The staged change
        """
        preview_data = {
            "source": params.get("source_node"),
            "dest": params.get("dest_node"),
            "is_deletion": True
        }
        
        change = StagedChange(
            change_type=ChangeType.DELETE_LINK,
            params=params,
            status=ChangeStatus.VALIDATED,
            order=self._change_counter,
            preview_data=preview_data
        )
        
        self._staged_changes.append(change)
        self._change_counter += 1
        self._is_preview_mode = True
        
        return change
    
    def stage_start_node(self, params: Dict[str, Any]) -> StagedChange:
        """Stage starting a node"""
        preview_data = {
            "name": params.get("name"),
            "action": "start"
        }
        
        change = StagedChange(
            change_type=ChangeType.START_NODE,
            params=params,
            status=ChangeStatus.VALIDATED,
            order=self._change_counter,
            preview_data=preview_data
        )
        
        self._staged_changes.append(change)
        self._change_counter += 1
        self._is_preview_mode = True
        
        return change
    
    def stage_stop_node(self, params: Dict[str, Any]) -> StagedChange:
        """Stage stopping a node"""
        preview_data = {
            "name": params.get("name"),
            "action": "stop"
        }
        
        change = StagedChange(
            change_type=ChangeType.STOP_NODE,
            params=params,
            status=ChangeStatus.VALIDATED,
            order=self._change_counter,
            preview_data=preview_data
        )
        
        self._staged_changes.append(change)
        self._change_counter += 1
        self._is_preview_mode = True
        
        return change
    
    # ========== Preview Generation ==========
    
    def get_preview_data(self) -> Dict[str, Any]:
        """
        Generate preview data for the UI.
        
        :return: Dictionary with nodes, links, and summary for preview
        """
        preview = {
            "nodes": {
                "additions": [],
                "deletions": [],
                "modifications": []
            },
            "links": {
                "additions": [],
                "deletions": []
            },
            "summary": {
                "total_changes": len(self._staged_changes),
                "node_additions": 0,
                "node_deletions": 0,
                "link_additions": 0,
                "link_deletions": 0
            }
        }
        
        for change in self._staged_changes:
            if change.change_type == ChangeType.CREATE_NODE:
                preview["nodes"]["additions"].append(change.preview_data)
                preview["summary"]["node_additions"] += 1
                
            elif change.change_type == ChangeType.DELETE_NODE:
                preview["nodes"]["deletions"].append(change.preview_data)
                preview["summary"]["node_deletions"] += 1
                
            elif change.change_type == ChangeType.CREATE_LINK:
                preview["links"]["additions"].append(change.preview_data)
                preview["summary"]["link_additions"] += 1
                
            elif change.change_type == ChangeType.DELETE_LINK:
                preview["links"]["deletions"].append(change.preview_data)
                preview["summary"]["link_deletions"] += 1
                
            elif change.change_type in (ChangeType.START_NODE, ChangeType.STOP_NODE):
                preview["nodes"]["modifications"].append(change.preview_data)
        
        return preview
    
    def finalize_staging(self):
        """
        Finalize staging and emit preview_ready signal.
        Call this when all changes have been collected.
        """
        if not self._staged_changes:
            return
        
        preview = self.get_preview_data()
        self.changes_staged.emit([c.to_dict() for c in self._staged_changes])
        self.preview_ready.emit(preview)
    
    # ========== Apply/Cancel ==========
    
    def apply_all(self) -> List[Dict[str, Any]]:
        """
        Apply all staged changes in order.
        
        :return: List of results for each change
        """
        if not self._executor:
            log.error("No executor set - cannot apply changes")
            return []
        
        results = []
        
        # Sort by order
        sorted_changes = sorted(self._staged_changes, key=lambda c: c.order)
        
        for change in sorted_changes:
            try:
                result = self._apply_single_change(change)
                change.status = ChangeStatus.APPLIED
                change.result = result
                results.append({
                    "type": change.change_type.value,
                    "params": change.params,
                    "result": result,
                    "success": True
                })
                
                self.change_applied.emit({
                    "type": change.change_type.value,
                    "result": result
                })
                
            except Exception as e:
                change.status = ChangeStatus.FAILED
                change.error = str(e)
                results.append({
                    "type": change.change_type.value,
                    "params": change.params,
                    "error": str(e),
                    "success": False
                })
                log.error(f"Failed to apply change: {e}")
        
        self._is_preview_mode = False
        self.all_applied.emit(results)
        
        # Clear staged changes after applying
        self.clear_staged()
        
        return results
    
    def _apply_single_change(self, change: StagedChange) -> Dict[str, Any]:
        """Apply a single change using the executor"""
        tool_map = {
            ChangeType.CREATE_NODE: "create_node",
            ChangeType.DELETE_NODE: "delete_node",
            ChangeType.CREATE_LINK: "create_link",
            ChangeType.DELETE_LINK: "delete_link",
            ChangeType.START_NODE: "start_node",
            ChangeType.STOP_NODE: "stop_node",
        }
        
        tool_name = tool_map.get(change.change_type)
        if not tool_name:
            raise ValueError(f"Unknown change type: {change.change_type}")
        
        return self._executor.execute(tool_name, change.params)
    
    def cancel_all(self):
        """Cancel all staged changes"""
        for change in self._staged_changes:
            change.status = ChangeStatus.CANCELLED
        
        self.clear_staged()
        self.changes_cancelled.emit()
        
        log.info("All staged changes cancelled")
    
    # ========== Utility Methods ==========
    
    def get_change_summary(self) -> str:
        """Get a human-readable summary of staged changes"""
        if not self._staged_changes:
            return "No changes staged."
        
        lines = [f"Staged {len(self._staged_changes)} change(s):"]
        
        for i, change in enumerate(self._staged_changes, 1):
            if change.change_type == ChangeType.CREATE_NODE:
                lines.append(f"  {i}. Create node '{change.params.get('name')}'")
            elif change.change_type == ChangeType.DELETE_NODE:
                lines.append(f"  {i}. Delete node '{change.params.get('name')}'")
            elif change.change_type == ChangeType.CREATE_LINK:
                lines.append(
                    f"  {i}. Create link {change.params.get('source_node')} → "
                    f"{change.params.get('dest_node')}"
                )
            elif change.change_type == ChangeType.DELETE_LINK:
                lines.append(f"  {i}. Delete link")
            elif change.change_type == ChangeType.START_NODE:
                lines.append(f"  {i}. Start node '{change.params.get('name')}'")
            elif change.change_type == ChangeType.STOP_NODE:
                lines.append(f"  {i}. Stop node '{change.params.get('name')}'")
        
        return "\n".join(lines)
