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
Approval Manager for AI command execution.

Manages the approval workflow for console commands:
- Queue pending tool calls for approval
- Track user preferences (allow/block per device/command type)
- Handle batch approvals
- Auto-execute mode toggle
"""

import logging
from typing import Optional, Dict, List, Any, Set
from enum import Enum
from dataclasses import dataclass, field

from ..qt import QtCore

log = logging.getLogger(__name__)


class ApprovalMode(Enum):
    """Approval mode settings"""
    AUTO = "auto"           # Auto-execute (default), no approval needed
    ALWAYS = "always"       # Always require approval
    DANGEROUS = "dangerous" # Only require approval for dangerous commands


class ApprovalDecision(Enum):
    """User's decision for a command"""
    PENDING = "pending"
    ACCEPTED = "accepted"
    SKIPPED = "skipped"
    BLOCKED = "blocked"


@dataclass
class PendingApproval:
    """A command pending user approval"""
    tool_id: str
    tool_name: str
    device_name: str
    device_os: str
    commands: List[str]
    params: Dict[str, Any]
    decision: ApprovalDecision = ApprovalDecision.PENDING
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for UI"""
        return {
            "tool_id": self.tool_id,
            "tool_name": self.tool_name,
            "device": self.device_name,
            "device_os": self.device_os,
            "commands": self.commands,
            "params": self.params,
            "decision": self.decision.value
        }


# Console tools that require approval
CONSOLE_TOOLS = {
    "run_command",
    "run_show_command",
    "configure_device",
    "save_config",
    "get_running_config",
}

# Dangerous command patterns (always require approval when mode is "dangerous")
DANGEROUS_PATTERNS = [
    "reload",
    "reboot",
    "shutdown",
    "erase",
    "delete",
    "format",
    "write erase",
    "clear",
    "no ",  # Negation commands
    "rm ",
    "rm -rf",
]


class ApprovalManager(QtCore.QObject):
    """
    Manages command approval workflow.
    
    Signals:
        approval_requested: Request approval for a command (PendingApproval dict)
        approval_completed: Approval decision made (tool_id, decision)
        approval_mode_changed: Mode changed (new mode)
    """
    
    # Signals
    approval_requested = QtCore.Signal(dict)      # PendingApproval as dict
    approval_completed = QtCore.Signal(str, str)  # tool_id, decision
    approval_mode_changed = QtCore.Signal(str)    # new mode
    
    def __init__(self, parent=None):
        """Initialize the approval manager"""
        super().__init__(parent)
        
        # Current mode (auto-execute by default)
        self._mode = ApprovalMode.AUTO
        
        # Pending approvals queue
        self._pending: Dict[str, PendingApproval] = {}
        
        # User preferences
        self._allowed_devices: Set[str] = set()      # Auto-approve for these devices
        self._blocked_devices: Set[str] = set()      # Block all for these devices
        self._blocked_tool_types: Set[str] = set()   # Block these tool types
        self._blocked_once: Set[str] = set()         # Block IDs (one-time)
        
        # Callbacks for async approval
        self._callbacks: Dict[str, QtCore.QObject] = {}
        
        log.info(f"ApprovalManager initialized (mode: {self._mode.value})")
    
    # ========== Mode Management ==========
    
    def get_mode(self) -> ApprovalMode:
        """Get current approval mode"""
        return self._mode
    
    def set_mode(self, mode: ApprovalMode):
        """Set approval mode"""
        if mode != self._mode:
            self._mode = mode
            self.approval_mode_changed.emit(mode.value)
            log.info(f"Approval mode changed to: {mode.value}")
    
    def set_auto_mode(self, enabled: bool):
        """Enable/disable auto-execute mode"""
        self.set_mode(ApprovalMode.AUTO if enabled else ApprovalMode.ALWAYS)
    
    def is_auto_mode(self) -> bool:
        """Check if auto-execute mode is enabled"""
        return self._mode == ApprovalMode.AUTO
    
    # ========== Approval Logic ==========
    
    def requires_approval(self, tool_name: str, params: Dict[str, Any]) -> bool:
        """
        Check if a tool call requires user approval.
        
        :param tool_name: Name of the tool
        :param params: Tool parameters
        :return: True if approval is required
        """
        # Auto mode - no approval needed
        if self._mode == ApprovalMode.AUTO:
            return False
        
        # Not a console tool - no approval needed
        if tool_name not in CONSOLE_TOOLS:
            return False
        
        # Get device name
        device_name = params.get("node_name", "")
        
        # Check if device is auto-allowed
        if device_name in self._allowed_devices:
            return False
        
        # Check if device is blocked
        if device_name in self._blocked_devices:
            return True  # Will be auto-blocked
        
        # Check if tool type is blocked
        if tool_name in self._blocked_tool_types:
            return True  # Will be auto-blocked
        
        # Always mode - always require approval for console tools
        if self._mode == ApprovalMode.ALWAYS:
            return True
        
        # Dangerous mode - check for dangerous patterns
        if self._mode == ApprovalMode.DANGEROUS:
            command = params.get("command", "")
            commands = params.get("commands", [])
            
            all_commands = [command] + (commands if isinstance(commands, list) else [])
            
            for cmd in all_commands:
                for pattern in DANGEROUS_PATTERNS:
                    if pattern.lower() in cmd.lower():
                        return True
        
        return False
    
    def should_auto_block(self, tool_name: str, params: Dict[str, Any]) -> bool:
        """
        Check if a tool call should be auto-blocked.
        
        :param tool_name: Name of the tool
        :param params: Tool parameters
        :return: True if should be blocked without asking
        """
        device_name = params.get("node_name", "")
        
        # Check if device is blocked
        if device_name in self._blocked_devices:
            return True
        
        # Check if tool type is blocked
        if tool_name in self._blocked_tool_types:
            return True
        
        return False
    
    # ========== Queue Management ==========
    
    def queue_for_approval(self, tool_id: str, tool_name: str, params: Dict[str, Any],
                          device_os: str = "Unknown") -> PendingApproval:
        """
        Queue a tool call for user approval.
        
        :param tool_id: Unique tool call ID
        :param tool_name: Name of the tool
        :param params: Tool parameters
        :param device_os: Detected device OS
        :return: PendingApproval object
        """
        device_name = params.get("node_name", "Unknown")
        
        # Extract commands
        if tool_name == "run_command":
            commands = [params.get("command", "")]
        elif tool_name == "run_show_command":
            commands = [params.get("command", "")]
        elif tool_name == "configure_device":
            commands = params.get("commands", [])
        else:
            commands = [f"{tool_name}()"]
        
        pending = PendingApproval(
            tool_id=tool_id,
            tool_name=tool_name,
            device_name=device_name,
            device_os=device_os,
            commands=commands,
            params=params
        )
        
        self._pending[tool_id] = pending
        
        log.info(f"Queued for approval: {tool_name} on {device_name} (id: {tool_id})")
        
        # Emit signal for UI
        self.approval_requested.emit(pending.to_dict())
        
        return pending
    
    def get_pending(self, tool_id: str) -> Optional[PendingApproval]:
        """Get a pending approval by ID"""
        return self._pending.get(tool_id)
    
    def get_all_pending(self) -> List[PendingApproval]:
        """Get all pending approvals"""
        return [p for p in self._pending.values() if p.decision == ApprovalDecision.PENDING]
    
    def get_pending_count(self) -> int:
        """Get count of pending approvals"""
        return len([p for p in self._pending.values() if p.decision == ApprovalDecision.PENDING])
    
    # ========== User Decisions ==========
    
    def approve(self, tool_id: str) -> bool:
        """
        Approve a pending command.
        
        :param tool_id: Tool call ID
        :return: True if found and approved
        """
        pending = self._pending.get(tool_id)
        if not pending:
            log.warning(f"Approval not found: {tool_id}")
            return False
        
        pending.decision = ApprovalDecision.ACCEPTED
        self.approval_completed.emit(tool_id, "accepted")
        log.info(f"Approved: {pending.tool_name} on {pending.device_name}")
        
        return True
    
    def skip(self, tool_id: str) -> bool:
        """
        Skip a pending command.
        
        :param tool_id: Tool call ID
        :return: True if found and skipped
        """
        pending = self._pending.get(tool_id)
        if not pending:
            log.warning(f"Approval not found: {tool_id}")
            return False
        
        pending.decision = ApprovalDecision.SKIPPED
        self.approval_completed.emit(tool_id, "skipped")
        log.info(f"Skipped: {pending.tool_name} on {pending.device_name}")
        
        return True
    
    def block(self, tool_id: str, scope: str = "once") -> bool:
        """
        Block a pending command.
        
        :param tool_id: Tool call ID
        :param scope: Block scope - "once", "device", "type"
        :return: True if found and blocked
        """
        pending = self._pending.get(tool_id)
        if not pending:
            log.warning(f"Approval not found: {tool_id}")
            return False
        
        pending.decision = ApprovalDecision.BLOCKED
        
        # Apply blocking based on scope
        if scope == "device":
            self._blocked_devices.add(pending.device_name)
            log.info(f"Blocked device: {pending.device_name}")
        elif scope == "type":
            self._blocked_tool_types.add(pending.tool_name)
            log.info(f"Blocked tool type: {pending.tool_name}")
        else:
            self._blocked_once.add(tool_id)
        
        self.approval_completed.emit(tool_id, "blocked")
        log.info(f"Blocked: {pending.tool_name} on {pending.device_name} (scope: {scope})")
        
        return True
    
    def allow_device(self, tool_id: str, device_name: str) -> bool:
        """
        Allow all commands for a device and approve the current command.
        
        :param tool_id: Current tool call ID
        :param device_name: Device to allow
        :return: True if successful
        """
        # Add to allowed devices
        self._allowed_devices.add(device_name)
        
        # Remove from blocked if present
        self._blocked_devices.discard(device_name)
        
        log.info(f"Allowed device: {device_name}")
        
        # Approve the current command
        return self.approve(tool_id)
    
    # ========== Batch Operations ==========
    
    def approve_all(self) -> int:
        """
        Approve all pending commands.
        
        :return: Number of commands approved
        """
        count = 0
        for tool_id, pending in list(self._pending.items()):
            if pending.decision == ApprovalDecision.PENDING:
                self.approve(tool_id)
                count += 1
        return count
    
    def skip_all(self) -> int:
        """
        Skip all pending commands.
        
        :return: Number of commands skipped
        """
        count = 0
        for tool_id, pending in list(self._pending.items()):
            if pending.decision == ApprovalDecision.PENDING:
                self.skip(tool_id)
                count += 1
        return count
    
    # ========== Cleanup ==========
    
    def clear_pending(self):
        """Clear all pending approvals"""
        self._pending.clear()
        log.info("Cleared all pending approvals")
    
    def clear_preferences(self):
        """Clear user preferences (allowed/blocked lists)"""
        self._allowed_devices.clear()
        self._blocked_devices.clear()
        self._blocked_tool_types.clear()
        self._blocked_once.clear()
        log.info("Cleared approval preferences")
    
    def remove_pending(self, tool_id: str):
        """Remove a pending approval after processing"""
        if tool_id in self._pending:
            del self._pending[tool_id]
    
    # ========== Status ==========
    
    def get_status(self) -> Dict[str, Any]:
        """Get current approval manager status"""
        return {
            "mode": self._mode.value,
            "pending_count": self.get_pending_count(),
            "allowed_devices": list(self._allowed_devices),
            "blocked_devices": list(self._blocked_devices),
            "blocked_tool_types": list(self._blocked_tool_types)
        }


# Singleton instance
_approval_manager_instance: Optional[ApprovalManager] = None


def get_approval_manager() -> ApprovalManager:
    """Get singleton ApprovalManager instance"""
    global _approval_manager_instance
    if _approval_manager_instance is None:
        _approval_manager_instance = ApprovalManager()
    return _approval_manager_instance
