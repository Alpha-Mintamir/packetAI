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
Console manager for device configuration via WebSocket/Telnet

This module provides programmatic console access to network devices in GNS3,
enabling AI-driven configuration and command execution.
"""

import asyncio
import logging
import re
import time
import socket
try:
    import telnetlib
except ModuleNotFoundError:
    from . import telnet_compat as telnetlib
from typing import Optional, Dict, List, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum

from ..qt import QtCore

from .vendor_detection import (
    VendorOS, VendorDetector, CommandTranslator,
    get_vendor_detector, get_command_translator, VendorProfile
)

log = logging.getLogger(__name__)


class ConnectionState(Enum):
    """Connection state for console sessions"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    AUTHENTICATING = "authenticating"
    READY = "ready"
    BUSY = "busy"
    ERROR = "error"


@dataclass
class ConsoleSession:
    """Represents an active console session to a device"""
    node_id: str
    node_name: str
    host: str
    port: int
    os_type: VendorOS = VendorOS.UNKNOWN
    state: ConnectionState = ConnectionState.DISCONNECTED
    current_mode: str = ""
    connection: Any = None  # Telnet connection
    last_prompt: str = ""
    output_buffer: str = ""
    command_history: List[Dict[str, Any]] = field(default_factory=list)
    error_message: str = ""
    connected_at: float = 0.0


@dataclass
class CommandResult:
    """Result of executing a command"""
    success: bool
    command: str
    output: str
    error: Optional[str] = None
    execution_time_ms: float = 0.0
    detected_os: Optional[VendorOS] = None
    mode_after: str = ""


