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
Diagnostic and verification tools for the AI agent
"""

# Tool definitions for Claude API (JSON schema format)

PING_TEST_TOOL = {
    "name": "ping_test",
    "description": "Test connectivity between two devices using ping. The source device must support ping (Cisco IOS, Linux, etc.).",
    "input_schema": {
        "type": "object",
        "properties": {
            "source_node": {
                "type": "string",
                "description": "Name of the source node to ping from (e.g., 'R1', 'PC1')"
            },
            "destination_ip": {
                "type": "string",
                "description": "IP address to ping (e.g., '10.0.0.1')"
            },
            "count": {
                "type": "integer",
                "description": "Number of ping packets to send (default: 5)",
                "default": 5
            }
        },
        "required": ["source_node", "destination_ip"]
    }
}

TRACEROUTE_TOOL = {
    "name": "traceroute",
    "description": "Trace the network path from source to destination. Shows all routers in the path.",
    "input_schema": {
        "type": "object",
        "properties": {
            "source_node": {
                "type": "string",
                "description": "Name of the source node"
            },
            "destination_ip": {
                "type": "string",
                "description": "IP address to trace route to"
            }
        },
        "required": ["source_node", "destination_ip"]
    }
}

VERIFY_OSPF_NEIGHBORS_TOOL = {
    "name": "verify_ospf_neighbors",
    "description": "Check OSPF neighbor adjacencies on a Cisco IOS router. Equivalent to 'show ip ospf neighbor'.",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the router to check"
            }
        },
        "required": ["node_name"]
    }
}

VERIFY_BGP_NEIGHBORS_TOOL = {
    "name": "verify_bgp_neighbors",
    "description": "Check BGP neighbor status on a Cisco IOS router. Equivalent to 'show ip bgp summary'.",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the router to check"
            }
        },
        "required": ["node_name"]
    }
}

CHECK_INTERFACE_STATUS_TOOL = {
    "name": "check_interface_status",
    "description": "Check the status of interfaces on a device. Shows which interfaces are up/down and their IP addresses.",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the node to check"
            }
        },
        "required": ["node_name"]
    }
}

VERIFY_CONNECTIVITY_TOOL = {
    "name": "verify_connectivity",
    "description": "Comprehensive connectivity test between multiple devices. Tests ping between all pairs of devices provided.",
    "input_schema": {
        "type": "object",
        "properties": {
            "nodes": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of node names to test connectivity between"
            }
        },
        "required": ["nodes"]
    }
}

# Export all diagnostic tool definitions
DIAGNOSTIC_TOOLS = [
    PING_TEST_TOOL,
    TRACEROUTE_TOOL,
    VERIFY_OSPF_NEIGHBORS_TOOL,
    VERIFY_BGP_NEIGHBORS_TOOL,
    CHECK_INTERFACE_STATUS_TOOL,
    VERIFY_CONNECTIVITY_TOOL
]
