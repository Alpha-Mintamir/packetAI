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
Tool executor for the AI agent - executes tool calls against GNS3
"""

import logging
import time
import shutil
from typing import Dict, Any, Optional, List

from ..qt import QtCore
from ..topology import Topology
from ..template_manager import TemplateManager
from ..controller import Controller
from ..project import Project

from .console_manager import get_console_manager, ConsoleManager
from .vendor_detection import (
    VendorOS, get_vendor_detector, get_command_translator,
    VendorDetector, CommandTranslator
)
from .approval_manager import get_approval_manager, ApprovalManager, ApprovalMode

log = logging.getLogger(__name__)

_DYNAMIPS_REQUIRED_TYPES = {"ethernet_switch", "ethernet_hub", "frame_relay_switch", "atm_switch"}


class ToolExecutor(QtCore.QObject):
    """
    Executes AI agent tool calls by wrapping GNS3 functionality
    
    Supports:
    - Topology manipulation (create/delete nodes and links)
    - Console access with vendor detection (Cisco, Juniper, Arista, etc.)
    - Device configuration and command execution
    - Diagnostic tools (ping, traceroute, etc.)
    """
    
    tool_started = QtCore.Signal(str, dict)    # (tool_name, params)
    tool_completed = QtCore.Signal(str, dict)  # (tool_name, result)
    tool_failed = QtCore.Signal(str, str)      # (tool_name, error)
    
    # Console-specific signals for UI
    console_connected = QtCore.Signal(str, str, str)  # (node_id, node_name, os_type)
    console_output = QtCore.Signal(str, str, list)    # (node_id, node_name, results_list)
    console_disconnected = QtCore.Signal(str, str)    # (node_id, node_name)
    
    # Approval workflow signals
    approval_required = QtCore.Signal(str, str, dict)  # (tool_id, tool_name, approval_data)
    
    def __init__(self, main_window):
        """
        Initialize tool executor
        
        :param main_window: Reference to MainWindow for accessing GNS3 components
        """
        super().__init__()
        self._main_window = main_window
        self._topology = Topology.instance()
        self._controller = Controller.instance()
        self._template_manager = TemplateManager.instance()
        
        # Console management
        self._console_manager = get_console_manager(self._controller)
        self._vendor_detector = get_vendor_detector()
        self._command_translator = get_command_translator()
        
        # Approval management (Cursor-style command approval)
        self._approval_manager = get_approval_manager()
    
    def execute(self, tool_name: str, params: Dict[str, Any], 
                tool_id: str = None) -> Dict[str, Any]:
        """
        Execute a tool call
        
        :param tool_name: Name of the tool to execute
        :param params: Parameters for the tool
        :param tool_id: Optional tool call ID (for approval tracking)
        :return: Result dictionary
        """
        log.info(f"Executing tool: {tool_name} with params: {params}")
        self.tool_started.emit(tool_name, params)
        
        try:
            # Find and call the appropriate handler
            handler_name = f"_handle_{tool_name}"
            handler = getattr(self, handler_name, None)
            
            if not handler:
                raise ValueError(f"Unknown tool: {tool_name}")
            
            result = handler(params)
            self.tool_completed.emit(tool_name, result)
            return result
        
        except Exception as e:
            error_msg = str(e)
            log.error(f"Tool {tool_name} failed: {error_msg}")
            self.tool_failed.emit(tool_name, error_msg)
            return {"error": error_msg, "success": False}
    
    def check_approval_required(self, tool_id: str, tool_name: str, 
                                 params: Dict[str, Any]) -> bool:
        """
        Check if a tool call requires user approval.
        
        This is called by the agent before executing to determine if
        the UI should show an approval dialog.
        
        :param tool_id: Unique tool call ID
        :param tool_name: Name of the tool
        :param params: Tool parameters
        :return: True if approval is required
        """
        # Check with approval manager
        if not self._approval_manager.requires_approval(tool_name, params):
            return False
        
        # Check if should be auto-blocked
        if self._approval_manager.should_auto_block(tool_name, params):
            log.info(f"Tool {tool_name} auto-blocked for device {params.get('node_name')}")
            return True
        
        return True
    
    def queue_for_approval(self, tool_id: str, tool_name: str, 
                          params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Queue a tool call for user approval.
        
        :param tool_id: Unique tool call ID
        :param tool_name: Name of the tool
        :param params: Tool parameters
        :return: Approval data dict for UI
        """
        # Get device OS if connected
        device_os = "Unknown"
        node_name = params.get("node_name", "")
        if node_name:
            node = self._find_node_by_name(node_name)
            if node:
                node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
                session = self._console_manager.get_session(node_id)
                if session and session.os_type:
                    device_os = session.os_type.value
        
        # Queue with approval manager
        pending = self._approval_manager.queue_for_approval(
            tool_id=tool_id,
            tool_name=tool_name,
            params=params,
            device_os=device_os
        )
        
        # Emit signal for UI
        approval_data = pending.to_dict()
        self.approval_required.emit(tool_id, tool_name, approval_data)
        
        return approval_data
    
    def get_approval_manager(self) -> ApprovalManager:
        """Get the approval manager instance"""
        return self._approval_manager
    
    def set_approval_mode(self, mode: str):
        """
        Set the approval mode.
        
        :param mode: "auto", "always", or "dangerous"
        """
        mode_enum = ApprovalMode(mode) if isinstance(mode, str) else mode
        self._approval_manager.set_mode(mode_enum)
    
    def is_approval_enabled(self) -> bool:
        """Check if approval workflow is enabled (not in auto mode)"""
        return not self._approval_manager.is_auto_mode()
    
    # ========== Topology Tools ==========
    
    def _handle_create_node(self, params: Dict) -> Dict:
        """Create a network node with synchronous waiting for completion"""
        template_name = params["template_name"]
        node_name = params["name"]
        x = params.get("x", 0)
        y = params.get("y", 0)
        
        # Find template by name
        template = self._find_template(template_name)
        if not template:
            return {
                "success": False,
                "error": f"Template '{template_name}' not found. Use read_available_templates to see options."
            }

        template_type = template.template_type() if hasattr(template, "template_type") else ""
        if template_type in _DYNAMIPS_REQUIRED_TYPES and shutil.which("dynamips") is None:
            return {
                "success": False,
                "error": (
                    f"Template '{template_name}' requires Dynamips, but Dynamips is not installed or not in PATH. "
                    "Install Dynamips or use templates like VPCS, NAT, or Cloud."
                ),
                "requires_user_action": True,
                "action": "install_dependency",
                "dependency": "dynamips",
                "install_hint": "macOS: brew install dynamips",
                "alternatives": ["VPCS", "NAT", "Cloud"]
            }
        
        # Check if template's compute is available
        compute_id = template.compute_id() if hasattr(template, 'compute_id') else None
        if compute_id:
            from ..compute_manager import ComputeManager
            compute_manager = ComputeManager.instance()
            compute = compute_manager.getCompute(compute_id)
            if compute and not compute.connected():
                log.warning(f"Compute '{compute_id}' for template '{template_name}' is not connected")
                
                # Find available templates to suggest
                available_templates = self._get_available_templates()
                
                error_response = {
                    "success": False,
                    "error": f"Template '{template_name}' uses a compute server that is not connected.",
                    "available_templates": available_templates[:10],  # Limit to top 10
                    "suggestion": "Use one of the available_templates listed, or use read_computes to check server status."
                }
                
                if not available_templates:
                    error_response["warning"] = "No templates have connected compute servers. Check compute server status."
                
                return error_response
        
        # Get current project
        project = self._topology.project()
        if not project:
            return {"success": False, "error": "No project is open"}
        
        # Create node via template manager - pass the custom name!
        request_state = {"done": False, "error": False, "result": None}
        
        def _create_node_callback(result, error=False, **kwargs):
            request_state["done"] = True
            request_state["error"] = error
            request_state["result"] = result
        
        result = self._template_manager.createNodeFromTemplateId(
            project, template.id(), x, y, name=node_name, callback=_create_node_callback
        )
        
        if result is False:
            return {"success": False, "error": "Failed to create node - compute server not available"}
        if result is None:
            return {"success": False, "error": "Failed to create node - controller or project is not ready"}
        
        # Wait for the HTTP create callback so we can surface API errors instead of false success.
        if not request_state["done"]:
            loop = QtCore.QEventLoop()
            check_timer = QtCore.QTimer()
            check_timer.timeout.connect(lambda: request_state["done"] and loop.quit())
            check_timer.start(50)
            
            timeout_timer = QtCore.QTimer()
            timeout_timer.setSingleShot(True)
            timeout_timer.timeout.connect(loop.quit)
            timeout_timer.start(5000)
            
            loop.exec()
            check_timer.stop()
            timeout_timer.stop()
        
        if request_state["error"]:
            error_payload = request_state["result"]
            if isinstance(error_payload, dict):
                error_msg = error_payload.get("message", str(error_payload))
            else:
                error_msg = str(error_payload)
            return {"success": False, "error": f"Node creation API failed: {error_msg}"}
        
        # Wait for node to actually appear in topology
        # Use Qt event loop to wait synchronously for async node creation
        created_node = self._wait_for_node_creation(node_name, timeout_ms=5000)
        
        # If project notifications are delayed/missed, try to use the API response payload directly.
        if not created_node and isinstance(request_state["result"], dict):
            payload = request_state["result"]
            node_id = payload.get("node_id")
            if node_id:
                created_node = self._topology.getNodeFromUuid(node_id)
            
            if not created_node:
                try:
                    self._topology.createNode(payload)
                    created_node = self._find_node_by_name(node_name)
                except Exception as e:
                    log.warning(f"Could not sync node from API payload: {e}")
        
        # Debug: log current topology state
        current_nodes = [n.name() for n in self._topology.nodes()]
        log.info(f"After wait: looking for '{node_name}', found={created_node is not None}, topology nodes={current_nodes}")
        
        if created_node:
            return {
                "success": True,
                "message": f"Node '{node_name}' created from template '{template_name}' at position ({x}, {y})",
                "node_name": node_name,
                "template": template_name,
                "node_id": created_node.node_id() if hasattr(created_node, 'node_id') else None
            }
        return {
            "success": False,
            "error": f"Node '{node_name}' creation request was sent, but node did not appear in topology",
            "node_name": node_name,
            "template": template_name
        }
    
    def _handle_delete_node(self, params: Dict) -> Dict:
        """Delete a network node"""
        node_name = params["node_name"]
        
        node = self._find_node_by_name(node_name)
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        node.delete()
        
        return {
            "success": True,
            "message": f"Node '{node_name}' deleted"
        }
    
    def _handle_create_link(self, params: Dict) -> Dict:
        """Create a link between two nodes with synchronous waiting"""
        source_node_name = params["source_node"]
        source_port_name = params["source_port"]
        dest_node_name = params["dest_node"]
        dest_port_name = params["dest_port"]
        
        # Find nodes - wait a bit if they were just created
        source_node = self._find_node_by_name(source_node_name)
        if not source_node:
            # Maybe the node was just created - wait for it
            source_node = self._wait_for_node_creation(source_node_name, timeout_ms=2000)
        
        dest_node = self._find_node_by_name(dest_node_name)
        if not dest_node:
            dest_node = self._wait_for_node_creation(dest_node_name, timeout_ms=2000)
        
        if not source_node:
            return {"success": False, "error": f"Source node '{source_node_name}' not found"}
        if not dest_node:
            return {"success": False, "error": f"Destination node '{dest_node_name}' not found"}
        
        # Find ports
        source_port = self._find_port_by_name(source_node, source_port_name)
        dest_port = self._find_port_by_name(dest_node, dest_port_name)
        
        if not source_port:
            # List available ports in error message
            available_ports = [p.name() for p in source_node.ports()]
            return {
                "success": False, 
                "error": f"Port '{source_port_name}' not found on '{source_node_name}'",
                "available_ports": available_ports
            }
        if not dest_port:
            available_ports = [p.name() for p in dest_node.ports()]
            return {
                "success": False, 
                "error": f"Port '{dest_port_name}' not found on '{dest_node_name}'",
                "available_ports": available_ports
            }
        
        # Create link via graphics view
        self._main_window.uiGraphicsView.addLink(
            source_node, source_port,
            dest_node, dest_port
        )
        
        # Wait for link to appear in topology
        link = self._wait_for_link_creation(source_node_name, dest_node_name, timeout_ms=3000)
        
        if link:
            return {
                "success": True,
                "message": f"Link created: {source_node_name}[{source_port_name}] <-> {dest_node_name}[{dest_port_name}]"
            }
        else:
            return {
                "success": True,
                "message": f"Link creation initiated: {source_node_name}[{source_port_name}] <-> {dest_node_name}[{dest_port_name}]",
                "note": "Link creation is asynchronous - it may take a moment to appear"
            }
    
    def _handle_delete_link(self, params: Dict) -> Dict:
        """Delete a link between two nodes"""
        source_name = params["source_node"]
        dest_name = params["dest_node"]
        
        # Find the link
        for link in self._topology.links():
            if ((link.sourceNode().name() == source_name and link.destinationNode().name() == dest_name) or
                (link.sourceNode().name() == dest_name and link.destinationNode().name() == source_name)):
                link.delete()
                return {
                    "success": True,
                    "message": f"Link deleted between {source_name} and {dest_name}"
                }
        
        return {"success": False, "error": f"Link not found between '{source_name}' and '{dest_name}'"}
    
    def _handle_style_link(self, params: Dict) -> Dict:
        """Set the visual style of a link"""
        from ..items.link_item import LinkItem
        
        source_name = params["source_node"]
        dest_name = params["dest_node"]
        color = params.get("color", "#00bfff")  # Default light blue
        width = params.get("width", 2)
        line_type = params.get("type", 0)  # 0=solid, 1=dashed, 2=dotted
        
        # Find the link
        link = None
        for l in self._topology.links():
            if ((l.sourceNode().name() == source_name and l.destinationNode().name() == dest_name) or
                (l.sourceNode().name() == dest_name and l.destinationNode().name() == source_name)):
                link = l
                break
        
        if not link:
            return {"success": False, "error": f"Link not found between '{source_name}' and '{dest_name}'"}
        
        # Set the style
        link_style = {
            "color": color,
            "width": width,
            "type": line_type
        }
        
        # Find link item in graphics scene
        link_item = self._find_link_item(link)
        
        if link_item:
            link_item.setLinkStyle(link_style)
            return {
                "success": True,
                "message": f"Link style updated: {source_name} <-> {dest_name}",
                "style": link_style
            }
        else:
            # Fallback: set directly on link object
            link.setLinkStyle(link_style)
            link.update()
            return {
                "success": True,
                "message": f"Link style updated (fallback): {source_name} <-> {dest_name}",
                "style": link_style
            }
    
    def _handle_style_all_links(self, params: Dict) -> Dict:
        """Set the visual style for all links in the topology"""
        from ..items.link_item import LinkItem
        
        color = params.get("color", "#00bfff")  # Default light blue
        width = params.get("width", 2)
        line_type = params.get("type", 0)
        
        link_style = {
            "color": color,
            "width": width,
            "type": line_type
        }
        
        links = list(self._topology.links())
        if not links:
            return {"success": False, "error": "No links in topology"}
        
        styled_count = 0
        for link in links:
            try:
                link_item = self._find_link_item(link)
                if link_item:
                    link_item.setLinkStyle(link_style)
                    styled_count += 1
                else:
                    # Fallback
                    link.setLinkStyle(link_style)
                    link.update()
                    styled_count += 1
            except Exception as e:
                log.warning(f"Failed to style link: {e}")
        
        return {
            "success": True,
            "message": f"Styled {styled_count} link(s) with color {color}",
            "style": link_style
        }
    
    def _find_link_item(self, link):
        """Find the LinkItem for a given Link object in the graphics scene"""
        from ..items.link_item import LinkItem
        
        try:
            scene = self._main_window.uiGraphicsView.scene()
            for item in scene.items():
                if isinstance(item, LinkItem) and item.link() == link:
                    return item
        except Exception as e:
            log.warning(f"Could not find link item: {e}")
        
        return None
    
    def _handle_start_node(self, params: Dict) -> Dict:
        """Start a node"""
        node_name = params["node_name"]
        node = self._find_node_by_name(node_name)
        
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        node.start()
        
        return {
            "success": True,
            "message": f"Node '{node_name}' is starting..."
        }
    
    def _handle_stop_node(self, params: Dict) -> Dict:
        """Stop a node"""
        node_name = params["node_name"]
        node = self._find_node_by_name(node_name)
        
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        node.stop()
        
        return {
            "success": True,
            "message": f"Node '{node_name}' is stopping..."
        }
    
    def _handle_start_all_nodes(self, params: Dict) -> Dict:
        """Start all nodes in topology"""
        nodes = self._topology.nodes()
        
        if not nodes:
            return {"success": False, "error": "No nodes in topology"}
        
        for node in nodes:
            if hasattr(node, 'start'):
                node.start()
        
        return {
            "success": True,
            "message": f"Starting {len(nodes)} nodes..."
        }
    
    def _handle_stop_all_nodes(self, params: Dict) -> Dict:
        """Stop all nodes in topology"""
        nodes = self._topology.nodes()
        
        if not nodes:
            return {"success": False, "error": "No nodes in topology"}
        
        for node in nodes:
            if hasattr(node, 'stop'):
                node.stop()
        
        return {
            "success": True,
            "message": f"Stopping {len(nodes)} nodes..."
        }
    
    def _handle_read_topology(self, params: Dict) -> Dict:
        """Read current topology state"""
        nodes = self._topology.nodes()
        links = self._topology.links()
        
        # Debug logging
        log.info(f"read_topology: found {len(nodes)} nodes, {len(links)} links")
        for node in nodes:
            log.info(f"  - Node: {node.name()}")
        
        nodes_info = []
        for node in nodes:
            ports_info = []
            for port in node.ports():
                port_info = {
                    "name": port.name(),
                    "short_name": port.shortName(),
                    "connected": bool(port.link())
                }
                if port.link():
                    dest_node = port.destinationNode()
                    if dest_node:
                        port_info["connected_to"] = dest_node.name()
                ports_info.append(port_info)
            
            nodes_info.append({
                "name": node.name(),
                "type": node.node_type() if hasattr(node, 'node_type') else "unknown",
                "status": node.status(),
                "x": node.x() if hasattr(node, 'x') else 0,
                "y": node.y() if hasattr(node, 'y') else 0,
                "ports": ports_info
            })
        
        links_info = []
        for link in links:
            links_info.append({
                "source_node": link.sourceNode().name(),
                "source_port": link.sourcePort().name(),
                "dest_node": link.destinationNode().name(),
                "dest_port": link.destinationPort().name()
            })
        
        return {
            "success": True,
            "nodes": nodes_info,
            "links": links_info,
            "node_count": len(nodes),
            "link_count": len(links)
        }
    
    def _handle_read_available_templates(self, params: Dict) -> Dict:
        """Read available device templates with compute availability status"""
        from ..compute_manager import ComputeManager
        
        templates = self._template_manager.templates()
        compute_manager = ComputeManager.instance()
        
        templates_info = []
        available_count = 0
        
        for template_id, template in templates.items():
            compute_id = template.compute_id() if hasattr(template, 'compute_id') else None
            
            # Check compute availability
            is_available = True
            compute_status = "unassigned"
            
            if compute_id:
                compute = compute_manager.getCompute(compute_id)
                if compute:
                    is_available = compute.connected()
                    compute_status = "connected" if is_available else "offline"
                else:
                    is_available = False
                    compute_status = "unknown"

            template_type = template.template_type() if hasattr(template, 'template_type') else ""
            if template_type in _DYNAMIPS_REQUIRED_TYPES and shutil.which("dynamips") is None:
                is_available = False
                compute_status = "missing_dynamips"
            
            if is_available:
                available_count += 1
            
            template_info = {
                "name": template.name(),
                "category": template.category() if hasattr(template, 'category') else "Unknown",
                "type": template.template_type() if hasattr(template, 'template_type') else "Unknown",
                "available": is_available,
                "compute_status": compute_status
            }
            if compute_status == "missing_dynamips":
                template_info["reason"] = "Requires Dynamips binary, which is not installed"
                template_info["requires_user_action"] = True
                template_info["install_hint"] = "macOS: brew install dynamips"
            templates_info.append(template_info)
            log.info(f"Template: {template.name()}, available={is_available}, compute_status={compute_status}")
        
        # Sort: available templates first, then by category and name
        templates_info.sort(key=lambda t: (not t["available"], t["category"], t["name"]))
        
        return {
            "success": True,
            "templates": templates_info,
            "total_count": len(templates_info),
            "available_count": available_count,
            "note": f"{available_count} of {len(templates_info)} templates are available (have connected compute servers)"
        }
    
    def _handle_read_computes(self, params: Dict) -> Dict:
        """Read all compute servers and their connection status"""
        from ..compute_manager import ComputeManager
        
        compute_manager = ComputeManager.instance()
        computes = compute_manager.computes()
        
        computes_info = []
        connected_count = 0
        
        for compute in computes:
            is_connected = compute.connected()
            if is_connected:
                connected_count += 1
            compute_id = compute.id() if hasattr(compute, 'id') else "unknown"
            
            compute_info = {
                "id": compute_id,
                "name": compute.name() if hasattr(compute, 'name') else compute_id,
                "host": compute.host() if hasattr(compute, 'host') else "unknown",
                "connected": is_connected,
                "status": "connected" if is_connected else "offline"
            }
            computes_info.append(compute_info)
            log.info(f"Compute: {compute_info['name']}, host={compute_info['host']}, connected={is_connected}")
        
        # Sort: connected first
        computes_info.sort(key=lambda c: (not c["connected"], c["name"]))
        
        return {
            "success": True,
            "computes": computes_info,
            "total_count": len(computes_info),
            "connected_count": connected_count,
            "note": f"{connected_count} of {len(computes_info)} compute servers are connected"
        }
    
    # ========== Console Tools ==========
    
    def _handle_connect_console(self, params: Dict) -> Dict:
        """
        Connect to a device console for command execution
        """
        from ..base_node import BaseNode
        
        node_name = params["node_name"]
        timeout = params.get("timeout", 10)
        
        node = self._find_node_by_name(node_name)
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        # Get node status - it's an integer: 0=stopped, 1=started, 2=suspended
        node_status = node.status()
        status_text = node.statusText() if hasattr(node, 'statusText') else str(node_status)
        log.info(f"connect_console: Node '{node_name}' status = {node_status} ({status_text})")
        
        # Check if node is started (status == 1 or BaseNode.started)
        is_started = node_status == BaseNode.started  # BaseNode.started = 1
        
        if not is_started:
            log.warning(f"connect_console: Node '{node_name}' is not started (status={node_status})")
            return {
                "success": False, 
                "error": f"Node '{node_name}' is not started (status={status_text}). Start the node first using start_node."
            }
        
        # Connect via console manager
        success, message = self._console_manager.connect_to_console(node, timeout=timeout)
        
        if success:
            node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
            session = self._console_manager.get_session(node_id)
            
            # Detect OS
            os_info = self._console_manager.detect_os(node_id)
            os_type = session.os_type.value if session else "unknown"
            
            # Emit signal for UI
            self.console_connected.emit(node_id, node_name, os_type)
            
            return {
                "success": True,
                "message": message,
                "node_name": node_name,
                "os_type": os_type,
                "os_name": os_info.get("os_name", os_type),
                "connected": True,
                "note": f"Console connected. Detected OS: {os_info.get('os_name', os_type)}. You can now send commands."
            }
        else:
            return {
                "success": False,
                "error": message,
                "node_name": node_name
            }
    
    def _handle_disconnect_console(self, params: Dict) -> Dict:
        """
        Disconnect from a device console
        """
        node_name = params["node_name"]
        
        node = self._find_node_by_name(node_name)
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
        
        success = self._console_manager.disconnect(node_id)
        
        if success:
            self.console_disconnected.emit(node_id, node_name)
            return {
                "success": True,
                "message": f"Disconnected from {node_name}",
                "node_name": node_name
            }
        else:
            return {
                "success": False,
                "error": f"Failed to disconnect from {node_name}"
            }
    
    def _handle_detect_device_os(self, params: Dict) -> Dict:
        """
        Detect the operating system of a device
        """
        node_name = params["node_name"]
        
        node = self._find_node_by_name(node_name)
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
        
        # Check if connected
        if not self._console_manager.is_connected(node_id):
            # Try to detect from template first
            node_type = node.node_type() if hasattr(node, 'node_type') else ""
            os_type = self._vendor_detector.detect_from_template(node_name, node_type)
            
            if os_type != VendorOS.UNKNOWN:
                profile = self._vendor_detector.get_profile(os_type)
                return {
                    "success": True,
                    "node_name": node_name,
                    "os_type": os_type.value,
                    "os_name": profile.name if profile else os_type.value,
                    "description": profile.description if profile else "",
                    "source": "template_detection",
                    "note": "OS detected from template. Connect to console for more accurate detection."
                }
            else:
                return {
                    "success": False,
                    "error": f"Not connected to {node_name}. Use connect_console first for accurate OS detection.",
                    "os_type": "unknown"
                }
        
        # Detect from connected session
        result = self._console_manager.detect_os(node_id)
        result["node_name"] = node_name
        return result
    
    def _handle_configure_device(self, params: Dict) -> Dict:
        """
        Configure a device via console with vendor-aware command handling
        """
        node_name = params["node_name"]
        commands = params["commands"]
        save_config = params.get("save_config", False)
        wait_time = params.get("wait_time", 0.5)
        
        node = self._find_node_by_name(node_name)
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        if not self._is_node_started(node):
            return {"success": False, "error": f"Node '{node_name}' is not started ({self._get_node_status_text(node)}). Start the node first."}
        
        node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
        
        # Check if connected
        if not self._console_manager.is_connected(node_id):
            # Auto-connect
            success, msg = self._console_manager.connect_to_console(node)
            if not success:
                return {"success": False, "error": f"Failed to connect to console: {msg}"}
            self._console_manager.detect_os(node_id)
        
        # Configure device
        result = self._console_manager.configure_device(node_id, commands, save_config=save_config)
        
        # Emit console output signal for UI
        if result.get("results"):
            self.console_output.emit(node_id, node_name, result["results"])
        
        return result
    
    def _handle_run_command(self, params: Dict) -> Dict:
        """
        Run a single command on a device
        """
        node_name = params["node_name"]
        command = params["command"]
        timeout = params.get("timeout", 30)
        
        node = self._find_node_by_name(node_name)
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        if not self._is_node_started(node):
            return {"success": False, "error": f"Node '{node_name}' is not started ({self._get_node_status_text(node)})"}
        
        node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
        
        # Check if connected
        if not self._console_manager.is_connected(node_id):
            success, msg = self._console_manager.connect_to_console(node)
            if not success:
                return {"success": False, "error": f"Failed to connect to console: {msg}"}
            self._console_manager.detect_os(node_id)
        
        # Run command
        cmd_result = self._console_manager.send_command(node_id, command, timeout=timeout)
        
        result = {
            "success": cmd_result.success,
            "node_name": node_name,
            "command": command,
            "output": cmd_result.output,
            "error": cmd_result.error,
            "execution_time_ms": cmd_result.execution_time_ms,
            "os_type": cmd_result.detected_os.value if cmd_result.detected_os else "unknown"
        }
        
        # Emit for UI
        self.console_output.emit(node_id, node_name, [result])
        
        return result
    
    def _handle_run_show_command(self, params: Dict) -> Dict:
        """
        Run a show command on a device with pagination disabled
        """
        node_name = params["node_name"]
        command = params["command"]
        timeout = params.get("timeout", 30)
        
        node = self._find_node_by_name(node_name)
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        if not self._is_node_started(node):
            return {"success": False, "error": f"Node '{node_name}' is not started ({self._get_node_status_text(node)})"}
        
        node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
        
        # Check if connected
        if not self._console_manager.is_connected(node_id):
            success, msg = self._console_manager.connect_to_console(node)
            if not success:
                return {"success": False, "error": f"Failed to connect to console: {msg}"}
            self._console_manager.detect_os(node_id)
        
        # Run show command (disables paging automatically)
        result = self._console_manager.run_show_command(node_id, command, timeout=timeout)
        result["node_name"] = node_name
        
        # Emit for UI
        self.console_output.emit(node_id, node_name, [{
            "command": command,
            "output": result.get("output", ""),
            "success": result.get("success", False),
            "execution_time_ms": result.get("execution_time_ms", 0)
        }])
        
        return result
    
    def _handle_get_running_config(self, params: Dict) -> Dict:
        """
        Get running configuration from a device
        """
        node_name = params["node_name"]
        
        node = self._find_node_by_name(node_name)
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        if not self._is_node_started(node):
            return {"success": False, "error": f"Node '{node_name}' is not started ({self._get_node_status_text(node)})"}
        
        node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
        
        # Check if connected
        if not self._console_manager.is_connected(node_id):
            success, msg = self._console_manager.connect_to_console(node)
            if not success:
                return {"success": False, "error": f"Failed to connect to console: {msg}"}
            self._console_manager.detect_os(node_id)
        
        # Get session to find OS type
        session = self._console_manager.get_session(node_id)
        os_type = session.os_type if session else VendorOS.UNKNOWN
        
        # Get the appropriate show running command
        show_cmd = self._command_translator.translate_show_running(os_type)
        
        # Run command
        result = self._console_manager.run_show_command(node_id, show_cmd, timeout=60)
        
        return {
            "success": result.get("success", False),
            "node_name": node_name,
            "os_type": os_type.value,
            "config": result.get("output", ""),
            "error": result.get("error"),
            "command_used": show_cmd
        }
    
    def _handle_save_config(self, params: Dict) -> Dict:
        """
        Save configuration to startup config
        """
        node_name = params["node_name"]
        
        node = self._find_node_by_name(node_name)
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        if not self._is_node_started(node):
            return {"success": False, "error": f"Node '{node_name}' is not started ({self._get_node_status_text(node)})"}
        
        node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
        
        # Check if connected
        if not self._console_manager.is_connected(node_id):
            success, msg = self._console_manager.connect_to_console(node)
            if not success:
                return {"success": False, "error": f"Failed to connect to console: {msg}"}
            self._console_manager.detect_os(node_id)
        
        # Get session to find OS type
        session = self._console_manager.get_session(node_id)
        os_type = session.os_type if session else VendorOS.UNKNOWN
        
        # Get the appropriate save command
        save_cmd = self._command_translator.translate_save_config(os_type)
        
        if not save_cmd:
            # Some platforms auto-save (like MikroTik)
            return {
                "success": True,
                "node_name": node_name,
                "os_type": os_type.value,
                "message": f"Configuration on {os_type.value} is automatically saved",
                "note": "This platform does not require explicit save commands"
            }
        
        # Run save command
        cmd_result = self._console_manager.send_command(node_id, save_cmd, timeout=30)
        
        return {
            "success": cmd_result.success,
            "node_name": node_name,
            "os_type": os_type.value,
            "command_used": save_cmd,
            "output": cmd_result.output,
            "error": cmd_result.error,
            "message": f"Configuration saved on {node_name}" if cmd_result.success else "Failed to save configuration"
        }
    
    def _handle_get_console_status(self, params: Dict) -> Dict:
        """
        Get console connection status
        """
        node_name = params.get("node_name")
        
        if node_name:
            # Get status for specific node
            node = self._find_node_by_name(node_name)
            if not node:
                return {"success": False, "error": f"Node '{node_name}' not found"}
            
            node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
            session_info = self._console_manager.get_session_info(node_id)
            
            if session_info:
                return {
                    "success": True,
                    "connected": True,
                    "session": session_info
                }
            else:
                return {
                    "success": True,
                    "connected": False,
                    "node_name": node_name,
                    "message": f"No active console session for {node_name}"
                }
        else:
            # Get all sessions
            all_sessions = self._console_manager.get_all_sessions_info()
            return {
                "success": True,
                "session_count": len(all_sessions),
                "sessions": all_sessions
            }
    
    def _handle_get_command_history(self, params: Dict) -> Dict:
        """
        Get command history for a device
        """
        node_name = params["node_name"]
        limit = params.get("limit", 20)
        
        node = self._find_node_by_name(node_name)
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
        
        history = self._console_manager.get_command_history(node_id)
        
        # Limit results
        if limit and len(history) > limit:
            history = history[-limit:]
        
        return {
            "success": True,
            "node_name": node_name,
            "command_count": len(history),
            "history": history
        }
    
    # ========== Diagnostic Tools ==========
    
    def _handle_ping_test(self, params: Dict) -> Dict:
        """
        Run ping test from a device
        """
        source_node = params["source_node"]
        dest_ip = params["destination_ip"]
        count = params.get("count", 5)
        
        node = self._find_node_by_name(source_node)
        if not node:
            return {"success": False, "error": f"Node '{source_node}' not found"}
        
        if not self._is_node_started(node):
            return {"success": False, "error": f"Node '{source_node}' is not started ({self._get_node_status_text(node)})"}
        
        node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
        
        # Check if connected
        if not self._console_manager.is_connected(node_id):
            success, msg = self._console_manager.connect_to_console(node)
            if not success:
                return {"success": False, "error": f"Failed to connect to console: {msg}"}
            self._console_manager.detect_os(node_id)
        
        # Get session to find OS type
        session = self._console_manager.get_session(node_id)
        os_type = session.os_type if session else VendorOS.UNKNOWN
        
        # Get the appropriate ping command
        ping_cmd = self._command_translator.translate_ping(os_type, dest_ip, count)
        
        # Run ping (with longer timeout)
        timeout = max(30, count * 3)  # At least 3 seconds per ping
        cmd_result = self._console_manager.send_command(node_id, ping_cmd, timeout=timeout)
        
        # Parse ping results
        output = cmd_result.output
        success_count = 0
        
        # Try to parse success rate from output
        import re
        success_match = re.search(r'(\d+)(?:\s+packets?\s+)?(?:transmitted|sent).*?(\d+)(?:\s+packets?\s+)?received', output, re.IGNORECASE)
        if success_match:
            sent = int(success_match.group(1))
            received = int(success_match.group(2))
            success_rate = (received / sent * 100) if sent > 0 else 0
        else:
            # Check for VPCS style output
            success_match = re.search(r'(\d+)/(\d+)\s+(?:packets?\s+)?(?:received|success)', output, re.IGNORECASE)
            if success_match:
                received = int(success_match.group(1))
                sent = int(success_match.group(2))
                success_rate = (received / sent * 100) if sent > 0 else 0
            else:
                # Just check if any response received
                success_rate = 100 if 'bytes from' in output.lower() or 'reply from' in output.lower() else 0
        
        return {
            "success": cmd_result.success,
            "source_node": source_node,
            "destination": dest_ip,
            "os_type": os_type.value,
            "command": ping_cmd,
            "output": output,
            "success_rate": success_rate,
            "reachable": success_rate > 0,
            "error": cmd_result.error
        }
    
    def _handle_traceroute(self, params: Dict) -> Dict:
        """
        Run traceroute from a device
        """
        source_node = params["source_node"]
        dest_ip = params["destination_ip"]
        
        node = self._find_node_by_name(source_node)
        if not node:
            return {"success": False, "error": f"Node '{source_node}' not found"}
        
        if not self._is_node_started(node):
            return {"success": False, "error": f"Node '{source_node}' is not started ({self._get_node_status_text(node)})"}
        
        node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
        
        # Check if connected
        if not self._console_manager.is_connected(node_id):
            success, msg = self._console_manager.connect_to_console(node)
            if not success:
                return {"success": False, "error": f"Failed to connect to console: {msg}"}
            self._console_manager.detect_os(node_id)
        
        # Get session to find OS type
        session = self._console_manager.get_session(node_id)
        os_type = session.os_type if session else VendorOS.UNKNOWN
        
        # Get the appropriate traceroute command
        trace_cmd = self._command_translator.translate_traceroute(os_type, dest_ip)
        
        # Run traceroute (can take a while)
        cmd_result = self._console_manager.send_command(node_id, trace_cmd, timeout=120)
        
        return {
            "success": cmd_result.success,
            "source_node": source_node,
            "destination": dest_ip,
            "os_type": os_type.value,
            "command": trace_cmd,
            "output": cmd_result.output,
            "error": cmd_result.error
        }
    
    def _handle_verify_ospf_neighbors(self, params: Dict) -> Dict:
        """
        Verify OSPF neighbors on a device
        """
        node_name = params["node_name"]
        
        node = self._find_node_by_name(node_name)
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        if not self._is_node_started(node):
            return {"success": False, "error": f"Node '{node_name}' is not started ({self._get_node_status_text(node)})"}
        
        node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
        
        # Check if connected
        if not self._console_manager.is_connected(node_id):
            success, msg = self._console_manager.connect_to_console(node)
            if not success:
                return {"success": False, "error": f"Failed to connect to console: {msg}"}
            self._console_manager.detect_os(node_id)
        
        # Get session to find OS type
        session = self._console_manager.get_session(node_id)
        os_type = session.os_type if session else VendorOS.UNKNOWN
        
        # OSPF commands by vendor
        ospf_commands = {
            VendorOS.CISCO_IOS: "show ip ospf neighbor",
            VendorOS.CISCO_IOSXE: "show ip ospf neighbor",
            VendorOS.CISCO_NXOS: "show ip ospf neighbors",
            VendorOS.JUNIPER_JUNOS: "show ospf neighbor",
            VendorOS.ARISTA_EOS: "show ip ospf neighbor",
            VendorOS.VYOS: "show ip ospf neighbor",
        }
        
        ospf_cmd = ospf_commands.get(os_type, "show ip ospf neighbor")
        
        # Run command
        result = self._console_manager.run_show_command(node_id, ospf_cmd, timeout=30)
        
        output = result.get("output", "")
        
        # Parse neighbors
        neighbors = []
        import re
        # Cisco format: Neighbor ID  Pri  State  Dead Time  Address  Interface
        for match in re.finditer(r'(\d+\.\d+\.\d+\.\d+)\s+\d+\s+(\w+)', output):
            neighbors.append({
                "neighbor_id": match.group(1),
                "state": match.group(2)
            })
        
        return {
            "success": result.get("success", False),
            "node_name": node_name,
            "os_type": os_type.value,
            "command": ospf_cmd,
            "output": output,
            "neighbor_count": len(neighbors),
            "neighbors": neighbors,
            "error": result.get("error")
        }
    
    def _handle_verify_bgp_neighbors(self, params: Dict) -> Dict:
        """
        Verify BGP neighbors on a device
        """
        node_name = params["node_name"]
        
        node = self._find_node_by_name(node_name)
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        if not self._is_node_started(node):
            return {"success": False, "error": f"Node '{node_name}' is not started ({self._get_node_status_text(node)})"}
        
        node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
        
        # Check if connected
        if not self._console_manager.is_connected(node_id):
            success, msg = self._console_manager.connect_to_console(node)
            if not success:
                return {"success": False, "error": f"Failed to connect to console: {msg}"}
            self._console_manager.detect_os(node_id)
        
        # Get session to find OS type
        session = self._console_manager.get_session(node_id)
        os_type = session.os_type if session else VendorOS.UNKNOWN
        
        # BGP commands by vendor
        bgp_commands = {
            VendorOS.CISCO_IOS: "show ip bgp summary",
            VendorOS.CISCO_IOSXE: "show ip bgp summary",
            VendorOS.CISCO_NXOS: "show ip bgp summary",
            VendorOS.JUNIPER_JUNOS: "show bgp summary",
            VendorOS.ARISTA_EOS: "show ip bgp summary",
            VendorOS.VYOS: "show ip bgp summary",
        }
        
        bgp_cmd = bgp_commands.get(os_type, "show ip bgp summary")
        
        # Run command
        result = self._console_manager.run_show_command(node_id, bgp_cmd, timeout=30)
        
        return {
            "success": result.get("success", False),
            "node_name": node_name,
            "os_type": os_type.value,
            "command": bgp_cmd,
            "output": result.get("output", ""),
            "error": result.get("error")
        }
    
    def _handle_check_interface_status(self, params: Dict) -> Dict:
        """
        Check interface status on a device
        """
        node_name = params["node_name"]
        
        node = self._find_node_by_name(node_name)
        if not node:
            return {"success": False, "error": f"Node '{node_name}' not found"}
        
        if not self._is_node_started(node):
            return {"success": False, "error": f"Node '{node_name}' is not started ({self._get_node_status_text(node)})"}
        
        node_id = node.node_id() if hasattr(node, 'node_id') else str(node)
        
        # Check if connected
        if not self._console_manager.is_connected(node_id):
            success, msg = self._console_manager.connect_to_console(node)
            if not success:
                return {"success": False, "error": f"Failed to connect to console: {msg}"}
            self._console_manager.detect_os(node_id)
        
        # Get session to find OS type
        session = self._console_manager.get_session(node_id)
        os_type = session.os_type if session else VendorOS.UNKNOWN
        
        # Get the appropriate interface command
        intf_cmd = self._command_translator.translate_show_interfaces(os_type)
        
        # Run command
        result = self._console_manager.run_show_command(node_id, intf_cmd, timeout=30)
        
        output = result.get("output", "")
        
        # Parse interface status
        interfaces = []
        import re
        # Cisco format: Interface  IP-Address  OK? Method Status Protocol
        for match in re.finditer(r'(\S+)\s+(\d+\.\d+\.\d+\.\d+|unassigned)\s+\w+\s+\w+\s+(\w+)\s+(\w+)', output):
            interfaces.append({
                "name": match.group(1),
                "ip": match.group(2) if match.group(2) != "unassigned" else None,
                "status": match.group(3),
                "protocol": match.group(4)
            })
        
        return {
            "success": result.get("success", False),
            "node_name": node_name,
            "os_type": os_type.value,
            "command": intf_cmd,
            "output": output,
            "interface_count": len(interfaces),
            "interfaces": interfaces,
            "error": result.get("error")
        }
    
    def _handle_verify_connectivity(self, params: Dict) -> Dict:
        """
        Verify connectivity between multiple nodes
        """
        nodes = params.get("nodes", [])
        
        if len(nodes) < 2:
            return {"success": False, "error": "Need at least 2 nodes to verify connectivity"}
        
        results = []
        overall_success = True
        
        # For each pair of nodes, try to ping
        for i, source_name in enumerate(nodes):
            for dest_name in nodes[i+1:]:
                source_node = self._find_node_by_name(source_name)
                dest_node = self._find_node_by_name(dest_name)
                
                if not source_node or not dest_node:
                    results.append({
                        "source": source_name,
                        "destination": dest_name,
                        "success": False,
                        "error": f"Node not found: {source_name if not source_node else dest_name}"
                    })
                    overall_success = False
                    continue
                
                # Get destination IP if available (this is a simplified approach)
                # In practice, you'd need to get the actual IP addresses
                results.append({
                    "source": source_name,
                    "destination": dest_name,
                    "note": "Connectivity test requires knowing the destination IP address. Use ping_test with specific IPs."
                })
        
        return {
            "success": overall_success,
            "node_count": len(nodes),
            "test_pairs": len(results),
            "results": results,
            "suggestion": "For detailed connectivity testing, use ping_test with specific source node and destination IP."
        }
    
    # ========== Guidance Tools ==========
    
    def _handle_get_gns3_help(self, params: Dict) -> Dict:
        """
        Get help and information about GNS3 features
        """
        topic = params.get("topic", "overview").lower()
        
        help_content = {
            "overview": {
                "title": "GNS3 Overview",
                "content": """GNS3 (Graphical Network Simulator 3) is a network software emulator that allows you to design complex network topologies and run network operating systems.

**Key Components:**
- **GNS3 GUI**: The graphical interface you're using now
- **GNS3 Controller**: Manages projects and coordinates with compute servers
- **GNS3 Compute Servers**: Run the actual device emulations (local or remote)

**Main Features:**
- Create virtual network topologies with routers, switches, and hosts
- Connect to real devices via console (Telnet/SSH)
- Configure routing protocols, VLANs, and other network features
- Capture packets for analysis with Wireshark
- Save and share lab configurations

**Getting Started:**
1. Check available templates: Use read_available_templates to see what devices you can create
2. Create devices: Use create_node with a template name and position
3. Connect devices: Use create_link to connect ports between devices
4. Start devices: Use start_node or start_all_nodes
5. Configure: Connect to console and send configuration commands""",
                "related_topics": ["architecture", "templates", "projects", "compute"]
            },
            
            "architecture": {
                "title": "GNS3 Architecture",
                "content": """GNS3 uses a client-server architecture with three main components:

**1. GNS3 GUI (Client)**
- Desktop application for designing topologies
- Connects to the controller via REST API
- Provides visual canvas for network design
- Integrated AI assistant for automation

**2. GNS3 Controller**
- Central orchestration component
- Manages projects and their state
- Routes requests to appropriate compute servers
- Handles authentication and user sessions

**3. GNS3 Compute Servers**
- Execute the actual device emulations
- Can be local (same machine) or remote
- Support different emulation types:
  - Dynamips: Cisco IOS images
  - QEMU/KVM: Virtual machines (IOSv, Junos, etc.)
  - Docker: Containerized appliances
  - VPCS: Lightweight virtual PCs
  - VirtualBox/VMware: Desktop VMs

**Communication Flow:**
GUI → Controller → Compute → Device
                ↓
            WebSocket for real-time updates""",
                "related_topics": ["compute", "templates", "console"]
            },
            
            "projects": {
                "title": "Working with Projects",
                "content": """Projects in GNS3 contain all the elements of a network topology:

**Project Structure:**
- Topology: Nodes, links, and their configurations
- Device configurations: Stored configs for each device
- Snapshots: Point-in-time saves of the entire project
- Drawings: Shapes, text, and images on the canvas

**Project Operations:**
- Create new project: File → New blank project
- Open project: File → Open project
- Save: Automatically saved, or File → Save project as
- Export: File → Export portable project
- Import: File → Import portable project

**Best Practices:**
1. Use descriptive project names
2. Create snapshots before major changes
3. Organize devices logically on the canvas
4. Add notes and labels for documentation
5. Export projects for backup or sharing""",
                "related_topics": ["snapshots", "nodes", "links"]
            },
            
            "templates": {
                "title": "Device Templates",
                "content": """Templates define the device types you can create in GNS3:

**Template Types:**
- **Routers**: Cisco IOS, IOSv, Juniper, VyOS, etc.
- **Switches**: IOSvL2, Open vSwitch, etc.
- **End Devices**: VPCS, Docker hosts, VMs
- **Security**: Firewalls, IDS/IPS appliances

**Using Templates:**
1. Check available templates: read_available_templates
2. Note which are 'available: true' (compute online)
3. Create nodes using template names

**Template Availability:**
- Templates require a compute server to run
- 'available: true' = compute is connected
- 'available: false' = compute is offline
- Use read_computes to check compute status

**Adding New Templates:**
- Go to Edit → Preferences
- Navigate to the device category
- Add new template with required settings
- Import appliances from GNS3 Marketplace""",
                "related_topics": ["compute", "nodes", "architecture"]
            },
            
            "compute": {
                "title": "Compute Servers",
                "content": """Compute servers run the actual device emulations:

**Types of Compute:**
- **Local Server**: Runs on your machine
- **Remote Servers**: Dedicated GNS3 servers
- **GNS3 VM**: Recommended for Windows/Mac

**Checking Compute Status:**
Use read_computes to see:
- Server name and host
- Connection status (connected/offline)
- Which templates are associated

**Common Issues:**
1. Compute offline: Start the GNS3 server/VM
2. Connection refused: Check firewall settings
3. Template unavailable: Compute for that template is offline

**Remote Compute Setup:**
1. Install GNS3 server on remote machine
2. Configure controller to connect to it
3. Add credentials in Edit → Preferences → Server""",
                "related_topics": ["templates", "architecture"]
            },
            
            "console": {
                "title": "Console Connections",
                "content": """Console access allows you to configure devices:

**Connection Methods:**
- Telnet: Default for most devices
- SSH: For devices configured with SSH
- VNC: For graphical interfaces
- Serial: For serial console access

**Using Console Tools:**
1. connect_console: Establish console session
2. detect_device_os: Identify the device OS
3. run_command: Execute single commands
4. configure_device: Send configuration commands
5. disconnect_console: Close the session

**Supported Operating Systems:**
- Cisco IOS/IOS-XE/NX-OS
- Juniper JunOS
- Arista EOS
- MikroTik RouterOS
- VyOS
- Linux
- VPCS

**Tips:**
- Device must be started before connecting
- OS is auto-detected for command translation
- Use run_show_command for paged output
- Save config after changes with save_config""",
                "related_topics": ["nodes", "architecture"]
            },
            
            "snapshots": {
                "title": "Project Snapshots",
                "content": """Snapshots capture the complete state of a project:

**What's Saved:**
- Device configurations
- Topology layout
- Link states
- Running configs (if devices are on)

**Using Snapshots:**
- Create: Edit → Manage snapshots → Create
- Restore: Select snapshot and click Restore
- Delete: Remove old snapshots to save space

**Best Practices:**
1. Snapshot before major changes
2. Name snapshots descriptively
3. Snapshot working configs before experiments
4. Use for testing different configurations

**Note:** Snapshots can be large if devices have large disk images.""",
                "related_topics": ["projects"]
            },
            
            "links": {
                "title": "Connecting Devices",
                "content": """Links connect ports between devices:

**Link Types:**
- Ethernet: Standard network connections
- Serial: WAN simulation (requires serial ports)

**Creating Links:**
Use create_link with:
- source_node: Name of first device
- source_port: Port on first device
- dest_node: Name of second device  
- dest_port: Port on second device

**Finding Available Ports:**
Use read_topology to see:
- All ports on each device
- Which ports are already connected
- Short names (e.g., 'Gi0/0' vs 'GigabitEthernet0/0')

**Link Operations:**
- Create: create_link
- Delete: delete_link
- Capture: Right-click → Start capture (in GUI)

**Troubleshooting:**
- Port not found: Check exact port name
- Port in use: Port already has a connection
- Link down: Device may need to be started""",
                "related_topics": ["nodes", "topology"]
            },
            
            "nodes": {
                "title": "Working with Devices",
                "content": """Nodes represent network devices in your topology:

**Node Types:**
- Routers: Layer 3 forwarding
- Switches: Layer 2 forwarding
- End Devices: Hosts, servers, clients
- Cloud: Connection to real networks

**Node Operations:**
- create_node: Add a new device
- delete_node: Remove a device (and its links)
- start_node: Power on a device
- stop_node: Power off a device
- read_topology: See all nodes and their status

**Node States:**
- stopped: Device is powered off
- started: Device is running
- suspended: Device is paused

**Node Positioning:**
Specify x, y coordinates when creating:
- Canvas center is approximately (0, 0)
- Positive x moves right
- Positive y moves down
- Use consistent spacing (e.g., 150 pixels apart)

**Naming Conventions:**
- Routers: R1, R2, CoreRouter, etc.
- Switches: SW1, SW2, Access-SW1, etc.
- Hosts: PC1, Server1, Client1, etc.""",
                "related_topics": ["templates", "links", "console"]
            }
        }
        
        # Find matching topic
        content = help_content.get(topic)
        
        if not content:
            # Try partial match
            for key, value in help_content.items():
                if topic in key or key in topic:
                    content = value
                    break
        
        if not content:
            return {
                "success": False,
                "error": f"Topic '{topic}' not found",
                "available_topics": list(help_content.keys()),
                "suggestion": "Try one of the available topics listed above"
            }
        
        return {
            "success": True,
            "topic": topic,
            "title": content["title"],
            "content": content["content"],
            "related_topics": content.get("related_topics", [])
        }
    
    def _handle_explain_concept(self, params: Dict) -> Dict:
        """
        Explain a networking or GNS3 concept
        """
        concept = params.get("concept", "").lower()
        depth = params.get("depth", "standard")
        
        concepts = {
            "ospf": {
                "brief": "OSPF (Open Shortest Path First) is a link-state routing protocol that uses Dijkstra's algorithm to find the shortest path to each destination.",
                "standard": """**OSPF (Open Shortest Path First)**

OSPF is an interior gateway protocol (IGP) used within a single autonomous system.

**Key Characteristics:**
- Link-state protocol: Routers share complete topology information
- Uses Dijkstra's SPF algorithm to calculate shortest paths
- Fast convergence compared to distance-vector protocols
- Classless: Supports VLSM and CIDR
- Administrative Distance: 110

**OSPF Concepts:**
- **Areas**: Divide network into logical sections (Area 0 is the backbone)
- **Router ID**: Unique identifier, usually a loopback IP
- **LSAs**: Link State Advertisements - describe router and link info
- **Hello Protocol**: Discovers and maintains neighbor relationships

**Neighbor States:**
Down → Init → 2-Way → ExStart → Exchange → Loading → Full

**Basic Configuration (Cisco):**
```
router ospf 1
 router-id 1.1.1.1
 network 10.0.0.0 0.255.255.255 area 0
```""",
                "detailed": """**OSPF (Open Shortest Path First) - Detailed**

OSPF is defined in RFC 2328 (OSPFv2 for IPv4) and RFC 5340 (OSPFv3 for IPv6).

**Protocol Characteristics:**
- Protocol number: 89
- Multicast addresses: 224.0.0.5 (AllSPFRouters), 224.0.0.6 (AllDRouters)
- Uses areas for scalability
- Supports authentication (MD5 or SHA)

**OSPF Packet Types:**
1. Hello: Neighbor discovery and keepalive
2. DBD (Database Description): Summary of LSDB
3. LSR (Link State Request): Request specific LSAs
4. LSU (Link State Update): Send requested LSAs
5. LSAck: Acknowledge LSAs

**LSA Types:**
- Type 1 (Router LSA): Originated by all routers
- Type 2 (Network LSA): Originated by DR
- Type 3 (Summary LSA): ABR creates for inter-area routes
- Type 4 (ASBR Summary): Points to ASBR
- Type 5 (External LSA): External routes from ASBR
- Type 7 (NSSA External): External routes in NSSA areas

**Area Types:**
- Backbone (Area 0): All areas connect to this
- Standard: Accepts all LSA types
- Stub: No Type 5 LSAs, default route instead
- Totally Stubby: No Type 3, 4, 5 LSAs
- NSSA: Allows external routes via Type 7
- Totally NSSA: NSSA + no Type 3 LSAs

**DR/BDR Election:**
- Occurs on broadcast/NBMA networks
- Based on priority (default 1), then Router ID
- Priority 0 = never becomes DR

**Cost Calculation:**
Cost = Reference Bandwidth / Interface Bandwidth
Default reference: 100 Mbps (Cisco)

**Timers:**
- Hello: 10 seconds (broadcast), 30 seconds (NBMA)
- Dead: 4x Hello interval
- LSA Refresh: 30 minutes

**Configuration Examples:**
```
! Basic OSPF
router ospf 1
 router-id 1.1.1.1
 network 0.0.0.0 255.255.255.255 area 0
 passive-interface default
 no passive-interface GigabitEthernet0/0

! OSPF with areas
router ospf 1
 network 10.0.12.0 0.0.0.3 area 0
 network 10.1.0.0 0.0.255.255 area 1
 area 1 stub

! Interface-level OSPF
interface GigabitEthernet0/0
 ip ospf 1 area 0
 ip ospf cost 10
 ip ospf hello-interval 5
```"""
            },
            
            "bgp": {
                "brief": "BGP (Border Gateway Protocol) is the routing protocol used between autonomous systems on the Internet. It's a path-vector protocol.",
                "standard": """**BGP (Border Gateway Protocol)**

BGP is the routing protocol that makes the Internet work, exchanging routes between autonomous systems (AS).

**Key Characteristics:**
- Path-vector protocol
- Uses TCP port 179
- Administrative Distance: eBGP=20, iBGP=200
- Classless: Supports CIDR

**BGP Types:**
- **eBGP**: Between different autonomous systems
- **iBGP**: Within the same autonomous system

**BGP Attributes:**
1. Weight (Cisco-specific, local)
2. Local Preference (within AS)
3. Originate (locally originated routes preferred)
4. AS Path (shorter path preferred)
5. Origin (IGP < EGP < Incomplete)
6. MED (Multi-Exit Discriminator)
7. eBGP over iBGP
8. Lowest IGP cost to next-hop
9. Oldest route
10. Lowest Router ID

**BGP States:**
Idle → Connect → Active → OpenSent → OpenConfirm → Established

**Basic Configuration:**
```
router bgp 65001
 bgp router-id 1.1.1.1
 neighbor 10.0.12.2 remote-as 65002
 network 1.1.1.1 mask 255.255.255.255
```""",
                "detailed": """**BGP (Border Gateway Protocol) - Detailed**

BGP version 4 is defined in RFC 4271. It's the only viable exterior gateway protocol for the Internet.

**Protocol Characteristics:**
- Uses TCP port 179
- Incremental updates (no periodic full updates)
- Hold time: 180 seconds (default)
- Keepalive: 60 seconds (default)

**Message Types:**
1. OPEN: Establish session, negotiate parameters
2. UPDATE: Advertise/withdraw routes
3. KEEPALIVE: Session maintenance
4. NOTIFICATION: Error reporting

**Path Attributes:**
Well-known Mandatory:
- ORIGIN: How route was learned (i=IGP, e=EGP, ?=incomplete)
- AS_PATH: List of ASes route has traversed
- NEXT_HOP: IP address to reach destination

Well-known Discretionary:
- LOCAL_PREF: Prefer routes within AS (higher=better, default=100)
- ATOMIC_AGGREGATE: Indicates aggregation occurred

Optional Transitive:
- AGGREGATOR: AS and router ID of aggregator
- COMMUNITY: Route tagging for policy

Optional Non-Transitive:
- MED: Influence inbound traffic (lower=better)
- ORIGINATOR_ID: Route reflector loop prevention
- CLUSTER_LIST: Route reflector cluster path

**iBGP Considerations:**
- Full mesh required (or use route reflectors/confederations)
- Next-hop doesn't change by default
- Need next-hop-self or IGP reachability

**Route Reflectors:**
- Eliminate iBGP full mesh requirement
- Clients peer with RR only
- ORIGINATOR_ID and CLUSTER_LIST prevent loops

**Configuration Examples:**
```
! eBGP peering
router bgp 65001
 neighbor 10.0.12.2 remote-as 65002
 neighbor 10.0.12.2 description TO_AS65002
 neighbor 10.0.12.2 password secretkey
 
! iBGP with loopback
router bgp 65001
 neighbor 2.2.2.2 remote-as 65001
 neighbor 2.2.2.2 update-source Loopback0
 neighbor 2.2.2.2 next-hop-self

! Route reflector
router bgp 65001
 neighbor 2.2.2.2 route-reflector-client
 
! Communities
ip community-list 1 permit 65001:100
route-map SET_COMMUNITY permit 10
 set community 65001:100
```"""
            },
            
            "vlan": {
                "brief": "VLANs (Virtual LANs) divide a physical switch into multiple logical broadcast domains, improving security and reducing broadcast traffic.",
                "standard": """**VLANs (Virtual Local Area Networks)**

VLANs logically segment a switch into separate broadcast domains.

**Benefits:**
- Security: Isolate traffic between departments
- Performance: Reduce broadcast domains
- Flexibility: Group users logically, not physically
- Cost: Use one switch for multiple networks

**VLAN Types:**
- Data VLAN: Regular user traffic
- Voice VLAN: VoIP traffic
- Management VLAN: Switch management access
- Native VLAN: Untagged traffic on trunks

**Key Concepts:**
- **Access Port**: Belongs to one VLAN, for end devices
- **Trunk Port**: Carries multiple VLANs, between switches
- **802.1Q**: Standard trunking protocol (4-byte tag)

**Configuration (Cisco):**
```
! Create VLANs
vlan 10
 name Sales
vlan 20
 name Engineering

! Access port
interface GigabitEthernet0/1
 switchport mode access
 switchport access vlan 10

! Trunk port
interface GigabitEthernet0/0
 switchport trunk encapsulation dot1q
 switchport mode trunk
 switchport trunk allowed vlan 10,20
```""",
                "detailed": """**VLANs - Detailed Technical Reference**

**802.1Q Frame Format:**
- 4-byte tag inserted after source MAC
- TPID (Tag Protocol ID): 0x8100
- PCP (Priority Code Point): 3 bits for QoS
- DEI (Drop Eligible Indicator): 1 bit
- VID (VLAN ID): 12 bits (1-4094)

**VLAN Ranges:**
- 1-1005: Normal range (stored in vlan.dat)
- 1006-4094: Extended range (requires VTP transparent or off)

**Special VLANs:**
- VLAN 1: Default, cannot be deleted
- VLAN 1002-1005: Token Ring/FDDI (legacy)
- Native VLAN: Default is 1 (should be changed)

**VTP (VLAN Trunking Protocol):**
- Server: Create/modify/delete VLANs, advertise
- Client: Receive updates, cannot modify
- Transparent: Pass updates but don't participate
- Off: No VTP (recommended for most cases)

**DTP (Dynamic Trunking Protocol):**
- Dynamic Auto: Passive, becomes trunk if neighbor is desirable/trunk
- Dynamic Desirable: Active, initiates trunking
- Trunk: Always trunk
- Access: Always access

**Inter-VLAN Routing Options:**
1. Router-on-a-Stick: Subinterfaces on router
2. Layer 3 Switch: SVIs (Switch Virtual Interfaces)
3. External Router: Physical interface per VLAN

**Configuration Examples:**
```
! Layer 3 switch with SVIs
ip routing
vlan 10
interface Vlan10
 ip address 192.168.10.1 255.255.255.0
 no shutdown

! Router-on-a-Stick
interface GigabitEthernet0/0.10
 encapsulation dot1Q 10
 ip address 192.168.10.1 255.255.255.0

! Voice VLAN
interface GigabitEthernet0/1
 switchport mode access
 switchport access vlan 10
 switchport voice vlan 100

! Trunk with native VLAN
interface GigabitEthernet0/0
 switchport trunk encapsulation dot1q
 switchport mode trunk
 switchport trunk native vlan 999
 switchport trunk allowed vlan 10,20,30
```"""
            },
            
            "subnetting": {
                "brief": "Subnetting divides a large network into smaller networks, improving efficiency and security by creating logical boundaries.",
                "standard": """**IP Subnetting**

Subnetting divides networks into smaller, more manageable pieces.

**Key Concepts:**
- Subnet Mask: Defines network vs host portion
- Network Address: First address in subnet (all host bits = 0)
- Broadcast Address: Last address (all host bits = 1)
- Usable Hosts: Total addresses - 2 (network + broadcast)

**Common Subnet Masks:**
| CIDR | Mask | Hosts | Use Case |
|------|------|-------|----------|
| /30 | 255.255.255.252 | 2 | Point-to-point |
| /29 | 255.255.255.248 | 6 | Small DMZ |
| /28 | 255.255.255.240 | 14 | Small subnet |
| /27 | 255.255.255.224 | 30 | Small LAN |
| /26 | 255.255.255.192 | 62 | Medium subnet |
| /25 | 255.255.255.128 | 126 | Half of /24 |
| /24 | 255.255.255.0 | 254 | Standard LAN |
| /16 | 255.255.0.0 | 65,534 | Large network |

**Quick Calculation (for /24 and smaller):**
- Subtract CIDR from 32 = host bits
- 2^(host bits) - 2 = usable hosts
- 256 - last octet of mask = block size

**Example /28 (255.255.255.240):**
- Block size: 256 - 240 = 16
- Subnets: .0-.15, .16-.31, .32-.47, etc.
- First usable: .1, .17, .33, etc.
- Last usable: .14, .30, .46, etc.
- Broadcast: .15, .31, .47, etc.""",
                "detailed": """**IP Subnetting - Detailed Reference**

**Binary Foundation:**
- IP addresses are 32 bits
- Each octet = 8 bits (0-255)
- Subnet mask: 1s = network, 0s = hosts

**Powers of 2:**
| Power | Value | Hosts (/32-n) |
|-------|-------|---------------|
| 2^0 | 1 | /32 (host) |
| 2^1 | 2 | /31 (point-to-point) |
| 2^2 | 4 | /30 (2 usable) |
| 2^3 | 8 | /29 (6 usable) |
| 2^4 | 16 | /28 (14 usable) |
| 2^5 | 32 | /27 (30 usable) |
| 2^6 | 64 | /26 (62 usable) |
| 2^7 | 128 | /25 (126 usable) |
| 2^8 | 256 | /24 (254 usable) |

**Subnetting Process:**
1. Determine required hosts per subnet
2. Find smallest power of 2 that accommodates
3. Calculate CIDR notation
4. Determine subnet boundaries

**Example - Subnet 10.0.0.0/8 for 1000 hosts each:**
1. 2^10 = 1024 (need 10 host bits)
2. 32 - 10 = /22
3. Mask: 255.255.252.0
4. Block size: 256 * 4 = 1024 (in 3rd octet)
5. Subnets: 10.0.0.0/22, 10.0.4.0/22, 10.0.8.0/22...

**VLSM (Variable Length Subnet Masking):**
Use different subnet sizes in same network:
```
10.0.0.0/22    - Main LAN (1022 hosts)
10.0.4.0/24    - Branch A (254 hosts)
10.0.5.0/25    - Branch B (126 hosts)
10.0.5.128/30  - WAN link (2 hosts)
```

**Private Address Ranges:**
- 10.0.0.0/8 (10.0.0.0 - 10.255.255.255)
- 172.16.0.0/12 (172.16.0.0 - 172.31.255.255)
- 192.168.0.0/16 (192.168.0.0 - 192.168.255.255)

**Special Addresses:**
- 127.0.0.0/8: Loopback
- 169.254.0.0/16: Link-local (APIPA)
- 224.0.0.0/4: Multicast
- 255.255.255.255: Limited broadcast"""
            },
            
            "nat": {
                "brief": "NAT (Network Address Translation) translates private IP addresses to public addresses, enabling Internet connectivity and hiding internal networks.",
                "standard": """**NAT (Network Address Translation)**

NAT translates between private and public IP addresses.

**NAT Types:**
- **Static NAT**: One-to-one mapping (inside to outside)
- **Dynamic NAT**: Pool of public addresses
- **PAT/NAT Overload**: Many-to-one using ports

**Terms:**
- Inside Local: Private IP on internal network
- Inside Global: Public IP representing internal host
- Outside Local: How external host appears inside
- Outside Global: Actual public IP of external host

**Common Use Cases:**
- Internet access for private networks
- Hide internal network structure
- Run servers on private addresses

**Configuration (Cisco):**
```
! PAT (most common)
interface GigabitEthernet0/0
 ip nat inside
!
interface GigabitEthernet0/1
 ip nat outside
!
access-list 1 permit 192.168.0.0 0.0.255.255
ip nat inside source list 1 interface Gi0/1 overload

! Static NAT
ip nat inside source static 192.168.1.10 203.0.113.10
```

**Verification:**
- show ip nat translations
- show ip nat statistics
- debug ip nat""",
                "detailed": """**NAT - Detailed Technical Reference**

**NAT Address Types:**
- Inside Local: 192.168.1.10 (private host)
- Inside Global: 203.0.113.50 (host's public IP)
- Outside Local: 203.0.113.100 (external from inside view)
- Outside Global: 203.0.113.100 (external host's real IP)

**NAT Operation:**
1. Inside-to-Outside: Source address translated
2. Outside-to-Inside: Destination address translated
3. NAT table maintains translations

**PAT Port Allocation:**
- Source ports 1-511: Preserved if available
- Ports 512-1023: Rotated from group
- Ports 1024-65535: Random from group
- Same inside host reuses port if available

**Configuration Examples:**
```
! PAT with interface
ip nat inside source list 1 interface Gi0/1 overload
access-list 1 permit 10.0.0.0 0.255.255.255

! Dynamic NAT with pool
ip nat pool PUBLIC 203.0.113.10 203.0.113.20 netmask 255.255.255.0
ip nat inside source list 1 pool PUBLIC

! Static NAT
ip nat inside source static 192.168.1.10 203.0.113.10

! Port forwarding
ip nat inside source static tcp 192.168.1.10 80 203.0.113.1 80

! Static NAT with route-map (policy NAT)
route-map NAT-MAP permit 10
 match ip address 100
ip nat inside source static 192.168.1.10 203.0.113.10 route-map NAT-MAP

! NAT Virtual Interface (NVI)
interface GigabitEthernet0/0
 ip nat enable
ip nat source list 1 interface Gi0/1 overload
```

**NAT Troubleshooting:**
```
show ip nat translations
show ip nat statistics
debug ip nat
clear ip nat translation *
```

**NAT Limitations:**
- Breaks end-to-end connectivity
- Issues with embedded IPs (SIP, FTP)
- Increases processing overhead
- Complicates troubleshooting
- Some protocols need ALG support"""
            },
            
            "stp": {
                "brief": "STP (Spanning Tree Protocol) prevents loops in Layer 2 networks by blocking redundant paths while keeping them available for failover.",
                "standard": """**STP (Spanning Tree Protocol)**

STP prevents Layer 2 loops while maintaining redundancy.

**How It Works:**
1. Elect Root Bridge (lowest Bridge ID)
2. Calculate path costs to root
3. Select Root Ports (best path to root)
4. Select Designated Ports (one per segment)
5. Block remaining ports

**Port States (802.1D):**
- Blocking: Not forwarding, learning
- Listening: Transitioning, listening for BPDUs
- Learning: Learning MACs, not forwarding
- Forwarding: Normal operation
- Disabled: Administratively down

**Convergence Times:**
- Max Age: 20 seconds
- Forward Delay: 15 seconds (x2 for listening→learning→forwarding)
- Total: ~50 seconds for failover

**Rapid STP (802.1w):**
- Converges in seconds
- Edge ports forward immediately
- Alternate ports ready for failover

**Configuration:**
```
! Set root bridge
spanning-tree vlan 1 root primary
! or
spanning-tree vlan 1 priority 4096

! PortFast for access ports
interface range GigabitEthernet0/1-24
 spanning-tree portfast

! BPDU Guard
spanning-tree portfast bpduguard default
```""",
                "detailed": """**Spanning Tree Protocol - Detailed**

**STP Variants:**
- 802.1D: Original STP (50 second convergence)
- PVST+: Cisco per-VLAN STP
- 802.1w (RSTP): Rapid STP (seconds convergence)
- 802.1s (MST): Multiple Spanning Tree (region-based)
- Rapid PVST+: Cisco RSTP per-VLAN

**Bridge ID (8 bytes):**
- Priority: 4 bits (4096 increments)
- Extended System ID: 12 bits (VLAN number)
- MAC Address: 6 bytes

**Path Cost (802.1D-2004):**
| Speed | Cost |
|-------|------|
| 10 Mbps | 100 |
| 100 Mbps | 19 |
| 1 Gbps | 4 |
| 10 Gbps | 2 |

**RSTP Port Roles:**
- Root Port: Best path to root
- Designated Port: Best port for segment
- Alternate Port: Backup to root port
- Backup Port: Backup to designated port

**RSTP Port States:**
- Discarding: Blocking + Listening
- Learning: Learning MACs
- Forwarding: Normal operation

**BPDU Fields:**
- Protocol ID, Version, Type
- Flags (TC, TCA)
- Root Bridge ID, Root Path Cost
- Sender Bridge ID, Port ID
- Timers (Message Age, Max Age, Hello, Forward Delay)

**Configuration Examples:**
```
! Root bridge
spanning-tree mode rapid-pvst
spanning-tree vlan 1-100 root primary
spanning-tree vlan 101-200 root secondary

! Fine-tune priority
spanning-tree vlan 10 priority 8192

! Port priority (tie-breaker)
interface GigabitEthernet0/1
 spanning-tree port-priority 64

! Cost manipulation
interface GigabitEthernet0/1
 spanning-tree cost 10

! RSTP edge port (PortFast)
interface GigabitEthernet0/1
 spanning-tree portfast edge

! Protection features
spanning-tree portfast bpduguard default
interface GigabitEthernet0/1
 spanning-tree bpdufilter enable
 spanning-tree rootguard
 spanning-tree loopguard

! MST
spanning-tree mode mst
spanning-tree mst configuration
 name REGION1
 revision 1
 instance 1 vlan 10-50
 instance 2 vlan 51-100
```"""
            },
            
            "acl": {
                "brief": "ACLs (Access Control Lists) filter traffic based on source/destination addresses, protocols, and ports for security and traffic control.",
                "standard": """**ACLs (Access Control Lists)**

ACLs filter traffic to control access and improve security.

**ACL Types:**
- **Standard ACL**: Filter by source IP only (1-99, 1300-1999)
- **Extended ACL**: Filter by source, destination, protocol, ports (100-199, 2000-2699)

**Key Rules:**
- Processed top-to-bottom
- First match wins
- Implicit deny all at end
- One ACL per interface, per direction

**Wildcard Masks:**
- 0 = must match
- 255 = ignore
- 0.0.0.255 = /24 (match first 3 octets)
- 0.0.0.0 = host (exact match)

**Standard ACL Example:**
```
access-list 10 permit 192.168.1.0 0.0.0.255
access-list 10 deny any
!
interface GigabitEthernet0/0
 ip access-group 10 in
```

**Extended ACL Example:**
```
ip access-list extended WEBSERVER
 permit tcp any host 192.168.1.10 eq 80
 permit tcp any host 192.168.1.10 eq 443
 deny ip any any
!
interface GigabitEthernet0/0
 ip access-group WEBSERVER in
```

**Verification:**
- show access-lists
- show ip interface (shows applied ACLs)""",
                "detailed": """**Access Control Lists - Detailed Reference**

**ACL Number Ranges:**
- 1-99: Standard IP
- 100-199: Extended IP
- 200-299: Protocol type-code
- 300-399: DECnet
- 600-699: Appletalk
- 700-799: MAC address
- 800-899: IPX standard
- 900-999: IPX extended
- 1000-1099: IPX SAP
- 1100-1199: Extended MAC
- 1300-1999: Standard IP (expanded)
- 2000-2699: Extended IP (expanded)

**Extended ACL Syntax:**
```
permit/deny protocol source [port] dest [port] [options]

Protocols: ip, tcp, udp, icmp, eigrp, ospf, gre, etc.
Ports: eq, lt, gt, neq, range
Options: established, log, log-input, time-range
```

**Common Port Numbers:**
- 20-21: FTP
- 22: SSH
- 23: Telnet
- 25: SMTP
- 53: DNS
- 67-68: DHCP
- 80: HTTP
- 110: POP3
- 143: IMAP
- 443: HTTPS
- 3389: RDP

**ACL Best Practices:**
1. Put extended ACLs close to source
2. Put standard ACLs close to destination
3. Most specific entries first
4. Use named ACLs for clarity
5. Document with remarks
6. Test in lab before production

**Configuration Examples:**
```
! Named extended ACL with remarks
ip access-list extended INTERNET-FILTER
 remark Allow established connections back
 permit tcp any any established
 remark Allow outbound web
 permit tcp 192.168.0.0 0.0.255.255 any eq 80
 permit tcp 192.168.0.0 0.0.255.255 any eq 443
 remark Allow DNS
 permit udp 192.168.0.0 0.0.255.255 any eq 53
 remark Allow ICMP
 permit icmp any any echo
 permit icmp any any echo-reply
 remark Deny all else
 deny ip any any log

! Time-based ACL
time-range BUSINESS-HOURS
 periodic weekdays 8:00 to 18:00
!
ip access-list extended TIME-ACL
 permit tcp any any eq 80 time-range BUSINESS-HOURS
 deny tcp any any eq 80

! Object groups (reduces ACL lines)
object-group network INTERNAL
 host 192.168.1.10
 192.168.2.0 255.255.255.0
object-group service WEB tcp
 eq 80
 eq 443
!
ip access-list extended OBJ-ACL
 permit object-group WEB any object-group INTERNAL
```

**Troubleshooting:**
```
show access-lists
show access-lists 100
show ip access-lists
show ip interface brief
debug ip packet 100 detail
```"""
            }
        }
        
        content = concepts.get(concept)
        
        if not content:
            # Try partial match
            for key, value in concepts.items():
                if concept in key or key in concept:
                    content = value
                    concept = key
                    break
        
        if not content:
            return {
                "success": False,
                "error": f"Concept '{concept}' not found in knowledge base",
                "available_concepts": list(concepts.keys()),
                "suggestion": "Try one of the available concepts, or ask a specific question"
            }
        
        explanation = content.get(depth, content.get("standard"))
        
        return {
            "success": True,
            "concept": concept,
            "depth": depth,
            "explanation": explanation
        }
    
    def _handle_get_workflow_guide(self, params: Dict) -> Dict:
        """
        Get step-by-step guidance for common workflows
        """
        workflow = params.get("workflow", "").lower()
        
        workflows = {
            "build_basic_topology": {
                "title": "Building a Basic Network Topology",
                "steps": [
                    {
                        "step": 1,
                        "action": "Check available templates",
                        "tool": "read_available_templates",
                        "description": "See what device types you can create"
                    },
                    {
                        "step": 2,
                        "action": "Plan your topology",
                        "description": "Decide on device names, positions, and connections. Example: R1 at (-100, 0), R2 at (100, 0)"
                    },
                    {
                        "step": 3,
                        "action": "Create devices",
                        "tool": "create_node",
                        "description": "Create each device with template_name, name, x, y"
                    },
                    {
                        "step": 4,
                        "action": "Read topology to see ports",
                        "tool": "read_topology",
                        "description": "Get the list of available ports on each device"
                    },
                    {
                        "step": 5,
                        "action": "Create links",
                        "tool": "create_link",
                        "description": "Connect devices using their available ports"
                    },
                    {
                        "step": 6,
                        "action": "Start all devices",
                        "tool": "start_all_nodes",
                        "description": "Power on all devices"
                    },
                    {
                        "step": 7,
                        "action": "Wait for boot",
                        "description": "Allow 30-60 seconds for devices to fully boot"
                    },
                    {
                        "step": 8,
                        "action": "Configure devices",
                        "tool": "configure_device",
                        "description": "Connect to console and send configuration commands"
                    }
                ]
            },
            
            "configure_ospf": {
                "title": "Configuring OSPF Routing",
                "steps": [
                    {
                        "step": 1,
                        "action": "Plan IP addressing",
                        "description": "Assign /30 for point-to-point, /32 for loopbacks"
                    },
                    {
                        "step": 2,
                        "action": "Configure interfaces",
                        "commands": [
                            "interface GigabitEthernet0/0",
                            "ip address 10.0.12.1 255.255.255.252",
                            "no shutdown",
                            "interface Loopback0",
                            "ip address 1.1.1.1 255.255.255.255"
                        ]
                    },
                    {
                        "step": 3,
                        "action": "Enable OSPF",
                        "commands": [
                            "router ospf 1",
                            "router-id 1.1.1.1",
                            "network 0.0.0.0 255.255.255.255 area 0"
                        ]
                    },
                    {
                        "step": 4,
                        "action": "Wait for convergence",
                        "description": "Allow 10-30 seconds for OSPF neighbors to form"
                    },
                    {
                        "step": 5,
                        "action": "Verify OSPF neighbors",
                        "tool": "verify_ospf_neighbors",
                        "description": "Check that adjacencies are FULL"
                    },
                    {
                        "step": 6,
                        "action": "Verify routes",
                        "command": "show ip route ospf",
                        "description": "Confirm routes are learned via OSPF"
                    },
                    {
                        "step": 7,
                        "action": "Test connectivity",
                        "tool": "ping_test",
                        "description": "Ping between routers to verify connectivity"
                    }
                ]
            },
            
            "configure_bgp": {
                "title": "Configuring BGP Routing",
                "steps": [
                    {
                        "step": 1,
                        "action": "Plan AS numbers and peering",
                        "description": "Assign AS numbers (e.g., 65001, 65002). Decide eBGP vs iBGP."
                    },
                    {
                        "step": 2,
                        "action": "Configure interfaces and loopbacks",
                        "commands": [
                            "interface GigabitEthernet0/0",
                            "ip address 10.0.12.1 255.255.255.252",
                            "no shutdown",
                            "interface Loopback0",
                            "ip address 1.1.1.1 255.255.255.255"
                        ]
                    },
                    {
                        "step": 3,
                        "action": "Configure BGP",
                        "commands": [
                            "router bgp 65001",
                            "bgp router-id 1.1.1.1",
                            "neighbor 10.0.12.2 remote-as 65002",
                            "network 1.1.1.1 mask 255.255.255.255"
                        ]
                    },
                    {
                        "step": 4,
                        "action": "Wait for BGP establishment",
                        "description": "BGP can take 30-90 seconds to establish"
                    },
                    {
                        "step": 5,
                        "action": "Verify BGP neighbors",
                        "tool": "verify_bgp_neighbors",
                        "description": "Check that state shows 'Established'"
                    },
                    {
                        "step": 6,
                        "action": "Verify routes",
                        "command": "show ip bgp",
                        "description": "Confirm routes are in BGP table"
                    }
                ]
            },
            
            "configure_vlans": {
                "title": "Configuring VLANs",
                "steps": [
                    {
                        "step": 1,
                        "action": "Plan VLANs",
                        "description": "Decide VLAN IDs, names, and which ports go to each VLAN"
                    },
                    {
                        "step": 2,
                        "action": "Create VLANs",
                        "commands": [
                            "vlan 10",
                            "name Sales",
                            "vlan 20",
                            "name Engineering"
                        ]
                    },
                    {
                        "step": 3,
                        "action": "Configure access ports",
                        "commands": [
                            "interface GigabitEthernet0/1",
                            "switchport mode access",
                            "switchport access vlan 10",
                            "spanning-tree portfast"
                        ]
                    },
                    {
                        "step": 4,
                        "action": "Configure trunk ports",
                        "commands": [
                            "interface GigabitEthernet0/0",
                            "switchport trunk encapsulation dot1q",
                            "switchport mode trunk",
                            "switchport trunk allowed vlan 10,20"
                        ]
                    },
                    {
                        "step": 5,
                        "action": "Verify VLANs",
                        "command": "show vlan brief",
                        "description": "Confirm VLANs exist and ports are assigned"
                    },
                    {
                        "step": 6,
                        "action": "Verify trunks",
                        "command": "show interfaces trunk",
                        "description": "Confirm trunk is working and VLANs are allowed"
                    }
                ]
            },
            
            "troubleshoot_connectivity": {
                "title": "Troubleshooting Network Connectivity",
                "steps": [
                    {
                        "step": 1,
                        "action": "Check physical layer",
                        "tool": "check_interface_status",
                        "description": "Verify interfaces are up/up"
                    },
                    {
                        "step": 2,
                        "action": "Check IP addressing",
                        "command": "show ip interface brief",
                        "description": "Verify IP addresses are correct"
                    },
                    {
                        "step": 3,
                        "action": "Test local connectivity",
                        "tool": "ping_test",
                        "description": "Ping directly connected neighbor"
                    },
                    {
                        "step": 4,
                        "action": "Check routing table",
                        "command": "show ip route",
                        "description": "Verify route to destination exists"
                    },
                    {
                        "step": 5,
                        "action": "Test path",
                        "tool": "traceroute",
                        "description": "Find where packets are being dropped"
                    },
                    {
                        "step": 6,
                        "action": "Check ACLs",
                        "command": "show access-lists",
                        "description": "See if ACLs are blocking traffic"
                    },
                    {
                        "step": 7,
                        "action": "Check routing protocols",
                        "tool": "verify_ospf_neighbors or verify_bgp_neighbors",
                        "description": "Verify routing protocol adjacencies"
                    }
                ]
            },
            
            "initial_device_setup": {
                "title": "Initial Device Configuration",
                "steps": [
                    {
                        "step": 1,
                        "action": "Set hostname",
                        "commands": ["hostname R1"]
                    },
                    {
                        "step": 2,
                        "action": "Disable DNS lookup",
                        "commands": ["no ip domain-lookup"],
                        "description": "Prevents delays from typos"
                    },
                    {
                        "step": 3,
                        "action": "Configure console",
                        "commands": [
                            "line console 0",
                            "logging synchronous",
                            "exec-timeout 0 0"
                        ]
                    },
                    {
                        "step": 4,
                        "action": "Configure VTY lines",
                        "commands": [
                            "line vty 0 4",
                            "login local",
                            "transport input ssh telnet"
                        ]
                    },
                    {
                        "step": 5,
                        "action": "Create loopback",
                        "commands": [
                            "interface Loopback0",
                            "ip address 1.1.1.1 255.255.255.255"
                        ]
                    },
                    {
                        "step": 6,
                        "action": "Save configuration",
                        "tool": "save_config"
                    }
                ]
            },
            
            "lab_best_practices": {
                "title": "GNS3 Lab Best Practices",
                "steps": [
                    {
                        "step": 1,
                        "action": "Plan before building",
                        "description": "Sketch topology, plan IP addresses, decide on protocols"
                    },
                    {
                        "step": 2,
                        "action": "Use consistent naming",
                        "description": "R1, R2, SW1, SW2, PC1, etc."
                    },
                    {
                        "step": 3,
                        "action": "Organize canvas",
                        "description": "Space devices ~150px apart, align in logical groups"
                    },
                    {
                        "step": 4,
                        "action": "Label your links",
                        "description": "Use interface descriptions or annotations"
                    },
                    {
                        "step": 5,
                        "action": "Configure loopbacks first",
                        "description": "Use for router IDs and management"
                    },
                    {
                        "step": 6,
                        "action": "Save often",
                        "description": "Save device configs and create snapshots"
                    },
                    {
                        "step": 7,
                        "action": "Document",
                        "description": "Add notes explaining IP scheme, AS numbers, etc."
                    },
                    {
                        "step": 8,
                        "action": "Test incrementally",
                        "description": "Verify each step before proceeding"
                    }
                ]
            }
        }
        
        guide = workflows.get(workflow)
        
        if not guide:
            # Try partial match
            for key, value in workflows.items():
                if workflow in key or key in workflow:
                    guide = value
                    workflow = key
                    break
        
        if not guide:
            return {
                "success": False,
                "error": f"Workflow '{workflow}' not found",
                "available_workflows": list(workflows.keys()),
                "suggestion": "Try one of the available workflows listed above"
            }
        
        return {
            "success": True,
            "workflow": workflow,
            "title": guide["title"],
            "steps": guide["steps"],
            "step_count": len(guide["steps"])
        }
    
    def _handle_get_troubleshooting_guide(self, params: Dict) -> Dict:
        """
        Get troubleshooting guidance for common issues
        """
        issue = params.get("issue", "").lower()
        context = params.get("context", "")
        
        guides = {
            "no_ping": {
                "title": "Troubleshooting: Cannot Ping",
                "symptoms": ["Ping times out", "Destination unreachable", "100% packet loss"],
                "checks": [
                    {
                        "order": 1,
                        "check": "Interface status",
                        "command": "show ip interface brief",
                        "look_for": "Interfaces should be up/up"
                    },
                    {
                        "order": 2,
                        "check": "IP addressing",
                        "command": "show ip interface brief",
                        "look_for": "Correct IP addresses assigned"
                    },
                    {
                        "order": 3,
                        "check": "Routing table",
                        "command": "show ip route",
                        "look_for": "Route to destination exists"
                    },
                    {
                        "order": 4,
                        "check": "ACLs",
                        "command": "show access-lists",
                        "look_for": "ICMP not being blocked"
                    },
                    {
                        "order": 5,
                        "check": "ARP table",
                        "command": "show arp",
                        "look_for": "MAC address for destination"
                    }
                ],
                "common_causes": [
                    "Interface not enabled (missing 'no shutdown')",
                    "Wrong IP address or subnet mask",
                    "Missing route to destination",
                    "ACL blocking ICMP",
                    "Device not started in GNS3"
                ]
            },
            
            "ospf_not_forming": {
                "title": "Troubleshooting: OSPF Neighbors Not Forming",
                "symptoms": ["No OSPF neighbors", "Stuck in INIT state", "No OSPF routes"],
                "checks": [
                    {
                        "order": 1,
                        "check": "OSPF is running",
                        "command": "show ip protocols",
                        "look_for": "OSPF in routing protocols list"
                    },
                    {
                        "order": 2,
                        "check": "Network statements",
                        "command": "show running-config | section router ospf",
                        "look_for": "Interfaces included in network statements"
                    },
                    {
                        "order": 3,
                        "check": "Interface in OSPF",
                        "command": "show ip ospf interface brief",
                        "look_for": "Interfaces showing in correct area"
                    },
                    {
                        "order": 4,
                        "check": "Hello/Dead timers",
                        "command": "show ip ospf interface",
                        "look_for": "Timers match on both sides"
                    },
                    {
                        "order": 5,
                        "check": "Area match",
                        "command": "show ip ospf interface",
                        "look_for": "Same area on both ends of link"
                    }
                ],
                "common_causes": [
                    "Mismatched Hello/Dead timers",
                    "Mismatched area IDs",
                    "Wrong network statement (wildcard mask issue)",
                    "Passive interface on wrong interface",
                    "MTU mismatch (causes ExStart state)"
                ]
            },
            
            "bgp_not_establishing": {
                "title": "Troubleshooting: BGP Session Not Establishing",
                "symptoms": ["BGP state Active or Idle", "No BGP routes learned"],
                "checks": [
                    {
                        "order": 1,
                        "check": "TCP connectivity",
                        "command": "ping <neighbor_ip>",
                        "look_for": "Can reach the neighbor"
                    },
                    {
                        "order": 2,
                        "check": "BGP configuration",
                        "command": "show running-config | section router bgp",
                        "look_for": "Correct neighbor IP and AS number"
                    },
                    {
                        "order": 3,
                        "check": "BGP summary",
                        "command": "show ip bgp summary",
                        "look_for": "State should be numeric (prefixes received)"
                    },
                    {
                        "order": 4,
                        "check": "Update source (for iBGP)",
                        "command": "show running-config | section router bgp",
                        "look_for": "update-source set to reachable interface"
                    }
                ],
                "common_causes": [
                    "Neighbor IP address incorrect",
                    "Wrong AS number configured",
                    "No route to eBGP peer (not directly connected)",
                    "iBGP: update-source not set to loopback",
                    "iBGP: No IGP route to peer's loopback"
                ]
            },
            
            "console_not_connecting": {
                "title": "Troubleshooting: Cannot Connect to Console",
                "symptoms": ["Console connection timeout", "Connection refused"],
                "checks": [
                    {
                        "order": 1,
                        "check": "Device status",
                        "tool": "read_topology",
                        "look_for": "Device status is 'started'"
                    },
                    {
                        "order": 2,
                        "check": "Start the device",
                        "tool": "start_node",
                        "description": "Device must be running to connect"
                    },
                    {
                        "order": 3,
                        "check": "Wait for boot",
                        "description": "Some devices take 30-60 seconds to fully boot"
                    },
                    {
                        "order": 4,
                        "check": "Console port",
                        "description": "Check console port in GNS3 node properties"
                    }
                ],
                "common_causes": [
                    "Device not started",
                    "Device still booting",
                    "Console port conflict",
                    "Telnet/SSH not enabled on device"
                ]
            },
            
            "device_not_starting": {
                "title": "Troubleshooting: Device Won't Start",
                "symptoms": ["Node fails to start", "Error on start", "Immediate stop after start"],
                "checks": [
                    {
                        "order": 1,
                        "check": "Compute server status",
                        "tool": "read_computes",
                        "look_for": "Compute server is connected"
                    },
                    {
                        "order": 2,
                        "check": "Template availability",
                        "tool": "read_available_templates",
                        "look_for": "Template shows available: true"
                    },
                    {
                        "order": 3,
                        "check": "Resource availability",
                        "description": "Check RAM and CPU on compute server"
                    },
                    {
                        "order": 4,
                        "check": "Image availability",
                        "description": "Verify IOS/QEMU image exists on compute"
                    }
                ],
                "common_causes": [
                    "Compute server not connected",
                    "IOS/QEMU image missing",
                    "Insufficient RAM on compute server",
                    "Disk space exhausted",
                    "Port conflicts"
                ]
            },
            
            "template_not_available": {
                "title": "Troubleshooting: Template Creation Fails",
                "symptoms": ["Cannot create node", "Template unavailable", "Compute server error"],
                "checks": [
                    {
                        "order": 1,
                        "check": "List all templates",
                        "tool": "read_available_templates",
                        "look_for": "Templates with available: true"
                    },
                    {
                        "order": 2,
                        "check": "Check compute status",
                        "tool": "read_computes",
                        "look_for": "All compute servers connected"
                    },
                    {
                        "order": 3,
                        "check": "Use available template",
                        "description": "Choose a template marked as available"
                    }
                ],
                "common_causes": [
                    "Compute server for template is offline",
                    "GNS3 VM not running",
                    "Network connectivity to remote compute",
                    "Template incorrectly configured"
                ],
                "solution": "Use read_available_templates to find templates that are currently available (compute connected)"
            },
            
            "compute_offline": {
                "title": "Troubleshooting: Compute Server Offline",
                "symptoms": ["Cannot create nodes", "Templates unavailable", "Compute disconnected"],
                "checks": [
                    {
                        "order": 1,
                        "check": "Compute status",
                        "tool": "read_computes",
                        "look_for": "Which computes are offline"
                    },
                    {
                        "order": 2,
                        "check": "GNS3 VM",
                        "description": "If using GNS3 VM, ensure it's running"
                    },
                    {
                        "order": 3,
                        "check": "Network",
                        "description": "Check network connectivity to compute"
                    },
                    {
                        "order": 4,
                        "check": "GNS3 Server",
                        "description": "Ensure GNS3 server is running on compute"
                    }
                ],
                "common_causes": [
                    "GNS3 VM not started",
                    "GNS3 server not running",
                    "Firewall blocking connection",
                    "Incorrect server address in preferences"
                ]
            }
        }
        
        guide = guides.get(issue)
        
        if not guide:
            # Try partial match
            for key, value in guides.items():
                if issue in key or key in issue:
                    guide = value
                    issue = key
                    break
        
        if not guide:
            return {
                "success": False,
                "error": f"Troubleshooting guide for '{issue}' not found",
                "available_guides": list(guides.keys()),
                "suggestion": "Try one of the available troubleshooting guides"
            }
        
        result = {
            "success": True,
            "issue": issue,
            "title": guide["title"],
            "symptoms": guide.get("symptoms", []),
            "checks": guide["checks"],
            "common_causes": guide["common_causes"]
        }
        
        if "solution" in guide:
            result["solution"] = guide["solution"]
        
        return result
    
    def _handle_get_configuration_example(self, params: Dict) -> Dict:
        """
        Get configuration examples for specific scenarios
        """
        scenario = params.get("scenario", "").lower()
        vendor = params.get("vendor", "cisco_ios").lower()
        
        # Configuration examples organized by scenario
        examples = {
            "basic_router": {
                "cisco_ios": """! Basic Router Configuration
hostname R1
!
no ip domain-lookup
!
line console 0
 logging synchronous
 exec-timeout 0 0
!
line vty 0 4
 login local
 transport input telnet ssh
!
interface Loopback0
 ip address 1.1.1.1 255.255.255.255
!
interface GigabitEthernet0/0
 description Link to LAN
 ip address 192.168.1.1 255.255.255.0
 no shutdown
!
end""",
                "juniper": """# Basic Router Configuration
set system host-name R1
set system services telnet
set system services ssh

set interfaces lo0 unit 0 family inet address 1.1.1.1/32
set interfaces ge-0/0/0 description "Link to LAN"
set interfaces ge-0/0/0 unit 0 family inet address 192.168.1.1/24

commit"""
            },
            
            "ospf_single_area": {
                "cisco_ios": """! OSPF Single Area Configuration
router ospf 1
 router-id 1.1.1.1
 network 10.0.0.0 0.255.255.255 area 0
 network 1.1.1.1 0.0.0.0 area 0
 passive-interface Loopback0
!
interface Loopback0
 ip ospf 1 area 0
!
interface GigabitEthernet0/0
 ip ospf 1 area 0
 ip ospf network point-to-point
!
end""",
                "juniper": """# OSPF Single Area Configuration
set protocols ospf area 0.0.0.0 interface lo0.0 passive
set protocols ospf area 0.0.0.0 interface ge-0/0/0.0

commit"""
            },
            
            "ospf_multi_area": {
                "cisco_ios": """! OSPF Multi-Area Configuration (ABR)
router ospf 1
 router-id 1.1.1.1
 ! Backbone area
 network 10.0.0.0 0.0.0.255 area 0
 ! Area 1
 network 10.1.0.0 0.0.255.255 area 1
 ! Summarization
 area 1 range 10.1.0.0 255.255.0.0
!
end"""
            },
            
            "ebgp": {
                "cisco_ios": """! eBGP Configuration
router bgp 65001
 bgp router-id 1.1.1.1
 bgp log-neighbor-changes
 !
 neighbor 10.0.12.2 remote-as 65002
 neighbor 10.0.12.2 description eBGP to AS65002
 !
 network 1.1.1.1 mask 255.255.255.255
 network 192.168.1.0 mask 255.255.255.0
!
end""",
                "juniper": """# eBGP Configuration
set routing-options router-id 1.1.1.1
set routing-options autonomous-system 65001

set protocols bgp group EBGP type external
set protocols bgp group EBGP peer-as 65002
set protocols bgp group EBGP neighbor 10.0.12.2

set policy-options policy-statement ADVERTISE term 1 from protocol direct
set policy-options policy-statement ADVERTISE term 1 then accept
set protocols bgp group EBGP export ADVERTISE

commit"""
            },
            
            "ibgp": {
                "cisco_ios": """! iBGP Configuration (using loopbacks)
router bgp 65001
 bgp router-id 1.1.1.1
 bgp log-neighbor-changes
 !
 neighbor 2.2.2.2 remote-as 65001
 neighbor 2.2.2.2 description iBGP to R2
 neighbor 2.2.2.2 update-source Loopback0
 neighbor 2.2.2.2 next-hop-self
 !
 network 1.1.1.1 mask 255.255.255.255
!
! Note: Requires IGP (OSPF/EIGRP) for loopback reachability
end"""
            },
            
            "vlan_setup": {
                "cisco_ios": """! VLAN Configuration
vlan 10
 name Sales
!
vlan 20
 name Engineering
!
vlan 30
 name Management
!
vlan 999
 name Native_VLAN
!
end"""
            },
            
            "trunk_port": {
                "cisco_ios": """! Trunk Port Configuration
interface GigabitEthernet0/0
 description Trunk to Core Switch
 switchport trunk encapsulation dot1q
 switchport mode trunk
 switchport trunk native vlan 999
 switchport trunk allowed vlan 10,20,30
 switchport nonegotiate
 no shutdown
!
end"""
            },
            
            "access_port": {
                "cisco_ios": """! Access Port Configuration
interface GigabitEthernet0/1
 description Access Port - Sales VLAN
 switchport mode access
 switchport access vlan 10
 switchport voice vlan 100
 spanning-tree portfast
 spanning-tree bpduguard enable
 no shutdown
!
end"""
            },
            
            "router_on_stick": {
                "cisco_ios": """! Router-on-a-Stick Configuration
interface GigabitEthernet0/0
 description Trunk to Switch
 no ip address
 no shutdown
!
interface GigabitEthernet0/0.10
 description Sales VLAN
 encapsulation dot1Q 10
 ip address 192.168.10.1 255.255.255.0
!
interface GigabitEthernet0/0.20
 description Engineering VLAN
 encapsulation dot1Q 20
 ip address 192.168.20.1 255.255.255.0
!
interface GigabitEthernet0/0.30
 description Management VLAN
 encapsulation dot1Q 30
 ip address 192.168.30.1 255.255.255.0
!
end"""
            },
            
            "standard_acl": {
                "cisco_ios": """! Standard ACL Example
! Permit only 192.168.1.0/24 network
access-list 10 remark Permit Sales LAN
access-list 10 permit 192.168.1.0 0.0.0.255
access-list 10 deny any log
!
interface GigabitEthernet0/1
 ip access-group 10 in
!
end"""
            },
            
            "extended_acl": {
                "cisco_ios": """! Extended ACL Example
ip access-list extended WEB-FILTER
 remark Allow HTTP and HTTPS to web server
 permit tcp any host 192.168.1.10 eq 80
 permit tcp any host 192.168.1.10 eq 443
 remark Allow established connections
 permit tcp any any established
 remark Allow ICMP for troubleshooting
 permit icmp any any echo
 permit icmp any any echo-reply
 remark Deny all other traffic
 deny ip any any log
!
interface GigabitEthernet0/0
 ip access-group WEB-FILTER in
!
end"""
            },
            
            "nat_pat": {
                "cisco_ios": """! NAT/PAT Configuration
! Define inside and outside interfaces
interface GigabitEthernet0/0
 description LAN - Inside
 ip address 192.168.1.1 255.255.255.0
 ip nat inside
 no shutdown
!
interface GigabitEthernet0/1
 description WAN - Outside
 ip address 203.0.113.1 255.255.255.0
 ip nat outside
 no shutdown
!
! Define traffic to NAT
access-list 1 permit 192.168.0.0 0.0.255.255
!
! Enable PAT (overload)
ip nat inside source list 1 interface GigabitEthernet0/1 overload
!
! Default route
ip route 0.0.0.0 0.0.0.0 203.0.113.254
!
end"""
            },
            
            "static_routing": {
                "cisco_ios": """! Static Routing Configuration
! Route to remote network via next-hop
ip route 10.2.0.0 255.255.0.0 10.0.12.2
ip route 10.3.0.0 255.255.0.0 10.0.13.2
!
! Floating static route (backup)
ip route 10.2.0.0 255.255.0.0 10.0.14.2 200
!
end"""
            },
            
            "default_route": {
                "cisco_ios": """! Default Route Configuration
! Via next-hop IP
ip route 0.0.0.0 0.0.0.0 10.0.1.1
!
! Via exit interface (use carefully)
ip route 0.0.0.0 0.0.0.0 GigabitEthernet0/1
!
! With name
ip route 0.0.0.0 0.0.0.0 10.0.1.1 name TO-ISP
!
end"""
            },
            
            "loopback": {
                "cisco_ios": """! Loopback Interface Configuration
interface Loopback0
 description Router ID and Management
 ip address 1.1.1.1 255.255.255.255
!
interface Loopback1
 description Secondary Loopback
 ip address 10.255.0.1 255.255.255.255
!
end"""
            }
        }
        
        example = examples.get(scenario)
        
        if not example:
            # Try partial match
            for key, value in examples.items():
                if scenario in key or key in scenario:
                    example = value
                    scenario = key
                    break
        
        if not example:
            return {
                "success": False,
                "error": f"Configuration example for '{scenario}' not found",
                "available_scenarios": list(examples.keys()),
                "suggestion": "Try one of the available scenarios"
            }
        
        # Get vendor-specific config or default to cisco_ios
        config = example.get(vendor)
        if not config:
            config = example.get("cisco_ios", list(example.values())[0])
            vendor = "cisco_ios"
        
        return {
            "success": True,
            "scenario": scenario,
            "vendor": vendor,
            "configuration": config,
            "note": "Adapt interface names and IP addresses to your topology"
        }
    
    def _handle_suggest_next_steps(self, params: Dict) -> Dict:
        """
        Analyze topology and suggest next steps
        """
        goal = params.get("goal", "")
        
        # Get current topology state
        topology_result = self._handle_read_topology({})
        
        nodes = topology_result.get("nodes", [])
        links = topology_result.get("links", [])
        
        suggestions = []
        
        # Analyze topology state
        if not nodes:
            suggestions.append({
                "priority": 1,
                "suggestion": "Create devices",
                "description": "Your topology is empty. Start by creating network devices.",
                "action": "Use create_node with a template from read_available_templates"
            })
        else:
            # Check for stopped nodes
            stopped_nodes = [n["name"] for n in nodes if n.get("status") != "started"]
            if stopped_nodes:
                suggestions.append({
                    "priority": 1,
                    "suggestion": "Start devices",
                    "description": f"These devices are not running: {', '.join(stopped_nodes)}",
                    "action": "Use start_all_nodes or start_node for each device"
                })
            
            # Check for unconnected nodes
            connected_nodes = set()
            for link in links:
                connected_nodes.add(link["source_node"])
                connected_nodes.add(link["dest_node"])
            
            unconnected = [n["name"] for n in nodes if n["name"] not in connected_nodes]
            if unconnected:
                suggestions.append({
                    "priority": 2,
                    "suggestion": "Connect isolated devices",
                    "description": f"These devices have no links: {', '.join(unconnected)}",
                    "action": "Use create_link to connect them to the network"
                })
            
            # Check for available ports
            for node in nodes:
                available_ports = [p for p in node.get("ports", []) if not p.get("connected")]
                if len(available_ports) > 3:
                    suggestions.append({
                        "priority": 3,
                        "suggestion": f"Device {node['name']} has many unused ports",
                        "description": f"{len(available_ports)} ports available for additional connections",
                        "action": "Consider adding more links or devices"
                    })
            
            # Suggest configuration if devices are running
            running_nodes = [n for n in nodes if n.get("status") == "started"]
            if running_nodes and not goal:
                suggestions.append({
                    "priority": 2,
                    "suggestion": "Configure devices",
                    "description": "Devices are running. Configure IP addresses and routing.",
                    "action": "Use connect_console and configure_device to set up each device"
                })
            
            # Suggest verification
            if links and running_nodes:
                suggestions.append({
                    "priority": 4,
                    "suggestion": "Verify connectivity",
                    "description": "Test that your configuration is working",
                    "action": "Use ping_test to verify connectivity between devices"
                })
        
        # Goal-specific suggestions
        if goal:
            goal_lower = goal.lower()
            if "ospf" in goal_lower:
                suggestions.append({
                    "priority": 1,
                    "suggestion": "Configure OSPF",
                    "description": "Set up OSPF routing on all routers",
                    "action": "Use get_workflow_guide with workflow 'configure_ospf'"
                })
            elif "bgp" in goal_lower:
                suggestions.append({
                    "priority": 1,
                    "suggestion": "Configure BGP",
                    "description": "Set up BGP peering between routers",
                    "action": "Use get_workflow_guide with workflow 'configure_bgp'"
                })
            elif "vlan" in goal_lower:
                suggestions.append({
                    "priority": 1,
                    "suggestion": "Configure VLANs",
                    "description": "Set up VLANs on switches",
                    "action": "Use get_workflow_guide with workflow 'configure_vlans'"
                })
        
        # Sort by priority
        suggestions.sort(key=lambda x: x["priority"])
        
        return {
            "success": True,
            "topology_summary": {
                "node_count": len(nodes),
                "link_count": len(links),
                "running_nodes": len([n for n in nodes if n.get("status") == "started"])
            },
            "suggestions": suggestions[:5],  # Top 5 suggestions
            "goal": goal if goal else "No specific goal provided"
        }
    
    def _handle_get_device_quick_reference(self, params: Dict) -> Dict:
        """
        Get quick reference for a device type
        """
        device_type = params.get("device_type", "").lower()
        
        references = {
            "cisco_ios": {
                "name": "Cisco IOS",
                "prompt_pattern": "Router#, Router>",
                "config_mode": "configure terminal",
                "exit_config": "end",
                "save_command": "write memory",
                "common_commands": [
                    "show running-config",
                    "show ip interface brief",
                    "show ip route",
                    "show version",
                    "show interfaces",
                    "show ip ospf neighbor",
                    "show ip bgp summary"
                ],
                "interface_naming": [
                    "GigabitEthernet0/0 (Gi0/0)",
                    "FastEthernet0/0 (Fa0/0)",
                    "Serial0/0/0 (Se0/0/0)",
                    "Loopback0 (Lo0)"
                ],
                "notes": [
                    "Use 'no shutdown' to enable interfaces",
                    "Wildcard masks for ACLs and OSPF (0.0.0.255 = /24)",
                    "Configuration is not saved automatically"
                ]
            },
            
            "cisco_iosxe": {
                "name": "Cisco IOS-XE",
                "prompt_pattern": "Router#, Router>",
                "config_mode": "configure terminal",
                "exit_config": "end",
                "save_command": "write memory",
                "common_commands": [
                    "show running-config",
                    "show ip interface brief",
                    "show platform",
                    "show version"
                ],
                "interface_naming": [
                    "GigabitEthernet1 (Gi1)",
                    "GigabitEthernet2 (Gi2)"
                ],
                "notes": [
                    "Similar to IOS but different interface numbering",
                    "More modern platform, supports YANG/NETCONF"
                ]
            },
            
            "cisco_nxos": {
                "name": "Cisco NX-OS (Nexus)",
                "prompt_pattern": "switch#, switch>",
                "config_mode": "configure terminal",
                "exit_config": "end",
                "save_command": "copy running-config startup-config",
                "common_commands": [
                    "show running-config",
                    "show interface brief",
                    "show ip route",
                    "show vlan",
                    "show vpc"
                ],
                "interface_naming": [
                    "Ethernet1/1 (Eth1/1)",
                    "port-channel1 (Po1)"
                ],
                "notes": [
                    "Features must be enabled: 'feature ospf'",
                    "Uses 'interface brief' not 'ip interface brief'",
                    "vPC for multi-chassis port channels"
                ]
            },
            
            "cisco_iosvl2": {
                "name": "Cisco IOSvL2 (Layer 2 Switch)",
                "prompt_pattern": "Switch#, Switch>",
                "config_mode": "configure terminal",
                "exit_config": "end",
                "save_command": "write memory",
                "common_commands": [
                    "show vlan brief",
                    "show interfaces trunk",
                    "show mac address-table",
                    "show spanning-tree"
                ],
                "interface_naming": [
                    "GigabitEthernet0/0 (Gi0/0)",
                    "GigabitEthernet0/1 (Gi0/1)"
                ],
                "notes": [
                    "Layer 2 only by default",
                    "Use 'ip routing' for L3",
                    "Create VLANs before assigning ports"
                ]
            },
            
            "juniper": {
                "name": "Juniper JunOS",
                "prompt_pattern": "user@router>",
                "config_mode": "configure",
                "exit_config": "exit",
                "save_command": "commit",
                "common_commands": [
                    "show configuration",
                    "show interfaces terse",
                    "show route",
                    "show ospf neighbor",
                    "show bgp summary"
                ],
                "interface_naming": [
                    "ge-0/0/0 (Gigabit Ethernet)",
                    "xe-0/0/0 (10G Ethernet)",
                    "lo0 (Loopback)"
                ],
                "notes": [
                    "Hierarchical configuration with 'set' commands",
                    "Must 'commit' to apply changes",
                    "'rollback 0' to discard uncommitted changes",
                    "Candidate config vs Active config"
                ]
            },
            
            "arista": {
                "name": "Arista EOS",
                "prompt_pattern": "switch#, switch>",
                "config_mode": "configure terminal",
                "exit_config": "end",
                "save_command": "write memory",
                "common_commands": [
                    "show running-config",
                    "show ip interface brief",
                    "show ip route",
                    "show vlan"
                ],
                "interface_naming": [
                    "Ethernet1 (Et1)",
                    "Management1 (Ma1)"
                ],
                "notes": [
                    "Very similar to Cisco IOS",
                    "Linux-based OS",
                    "'bash' command for shell access"
                ]
            },
            
            "vyos": {
                "name": "VyOS",
                "prompt_pattern": "vyos@vyos:~$",
                "config_mode": "configure",
                "exit_config": "exit",
                "save_command": "commit ; save",
                "common_commands": [
                    "show configuration",
                    "show interfaces",
                    "show ip route",
                    "show ip ospf neighbor"
                ],
                "interface_naming": [
                    "eth0, eth1, eth2",
                    "lo (loopback)"
                ],
                "notes": [
                    "Set-based configuration like Juniper",
                    "Must 'commit' and 'save' changes",
                    "Linux-based, can use standard Linux commands"
                ]
            },
            
            "mikrotik": {
                "name": "MikroTik RouterOS",
                "prompt_pattern": "[admin@MikroTik] >",
                "config_mode": "Direct commands (no config mode)",
                "exit_config": "N/A",
                "save_command": "Auto-saved",
                "common_commands": [
                    "/ip address print",
                    "/ip route print",
                    "/interface print",
                    "/export"
                ],
                "interface_naming": [
                    "ether1, ether2",
                    "bridge1"
                ],
                "notes": [
                    "Path-based command structure",
                    "Configuration auto-saved",
                    "Use '/' to navigate to root"
                ]
            },
            
            "linux": {
                "name": "Linux",
                "prompt_pattern": "user@host:~$, root@host:~#",
                "config_mode": "N/A (use sudo)",
                "exit_config": "N/A",
                "save_command": "Varies by distro",
                "common_commands": [
                    "ip addr",
                    "ip route",
                    "ip link",
                    "netstat -rn",
                    "ping",
                    "traceroute"
                ],
                "interface_naming": [
                    "eth0, eth1",
                    "ens3, ens4 (predictable names)",
                    "lo (loopback)"
                ],
                "notes": [
                    "Use 'ip' commands (iproute2)",
                    "Configuration files vary by distro",
                    "'sudo' for privileged commands"
                ]
            },
            
            "vpcs": {
                "name": "VPCS (Virtual PC Simulator)",
                "prompt_pattern": "PC1>",
                "config_mode": "N/A",
                "exit_config": "N/A",
                "save_command": "save [filename]",
                "common_commands": [
                    "show ip",
                    "show",
                    "ping <ip>",
                    "trace <ip>",
                    "ip <addr>/<mask> <gateway>"
                ],
                "interface_naming": [
                    "eth0 (only one interface)"
                ],
                "notes": [
                    "Lightweight end-host simulator",
                    "Set IP: 'ip 192.168.1.10/24 192.168.1.1'",
                    "DHCP: 'dhcp'",
                    "Good for testing connectivity"
                ]
            },
            
            "openvswitch": {
                "name": "Open vSwitch",
                "prompt_pattern": "root@ovs:~#",
                "config_mode": "N/A (Linux commands)",
                "exit_config": "N/A",
                "save_command": "N/A (database persistent)",
                "common_commands": [
                    "ovs-vsctl show",
                    "ovs-vsctl list-br",
                    "ovs-ofctl dump-flows br0",
                    "ovs-vsctl add-br br0"
                ],
                "interface_naming": [
                    "eth0, eth1",
                    "br0 (bridge)"
                ],
                "notes": [
                    "Software-defined switch",
                    "Supports OpenFlow",
                    "Use ovs-vsctl for management"
                ]
            }
        }
        
        ref = references.get(device_type)
        
        if not ref:
            # Try partial match
            for key, value in references.items():
                if device_type in key or key in device_type:
                    ref = value
                    device_type = key
                    break
        
        if not ref:
            return {
                "success": False,
                "error": f"Quick reference for '{device_type}' not found",
                "available_devices": list(references.keys()),
                "suggestion": "Try one of the available device types"
            }
        
        return {
            "success": True,
            "device_type": device_type,
            "reference": ref
        }
    
    def _handle_get_common_mistakes(self, params: Dict) -> Dict:
        """
        Get information about common mistakes in an area
        """
        area = params.get("area", "general").lower()
        
        mistakes = {
            "ospf": {
                "title": "Common OSPF Mistakes",
                "mistakes": [
                    {
                        "mistake": "Mismatched Hello/Dead timers",
                        "symptom": "Neighbors stuck in INIT state",
                        "fix": "Ensure timers match on both ends of link"
                    },
                    {
                        "mistake": "Mismatched area IDs",
                        "symptom": "No neighbor adjacency forms",
                        "fix": "Both interfaces must be in same area"
                    },
                    {
                        "mistake": "Wrong wildcard mask in network statement",
                        "symptom": "Interface not participating in OSPF",
                        "fix": "Use correct wildcard (0.0.0.255 for /24)"
                    },
                    {
                        "mistake": "Passive interface on transit link",
                        "symptom": "No neighbors on that interface",
                        "fix": "Remove passive-interface or use specific passive interfaces"
                    },
                    {
                        "mistake": "MTU mismatch",
                        "symptom": "Neighbors stuck in ExStart state",
                        "fix": "Match MTU or use 'ip ospf mtu-ignore'"
                    },
                    {
                        "mistake": "No loopback for router-id",
                        "symptom": "Router-id changes when interfaces go down",
                        "fix": "Always configure a loopback and set router-id explicitly"
                    }
                ]
            },
            
            "bgp": {
                "title": "Common BGP Mistakes",
                "mistakes": [
                    {
                        "mistake": "Wrong neighbor IP or AS number",
                        "symptom": "Session stays in Active state",
                        "fix": "Verify neighbor configuration on both ends"
                    },
                    {
                        "mistake": "iBGP without update-source",
                        "symptom": "Session fails when using loopbacks",
                        "fix": "Add 'neighbor X.X.X.X update-source Loopback0'"
                    },
                    {
                        "mistake": "iBGP without next-hop-self",
                        "symptom": "Routes learned but not usable",
                        "fix": "Add 'neighbor X.X.X.X next-hop-self' on eBGP-facing routers"
                    },
                    {
                        "mistake": "No IGP for iBGP loopback reachability",
                        "symptom": "iBGP session won't establish",
                        "fix": "Configure OSPF/EIGRP to advertise loopbacks"
                    },
                    {
                        "mistake": "eBGP peer not directly connected",
                        "symptom": "Session fails",
                        "fix": "Use 'neighbor X.X.X.X ebgp-multihop'"
                    },
                    {
                        "mistake": "Missing network statement",
                        "symptom": "Routes not advertised",
                        "fix": "Add 'network' statement with exact mask"
                    }
                ]
            },
            
            "vlans": {
                "title": "Common VLAN Mistakes",
                "mistakes": [
                    {
                        "mistake": "VLAN not created on switch",
                        "symptom": "Port stays in default VLAN",
                        "fix": "Create VLAN with 'vlan X' before assigning"
                    },
                    {
                        "mistake": "Trunk not allowing VLAN",
                        "symptom": "Traffic not passing for that VLAN",
                        "fix": "Add VLAN to allowed list: 'switchport trunk allowed vlan add X'"
                    },
                    {
                        "mistake": "Native VLAN mismatch",
                        "symptom": "Untagged traffic issues, security warnings",
                        "fix": "Match native VLAN on both ends of trunk"
                    },
                    {
                        "mistake": "Missing 'no shutdown' on VLAN interface",
                        "symptom": "SVI is administratively down",
                        "fix": "Add 'no shutdown' to interface vlan X"
                    },
                    {
                        "mistake": "Encapsulation not set on trunk",
                        "symptom": "Cannot set trunk mode",
                        "fix": "Add 'switchport trunk encapsulation dot1q'"
                    }
                ]
            },
            
            "ip_addressing": {
                "title": "Common IP Addressing Mistakes",
                "mistakes": [
                    {
                        "mistake": "Duplicate IP addresses",
                        "symptom": "Intermittent connectivity",
                        "fix": "Plan IP scheme and document assignments"
                    },
                    {
                        "mistake": "Wrong subnet mask",
                        "symptom": "Cannot reach some hosts",
                        "fix": "Verify mask matches on all devices in subnet"
                    },
                    {
                        "mistake": "Hosts in wrong subnet",
                        "symptom": "Cannot reach gateway",
                        "fix": "Verify host and gateway are in same subnet"
                    },
                    {
                        "mistake": "Using network or broadcast address",
                        "symptom": "IP conflict or no connectivity",
                        "fix": "Use only valid host addresses in range"
                    },
                    {
                        "mistake": "Overlapping subnets",
                        "symptom": "Routing confusion",
                        "fix": "Plan addressing to avoid overlaps"
                    }
                ]
            },
            
            "routing": {
                "title": "Common Routing Mistakes",
                "mistakes": [
                    {
                        "mistake": "Missing default route",
                        "symptom": "Cannot reach Internet/external",
                        "fix": "Add 'ip route 0.0.0.0 0.0.0.0 <next-hop>'"
                    },
                    {
                        "mistake": "Routing loop",
                        "symptom": "TTL expired, high latency",
                        "fix": "Check for conflicting static/dynamic routes"
                    },
                    {
                        "mistake": "Wrong next-hop in static route",
                        "symptom": "Route shows but traffic fails",
                        "fix": "Verify next-hop is reachable"
                    },
                    {
                        "mistake": "Asymmetric routing",
                        "symptom": "Firewalls drop return traffic",
                        "fix": "Ensure symmetric paths or configure stateful inspection"
                    },
                    {
                        "mistake": "AD not considered",
                        "symptom": "Wrong route selected",
                        "fix": "Understand Administrative Distance values"
                    }
                ]
            },
            
            "gns3_setup": {
                "title": "Common GNS3 Mistakes",
                "mistakes": [
                    {
                        "mistake": "Using unavailable template",
                        "symptom": "Node creation fails",
                        "fix": "Check read_available_templates for available options"
                    },
                    {
                        "mistake": "Not checking compute status",
                        "symptom": "All nodes fail to start",
                        "fix": "Use read_computes to verify server is connected"
                    },
                    {
                        "mistake": "Configuring before device boots",
                        "symptom": "Commands fail or are lost",
                        "fix": "Wait 30-60 seconds for device to fully boot"
                    },
                    {
                        "mistake": "Not saving configuration",
                        "symptom": "Config lost after restart",
                        "fix": "Use save_config after making changes"
                    },
                    {
                        "mistake": "Wrong port names in create_link",
                        "symptom": "Link creation fails",
                        "fix": "Use read_topology to see exact port names"
                    }
                ]
            },
            
            "general": {
                "title": "General Networking Mistakes",
                "mistakes": [
                    {
                        "mistake": "Not using 'no shutdown'",
                        "symptom": "Interface administratively down",
                        "fix": "Always add 'no shutdown' when configuring interfaces"
                    },
                    {
                        "mistake": "Not verifying changes",
                        "symptom": "Silent failures",
                        "fix": "Use show commands to verify each configuration step"
                    },
                    {
                        "mistake": "Skipping documentation",
                        "symptom": "Confusion during troubleshooting",
                        "fix": "Use interface descriptions and notes"
                    },
                    {
                        "mistake": "Making multiple changes at once",
                        "symptom": "Hard to identify what broke",
                        "fix": "Change one thing, verify, then proceed"
                    },
                    {
                        "mistake": "Not testing connectivity",
                        "symptom": "Issues found later",
                        "fix": "Test with ping after each major change"
                    }
                ]
            }
        }
        
        content = mistakes.get(area)
        
        if not content:
            # Try partial match
            for key, value in mistakes.items():
                if area in key or key in area:
                    content = value
                    area = key
                    break
        
        if not content:
            return {
                "success": False,
                "error": f"Common mistakes for '{area}' not found",
                "available_areas": list(mistakes.keys()),
                "suggestion": "Try one of the available areas"
            }
        
        return {
            "success": True,
            "area": area,
            "title": content["title"],
            "mistakes": content["mistakes"]
        }
    
    # ========== Helper Methods ==========
    
    def _is_node_started(self, node) -> bool:
        """
        Check if a node is in started state
        
        Node status is an integer: 0=stopped, 1=started, 2=suspended
        """
        from ..base_node import BaseNode
        return node.status() == BaseNode.started  # BaseNode.started = 1
    
    def _get_node_status_text(self, node) -> str:
        """Get human-readable status text for a node"""
        if hasattr(node, 'statusText'):
            return node.statusText()
        status = node.status()
        from ..base_node import BaseNode
        if status == BaseNode.stopped:
            return "stopped"
        elif status == BaseNode.started:
            return "started"
        elif status == BaseNode.suspended:
            return "suspended"
        return f"unknown({status})"
    
    def _find_template(self, template_name: str):
        """Find a template by name"""
        templates = self._template_manager.templates()
        for template_id, template in templates.items():
            if template.name().lower() == template_name.lower():
                return template
        return None
    
    def _get_available_templates(self) -> list:
        """Get list of templates that have connected compute servers"""
        from ..compute_manager import ComputeManager
        
        templates = self._template_manager.templates()
        compute_manager = ComputeManager.instance()
        
        available = []
        for template_id, template in templates.items():
            compute_id = template.compute_id() if hasattr(template, 'compute_id') else None
            template_type = template.template_type() if hasattr(template, 'template_type') else ""

            if template_type in _DYNAMIPS_REQUIRED_TYPES and shutil.which("dynamips") is None:
                continue
            
            # Template is available if:
            # - It has no compute_id (will prompt for selection)
            # - Its compute is connected
            if not compute_id:
                available.append({
                    "name": template.name(),
                    "category": template.category() if hasattr(template, 'category') else "Unknown"
                })
            else:
                compute = compute_manager.getCompute(compute_id)
                if compute and compute.connected():
                    available.append({
                        "name": template.name(),
                        "category": template.category() if hasattr(template, 'category') else "Unknown"
                    })
        
        # Sort by category and name
        available.sort(key=lambda t: (t["category"], t["name"]))
        return available
    
    def _find_node_by_name(self, node_name: str):
        """Find a node by name"""
        for node in self._topology.nodes():
            if node.name() == node_name:
                return node
        return None
    
    def _find_port_by_name(self, node, port_name: str):
        """Find a port by name on a node"""
        for port in node.ports():
            if port.name() == port_name or port.shortName() == port_name:
                return port
        return None
    
    def _wait_for_node_creation(self, node_name: str, timeout_ms: int = 5000):
        """
        Wait synchronously for a node to appear in the topology.
        
        This uses a Qt event loop to wait for the node creation callback
        while still processing Qt events (so WebSocket messages are received).
        
        :param node_name: Name of the node to wait for
        :param timeout_ms: Maximum time to wait in milliseconds
        :return: The node if found, None if timeout
        """
        from ..qt import QtCore
        
        # First check if node already exists
        node = self._find_node_by_name(node_name)
        if node:
            return node
        
        # Create event loop and result container
        loop = QtCore.QEventLoop()
        result = {"node": None}
        
        def check_for_node():
            """Periodically check if node has appeared"""
            node = self._find_node_by_name(node_name)
            if node:
                result["node"] = node
                loop.quit()
        
        # Set up periodic checking (every 100ms)
        check_timer = QtCore.QTimer()
        check_timer.timeout.connect(check_for_node)
        check_timer.start(100)
        
        # Set up timeout
        timeout_timer = QtCore.QTimer()
        timeout_timer.setSingleShot(True)
        timeout_timer.timeout.connect(loop.quit)
        timeout_timer.start(timeout_ms)
        
        # Run the event loop - this processes Qt events including WebSocket messages
        loop.exec()
        
        # Clean up
        check_timer.stop()
        timeout_timer.stop()
        
        return result["node"]
    
    def _wait_for_link_creation(self, source_name: str, dest_name: str, timeout_ms: int = 3000):
        """
        Wait synchronously for a link to appear between two nodes.
        
        :param source_name: Source node name
        :param dest_name: Destination node name
        :param timeout_ms: Maximum time to wait in milliseconds
        :return: The link if found, None if timeout
        """
        from ..qt import QtCore
        
        def find_link():
            for link in self._topology.links():
                src = link.sourceNode().name()
                dst = link.destinationNode().name()
                if (src == source_name and dst == dest_name) or \
                   (src == dest_name and dst == source_name):
                    return link
            return None
        
        # First check if link already exists
        link = find_link()
        if link:
            return link
        
        # Create event loop and result container
        loop = QtCore.QEventLoop()
        result = {"link": None}
        
        def check_for_link():
            link = find_link()
            if link:
                result["link"] = link
                loop.quit()
        
        # Set up periodic checking
        check_timer = QtCore.QTimer()
        check_timer.timeout.connect(check_for_link)
        check_timer.start(100)
        
        # Set up timeout
        timeout_timer = QtCore.QTimer()
        timeout_timer.setSingleShot(True)
        timeout_timer.timeout.connect(loop.quit)
        timeout_timer.start(timeout_ms)
        
        loop.exec()
        
        check_timer.stop()
        timeout_timer.stop()
        
        return result["link"]