class ConsoleManager(QtCore.QObject):
    """
    Manages console connections to network devices for AI-driven configuration
    
    Features:
    - Telnet connection management
    - Automatic vendor/OS detection
    - Prompt detection and mode tracking
    - Command execution with output capture
    - Multi-device support with connection pooling
    """
    
    # Signals for UI updates
    connection_state_changed = QtCore.Signal(str, str)  # (node_id, state)
    command_executed = QtCore.Signal(str, dict)  # (node_id, result_dict)
    output_received = QtCore.Signal(str, str)  # (node_id, output)
    os_detected = QtCore.Signal(str, str)  # (node_id, os_type)
    error_occurred = QtCore.Signal(str, str)  # (node_id, error)
    
    # Default timeouts
    CONNECT_TIMEOUT = 10.0
    READ_TIMEOUT = 5.0
    COMMAND_TIMEOUT = 30.0
    PROMPT_TIMEOUT = 2.0
    
    # Common prompt patterns for initial detection
    PROMPT_PATTERNS = [
        # Cisco IOS
        rb'[\w\-]+[>#]\s*$',
        rb'[\w\-]+\(config[\w\-]*\)#\s*$',
        # Juniper
        rb'[\w@\-]+[>#]\s*$',
        rb'\[edit[\w\s\-/]*\]\s*$',
        # Linux
        rb'[\w@\-\.]+:[\~\/\w]+[#\$]\s*$',
        rb'^[#\$]\s*$',
        # VPCS
        rb'[\w\-]+>\s*$',
        rb'PC\d+>\s*$',
        # MikroTik
        rb'\[[\w@\-\.]+\][\s/>]*$',
        # Generic
        rb'[\w\-\.]+[#>\$]\s*$',
    ]
    
    def __init__(self, controller=None):
        """
        Initialize console manager
        
        :param controller: GNS3 Controller instance (optional)
        """
        super().__init__()
        self._controller = controller
        self._sessions: Dict[str, ConsoleSession] = {}
        self._detector = get_vendor_detector()
        self._translator = get_command_translator()
        log.info("ConsoleManager initialized")
    
    def set_controller(self, controller):
        """Set the GNS3 controller"""
        self._controller = controller
    
    def get_session(self, node_id: str) -> Optional[ConsoleSession]:
        """Get session for a node"""
        return self._sessions.get(node_id)
    
    def is_connected(self, node_id: str) -> bool:
        """Check if node has an active console connection"""
        session = self._sessions.get(node_id)
        return session is not None and session.state in (
            ConnectionState.CONNECTED,
            ConnectionState.READY,
            ConnectionState.BUSY
        )
    
    def connect_to_console(self, node, timeout: float = None) -> Tuple[bool, str]:
        """
        Connect to a device console via Telnet
        
        :param node: GNS3 Node object
        :param timeout: Connection timeout in seconds
        :return: Tuple of (success, message)
        """
        timeout = timeout or self.CONNECT_TIMEOUT
        
        node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
        node_name = node.name() if hasattr(node, 'name') else str(node)
        
        log.info(f"connect_to_console: Attempting to connect to {node_name} (id={node_id})")
        
        # Check if already connected
        if self.is_connected(node_id):
            log.info(f"connect_to_console: Already connected to {node_name}")
            return True, f"Already connected to {node_name}"
        
        # Get console info from node
        console_host = None
        console_port = None
        console_type = None
        
        if hasattr(node, 'consoleHost'):
            console_host = node.consoleHost()
        if hasattr(node, 'console'):
            console_port = node.console()
        if hasattr(node, 'consoleType'):
            console_type = node.consoleType()
        
        log.info(f"connect_to_console: {node_name} console info - host={console_host}, port={console_port}, type={console_type}")
        
        # Check console type - we only support telnet
        if console_type and console_type not in ('telnet', None):
            log.warning(f"connect_to_console: Unsupported console type '{console_type}' for {node_name}")
            return False, f"Console type '{console_type}' is not supported. Only telnet is supported."
        
        # Fallback to compute node info
        if not console_host or console_host in ('0.0.0.0', '::'):
            if hasattr(node, 'compute') and node.compute():
                console_host = node.compute().host()
                log.info(f"connect_to_console: Using compute host: {console_host}")
            else:
                console_host = '127.0.0.1'
                log.info(f"connect_to_console: Falling back to localhost")
        
        if not console_port:
            return False, f"No console port available for {node_name}"
        
        log.info(f"Connecting to {node_name} console at {console_host}:{console_port}")
        
        # Create session
        session = ConsoleSession(
            node_id=node_id,
            node_name=node_name,
            host=console_host,
            port=console_port
        )
        
        # Detect OS from template
        if hasattr(node, 'node_type'):
            node_type = node.node_type()
            os_type = self._detector.detect_from_template(node_name, node_type)
            if os_type != VendorOS.UNKNOWN:
                session.os_type = os_type
                self._detector.cache_detection(node_id, os_type)
                log.info(f"Pre-detected OS for {node_name}: {os_type.value}")
        
        # Update state
        session.state = ConnectionState.CONNECTING
        self._sessions[node_id] = session
        self.connection_state_changed.emit(node_id, session.state.value)
        
        try:
            # Connect via telnet
            tn = telnetlib.Telnet()
            tn.open(console_host, console_port, timeout=timeout)
            session.connection = tn
            session.state = ConnectionState.CONNECTED
            session.connected_at = time.time()
            
            log.info(f"Connected to {node_name} console")
            self.connection_state_changed.emit(node_id, session.state.value)
            
            # Wait for and detect initial prompt
            success, prompt = self._wait_for_prompt(session, timeout=self.PROMPT_TIMEOUT)
            if success:
                session.last_prompt = prompt
                session.state = ConnectionState.READY
                
                # Detect OS from prompt if not already detected
                if session.os_type == VendorOS.UNKNOWN:
                    detection = self._detector.detect_from_prompt(prompt)
                    if detection:
                        session.os_type, session.current_mode = detection
                        self._detector.cache_detection(node_id, session.os_type)
                        self.os_detected.emit(node_id, session.os_type.value)
                        log.info(f"Detected {session.os_type.value} from prompt: {prompt}")
                
                self.connection_state_changed.emit(node_id, session.state.value)
                return True, f"Connected to {node_name}"
            else:
                # Still connected, just no prompt detected yet
                session.state = ConnectionState.READY
                self.connection_state_changed.emit(node_id, session.state.value)
                return True, f"Connected to {node_name} (prompt not detected)"
        
        except socket.timeout:
            error = f"Connection timeout to {node_name}"
            log.error(error)
            session.state = ConnectionState.ERROR
            session.error_message = error
            self.error_occurred.emit(node_id, error)
            return False, error
        
        except ConnectionRefusedError:
            error = f"Connection refused to {node_name} - is the node started?"
            log.error(error)
            session.state = ConnectionState.ERROR
            session.error_message = error
            self.error_occurred.emit(node_id, error)
            return False, error
        
        except Exception as e:
            error = f"Failed to connect to {node_name}: {str(e)}"
            log.error(error)
            session.state = ConnectionState.ERROR
            session.error_message = error
            self.error_occurred.emit(node_id, error)
            return False, error
    
    def send_command(self, node_id: str, command: str, 
                     timeout: float = None, wait_for_prompt: bool = True) -> CommandResult:
        """
        Send a command to a device console
        
        :param node_id: Node UUID
        :param command: Command to send
        :param timeout: Timeout for command execution
        :param wait_for_prompt: Whether to wait for prompt after command
        :return: CommandResult with output
        """
        timeout = timeout or self.COMMAND_TIMEOUT
        start_time = time.time()
        
        session = self._sessions.get(node_id)
        if not session:
            return CommandResult(
                success=False,
                command=command,
                output="",
                error="No active console session"
            )
        
        if session.state == ConnectionState.BUSY:
            return CommandResult(
                success=False,
                command=command,
                output="",
                error="Console is busy with another command"
            )
        
        if not session.connection:
            return CommandResult(
                success=False,
                command=command,
                output="",
                error="Console connection lost"
            )
        
        log.info(f"Sending command to {session.node_name}: {command}")
        
        # Mark as busy
        session.state = ConnectionState.BUSY
        self.connection_state_changed.emit(node_id, session.state.value)
        
        try:
            tn = session.connection
            
            # Clear any pending output
            try:
                tn.read_very_eager()
            except Exception:
                pass
            
            # Send command with newline
            cmd_bytes = (command + "\n").encode('utf-8')
            tn.write(cmd_bytes)
            
            # Wait for output
            output = ""
            if wait_for_prompt:
                success, captured = self._wait_for_prompt(session, timeout=timeout)
                output = captured
            else:
                # Just read for a short time
                time.sleep(0.5)
                try:
                    output = tn.read_very_eager().decode('utf-8', errors='replace')
                except Exception:
                    pass
            
            # Clean output (remove echoed command if present)
            if output.startswith(command):
                output = output[len(command):].lstrip('\r\n')
            
            # Check for errors
            error = None
            if session.os_type != VendorOS.UNKNOWN:
                error = self._translator.check_for_errors(session.os_type, output)
            
            exec_time = (time.time() - start_time) * 1000
            
            # Store in history
            result_dict = {
                "command": command,
                "output": output,
                "error": error,
                "timestamp": time.time(),
                "execution_time_ms": exec_time
            }
            session.command_history.append(result_dict)
            
            # Emit signals
            self.output_received.emit(node_id, output)
            self.command_executed.emit(node_id, result_dict)
            
            # Reset state
            session.state = ConnectionState.READY
            self.connection_state_changed.emit(node_id, session.state.value)
            
            return CommandResult(
                success=error is None,
                command=command,
                output=output,
                error=error,
                execution_time_ms=exec_time,
                detected_os=session.os_type
            )
        
        except socket.timeout:
            session.state = ConnectionState.READY
            self.connection_state_changed.emit(node_id, session.state.value)
            return CommandResult(
                success=False,
                command=command,
                output="",
                error="Command timeout"
            )
        
        except Exception as e:
            error_msg = str(e)
            log.error(f"Command execution failed: {error_msg}")
            session.state = ConnectionState.ERROR
            session.error_message = error_msg
            self.error_occurred.emit(node_id, error_msg)
            return CommandResult(
                success=False,
                command=command,
                output="",
                error=error_msg
            )
    
    def send_commands(self, node_id: str, commands: List[str],
                      wait_time: float = 0.5) -> Dict[str, Any]:
        """
        Send multiple commands to a device
        
        :param node_id: Node UUID
        :param commands: List of commands to send
        :param wait_time: Time to wait between commands
        :return: Dict with results
        """
        session = self._sessions.get(node_id)
        if not session:
            return {
                "success": False,
                "error": "No active console session",
                "results": []
            }
        
        results = []
        all_output = []
        success = True
        
        for cmd in commands:
            result = self.send_command(node_id, cmd, wait_for_prompt=True)
            results.append({
                "command": cmd,
                "output": result.output,
                "success": result.success,
                "error": result.error
            })
            all_output.append(result.output)
            
            if not result.success:
                success = False
                # Continue anyway - some errors are non-fatal
            
            # Wait between commands
            if wait_time > 0 and cmd != commands[-1]:
                time.sleep(wait_time)
        
        return {
            "success": success,
            "node_name": session.node_name,
            "os_type": session.os_type.value,
            "results": results,
            "combined_output": "\n".join(all_output),
            "command_count": len(commands)
        }
    
    def run_show_command(self, node_id: str, command: str, 
                         timeout: float = None) -> Dict[str, Any]:
        """
        Run a show command and capture output
        
        :param node_id: Node UUID
        :param command: Show command to run
        :param timeout: Timeout in seconds
        :return: Dict with output
        """
        session = self._sessions.get(node_id)
        if not session:
            return {"success": False, "error": "No active console session"}
        
        # Disable paging first if we know the OS
        profile = self._detector.get_profile(session.os_type)
        if profile and profile.disable_paging:
            self.send_command(node_id, profile.disable_paging, wait_for_prompt=True)
        
        # Run the show command
        result = self.send_command(node_id, command, timeout=timeout)
        
        return {
            "success": result.success,
            "command": command,
            "output": result.output,
            "error": result.error,
            "os_type": session.os_type.value,
            "execution_time_ms": result.execution_time_ms
        }
    
    def configure_device(self, node_id: str, config_commands: List[str],
                         save_config: bool = False) -> Dict[str, Any]:
        """
        Configure a device with a list of commands
        
        Automatically handles entering/exiting config mode based on OS
        
        :param node_id: Node UUID
        :param config_commands: List of configuration commands
        :param save_config: Whether to save config after applying
        :return: Dict with results
        """
        session = self._sessions.get(node_id)
        if not session:
            return {"success": False, "error": "No active console session"}
        
        # Get OS-specific command wrappers
        os_type = session.os_type
        all_commands = self._translator.get_config_commands(os_type, config_commands)
        
        # Add save command if requested
        if save_config:
            save_cmd = self._translator.translate_save_config(os_type)
            if save_cmd:
                all_commands.append(save_cmd)
        
        # Execute all commands
        result = self.send_commands(node_id, all_commands)
        
        result["config_commands"] = config_commands
        result["save_requested"] = save_config
        
        return result
    
    def detect_os(self, node_id: str) -> Dict[str, Any]:
        """
        Detect the OS of a connected device
        
        :param node_id: Node UUID
        :return: Dict with detection results
        """
        session = self._sessions.get(node_id)
        if not session:
            return {"success": False, "error": "No active console session"}
        
        # If already detected, return cached
        if session.os_type != VendorOS.UNKNOWN:
            profile = self._detector.get_profile(session.os_type)
            return {
                "success": True,
                "os_type": session.os_type.value,
                "os_name": profile.name if profile else session.os_type.value,
                "description": profile.description if profile else "",
                "source": "cached"
            }
        
        # Try to detect from show version
        detection_commands = [
            ("show version", VendorOS.CISCO_IOS),
            ("uname -a", VendorOS.LINUX_GENERIC),
            ("show", VendorOS.VPCS),
        ]
        
        for cmd, hint in detection_commands:
            result = self.send_command(node_id, cmd, timeout=5.0)
            if result.success and result.output:
                detected = self._detector.detect_from_version_output(result.output)
                if detected != VendorOS.UNKNOWN:
                    session.os_type = detected
                    self._detector.cache_detection(node_id, detected)
                    self.os_detected.emit(node_id, detected.value)
                    
                    profile = self._detector.get_profile(detected)
                    return {
                        "success": True,
                        "os_type": detected.value,
                        "os_name": profile.name if profile else detected.value,
                        "description": profile.description if profile else "",
                        "version_output": result.output[:500],
                        "source": "detected"
                    }
        
        return {
            "success": False,
            "os_type": VendorOS.UNKNOWN.value,
            "error": "Could not detect device OS"
        }
    
    def disconnect(self, node_id: str) -> bool:
        """
        Close console connection to a device
        
        :param node_id: Node UUID
        :return: True if disconnected successfully
        """
        session = self._sessions.get(node_id)
        if not session:
            return True
        
        try:
            if session.connection:
                session.connection.close()
        except Exception as e:
            log.warning(f"Error closing connection: {e}")
        
        session.state = ConnectionState.DISCONNECTED
        session.connection = None
        self.connection_state_changed.emit(node_id, session.state.value)
        
        log.info(f"Disconnected from {session.node_name}")
        return True
    
    def disconnect_all(self):
        """Close all console connections"""
        for node_id in list(self._sessions.keys()):
            self.disconnect(node_id)
        self._sessions.clear()
    
    def get_command_history(self, node_id: str) -> List[Dict[str, Any]]:
        """Get command history for a node"""
        session = self._sessions.get(node_id)
        return session.command_history if session else []
    
    def _wait_for_prompt(self, session: ConsoleSession, 
                         timeout: float = None) -> Tuple[bool, str]:
        """
        Wait for a command prompt to appear
        
        :param session: Console session
        :param timeout: Timeout in seconds
        :return: Tuple of (success, captured_output)
        """
        timeout = timeout or self.PROMPT_TIMEOUT
        tn = session.connection
        
        if not tn:
            return False, ""
        
        start_time = time.time()
        buffer = b""
        
        while time.time() - start_time < timeout:
            try:
                # Read available data
                data = tn.read_very_eager()
                if data:
                    buffer += data
                    
                    # Check for prompt patterns
                    text = buffer.decode('utf-8', errors='replace')
                    lines = text.split('\n')
                    last_line = lines[-1].strip() if lines else ""
                    
                    for pattern in self.PROMPT_PATTERNS:
                        if re.search(pattern, last_line.encode('utf-8')):
                            session.last_prompt = last_line
                            return True, text
                
                # Small sleep to avoid busy waiting
                time.sleep(0.1)
            
            except EOFError:
                log.warning("Connection closed by remote host")
                return False, buffer.decode('utf-8', errors='replace')
            except Exception as e:
                log.warning(f"Error reading prompt: {e}")
                break
        
        # Timeout - return what we got
        return False, buffer.decode('utf-8', errors='replace')
    
    def get_session_info(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Get information about a console session"""
        session = self._sessions.get(node_id)
        if not session:
            return None
        
        return {
            "node_id": session.node_id,
            "node_name": session.node_name,
            "host": session.host,
            "port": session.port,
            "state": session.state.value,
            "os_type": session.os_type.value,
            "current_mode": session.current_mode,
            "last_prompt": session.last_prompt,
            "connected_at": session.connected_at,
            "uptime_seconds": time.time() - session.connected_at if session.connected_at else 0,
            "command_count": len(session.command_history),
            "error": session.error_message
        }
    
    def get_all_sessions_info(self) -> List[Dict[str, Any]]:
        """Get information about all console sessions"""
        return [self.get_session_info(node_id) for node_id in self._sessions]


# Singleton instance
_console_manager_instance: Optional[ConsoleManager] = None


def get_console_manager(controller=None) -> ConsoleManager:
    """Get singleton ConsoleManager instance"""
    global _console_manager_instance
    if _console_manager_instance is None:
        _console_manager_instance = ConsoleManager(controller)
    elif controller:
        _console_manager_instance.set_controller(controller)
    return _console_manager_instance
