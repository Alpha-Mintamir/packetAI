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
Topology manipulation tools for the AI agent
"""

# Tool definitions for Claude API (JSON schema format)

CREATE_NODE_TOOL = {
    "name": "create_node",
    "description": "Create a network device (router, switch, host, etc.) in the topology. The device will be added to the canvas at the specified position.",
    "input_schema": {
        "type": "object",
        "properties": {
            "template_name": {
                "type": "string",
                "description": "Name of the device template to use (e.g., 'Cisco IOSv', 'Cisco IOSvL2', 'Open vSwitch', 'VPCS', 'Ubuntu Docker'). Use read_available_templates to see what's available."
            },
            "name": {
                "type": "string",
                "description": "Hostname for the device (e.g., 'R1', 'SW1', 'PC1'). Should be unique in the topology."
            },
            "x": {
                "type": "integer",
                "description": "X position on canvas (pixels). If not specified, device will be placed at (0, 0).",
                "default": 0
            },
            "y": {
                "type": "integer",
                "description": "Y position on canvas (pixels). If not specified, device will be placed at (0, 0).",
                "default": 0
            }
        },
        "required": ["template_name", "name"]
    }
}

DELETE_NODE_TOOL = {
    "name": "delete_node",
    "description": "Delete a network device from the topology. This will also delete all links connected to this device.",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the node to delete (e.g., 'R1', 'SW1')"
            }
        },
        "required": ["node_name"]
    }
}

CREATE_LINK_TOOL = {
    "name": "create_link",
    "description": "Create a link (connection) between two network devices. Both devices must exist and have available ports.",
    "input_schema": {
        "type": "object",
        "properties": {
            "source_node": {
                "type": "string",
                "description": "Name of the source node (e.g., 'R1')"
            },
            "source_port": {
                "type": "string",
                "description": "Port on source node (e.g., 'GigabitEthernet0/0', 'eth0', 'Ethernet0'). Use read_topology to see available ports."
            },
            "dest_node": {
                "type": "string",
                "description": "Name of the destination node (e.g., 'R2')"
            },
            "dest_port": {
                "type": "string",
                "description": "Port on destination node (e.g., 'GigabitEthernet0/0', 'eth0', 'Ethernet0')"
            }
        },
        "required": ["source_node", "source_port", "dest_node", "dest_port"]
    }
}

DELETE_LINK_TOOL = {
    "name": "delete_link",
    "description": "Delete a link between two devices.",
    "input_schema": {
        "type": "object",
        "properties": {
            "source_node": {
                "type": "string",
                "description": "Name of the source node"
            },
            "dest_node": {
                "type": "string",
                "description": "Name of the destination node"
            }
        },
        "required": ["source_node", "dest_node"]
    }
}

STYLE_LINK_TOOL = {
    "name": "style_link",
    "description": "Set the visual style of a link (color, width, type). Use this to highlight links or differentiate link types visually.",
    "input_schema": {
        "type": "object",
        "properties": {
            "source_node": {
                "type": "string",
                "description": "Name of the source node of the link"
            },
            "dest_node": {
                "type": "string",
                "description": "Name of the destination node of the link"
            },
            "color": {
                "type": "string",
                "description": "Link color in hex format (e.g., '#00bfff' for light blue, '#ff0000' for red, '#00ff00' for green)",
                "default": "#00bfff"
            },
            "width": {
                "type": "integer",
                "description": "Link line width in pixels (1-10, default 2)",
                "default": 2
            },
            "type": {
                "type": "integer",
                "description": "Line type: 0=solid, 1=dashed, 2=dotted (default 0)",
                "default": 0
            }
        },
        "required": ["source_node", "dest_node"]
    }
}

STYLE_ALL_LINKS_TOOL = {
    "name": "style_all_links",
    "description": "Set the visual style for all links in the topology at once.",
    "input_schema": {
        "type": "object",
        "properties": {
            "color": {
                "type": "string",
                "description": "Link color in hex format (e.g., '#00bfff' for light blue)",
                "default": "#00bfff"
            },
            "width": {
                "type": "integer",
                "description": "Link line width in pixels (1-10, default 2)",
                "default": 2
            },
            "type": {
                "type": "integer",
                "description": "Line type: 0=solid, 1=dashed, 2=dotted (default 0)",
                "default": 0
            }
        },
        "required": []
    }
}

START_NODE_TOOL = {
    "name": "start_node",
    "description": "Start (power on) a network device. The device must be created first.",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the node to start (e.g., 'R1')"
            }
        },
        "required": ["node_name"]
    }
}

STOP_NODE_TOOL = {
    "name": "stop_node",
    "description": "Stop (power off) a network device.",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the node to stop (e.g., 'R1')"
            }
        },
        "required": ["node_name"]
    }
}

START_ALL_NODES_TOOL = {
    "name": "start_all_nodes",
    "description": "Start all nodes in the topology at once.",
    "input_schema": {
        "type": "object",
        "properties": {},
        "required": []
    }
}

STOP_ALL_NODES_TOOL = {
    "name": "stop_all_nodes",
    "description": "Stop all nodes in the topology at once.",
    "input_schema": {
        "type": "object",
        "properties": {},
        "required": []
    }
}

READ_TOPOLOGY_TOOL = {
    "name": "read_topology",
    "description": "Read the current network topology including all nodes, their status, ports, and links. Use this to understand what exists before making changes.",
    "input_schema": {
        "type": "object",
        "properties": {},
        "required": []
    }
}

READ_AVAILABLE_TEMPLATES_TOOL = {
    "name": "read_available_templates",
    "description": "Get a list of all available device templates that can be used to create nodes. IMPORTANT: Templates are marked as 'available' (compute is connected) or 'unavailable' (compute is offline). Only use templates marked as available.",
    "input_schema": {
        "type": "object",
        "properties": {},
        "required": []
    }
}

READ_COMPUTES_TOOL = {
    "name": "read_computes",
    "description": "Get a list of all compute servers and their connection status. Use this to check if compute servers are online before creating nodes.",
    "input_schema": {
        "type": "object",
        "properties": {},
        "required": []
    }
}

# Export all tool definitions
TOPOLOGY_TOOLS = [
    CREATE_NODE_TOOL,
    DELETE_NODE_TOOL,
    CREATE_LINK_TOOL,
    DELETE_LINK_TOOL,
    STYLE_LINK_TOOL,
    STYLE_ALL_LINKS_TOOL,
    START_NODE_TOOL,
    STOP_NODE_TOOL,
    START_ALL_NODES_TOOL,
    STOP_ALL_NODES_TOOL,
    READ_TOPOLOGY_TOOL,
    READ_AVAILABLE_TEMPLATES_TOOL,
    READ_COMPUTES_TOOL
]
