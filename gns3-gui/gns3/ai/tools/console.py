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
Console and configuration tools for the AI agent

These tools enable AI-driven device configuration and command execution
across multiple network operating systems including:
- Cisco IOS/IOS-XE/NX-OS
- Juniper JunOS
- Arista EOS
- MikroTik RouterOS
- VyOS
- Linux
- VPCS
"""

# Tool definitions for Claude API (JSON schema format)

CONNECT_CONSOLE_TOOL = {
    "name": "connect_console",
    "description": """Connect to a device's console for command execution. 
Must be called before sending commands. Automatically detects the device OS (Cisco, Juniper, Arista, Linux, etc.) 
and adapts commands accordingly. The device must be started first.""",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the node to connect to (e.g., 'R1', 'Switch1')"
            },
            "timeout": {
                "type": "number",
                "description": "Connection timeout in seconds (default: 10)",
                "default": 10
            }
        },
        "required": ["node_name"]
    }
}

DISCONNECT_CONSOLE_TOOL = {
    "name": "disconnect_console",
    "description": "Disconnect from a device's console. Call this when done with configuration to free resources.",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the node to disconnect from"
            }
        },
        "required": ["node_name"]
    }
}

DETECT_DEVICE_OS_TOOL = {
    "name": "detect_device_os",
    "description": """Detect the operating system of a connected network device.
Returns detailed OS information including vendor, version hints, and available command syntax.
Useful for adapting configuration commands to the specific platform.""",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the node to detect OS for"
            }
        },
        "required": ["node_name"]
    }
}

CONFIGURE_DEVICE_TOOL = {
    "name": "configure_device",
    "description": """Send configuration commands to a device via console.
Automatically handles entering/exiting configuration mode based on the detected OS:
- Cisco: 'configure terminal' / 'end'
- Juniper: 'configure' / 'commit' / 'exit'
- Arista: 'configure terminal' / 'end'
- MikroTik: Direct commands (no config mode)
- VyOS: 'configure' / 'commit' / 'exit'
- Linux: Direct commands

The device must be connected first using connect_console.""",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the node to configure (e.g., 'R1')"
            },
            "commands": {
                "type": "array",
                "items": {"type": "string"},
                "description": """List of configuration commands to send, in order.
Do NOT include 'configure terminal' or 'end' - these are added automatically.
Example for Cisco: ['hostname R1', 'interface GigabitEthernet0/0', 'ip address 10.0.0.1 255.255.255.0', 'no shutdown']"""
            },
            "save_config": {
                "type": "boolean",
                "description": "Whether to save config after applying (default: false)",
                "default": False
            },
            "wait_time": {
                "type": "number",
                "description": "Seconds to wait between commands (default: 0.5)",
                "default": 0.5
            }
        },
        "required": ["node_name", "commands"]
    }
}

RUN_COMMAND_TOOL = {
    "name": "run_command",
    "description": """Execute a single command on a device and capture the output.
Works with any command type (show, ping, debug, etc.).
For configuration commands, use configure_device instead.
The device must be connected first using connect_console.""",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the node (e.g., 'R1')"
            },
            "command": {
                "type": "string",
                "description": "Command to run (e.g., 'show ip route', 'ping 10.0.0.1', 'show interfaces')"
            },
            "timeout": {
                "type": "number",
                "description": "Seconds to wait for output (default: 30)",
                "default": 30
            }
        },
        "required": ["node_name", "command"]
    }
}

RUN_SHOW_COMMAND_TOOL = {
    "name": "run_show_command",
    "description": """Run a show/display command on a device and capture the output.
Automatically disables pagination (terminal length 0 on Cisco, set cli screen-length 0 on Juniper).
Use this to verify configurations or troubleshoot.
The device must be connected first using connect_console.""",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the node (e.g., 'R1')"
            },
            "command": {
                "type": "string",
                "description": """Show command to run. Examples by platform:
- Cisco: 'show ip route', 'show running-config', 'show ip interface brief', 'show ip ospf neighbor'
- Juniper: 'show route', 'show configuration', 'show interfaces terse', 'show ospf neighbor'
- Arista: 'show ip route', 'show running-config', 'show ip interface brief'
- Linux: 'ip route', 'ip addr', 'netstat -rn'
- VPCS: 'show ip', 'show'"""
            },
            "timeout": {
                "type": "number",
                "description": "Seconds to wait for output (default: 30)",
                "default": 30
            }
        },
        "required": ["node_name", "command"]
    }
}

GET_RUNNING_CONFIG_TOOL = {
    "name": "get_running_config",
    "description": """Get the running/active configuration from a device.
Uses the appropriate command for each platform:
- Cisco: 'show running-config'
- Juniper: 'show configuration'
- Arista: 'show running-config'
- MikroTik: '/export'
- VyOS: 'show configuration'
- Linux: 'ip addr ; ip route'
The device must be connected first using connect_console.""",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the node"
            }
        },
        "required": ["node_name"]
    }
}

SAVE_CONFIG_TOOL = {
    "name": "save_config",
    "description": """Save the running configuration to startup/persistent configuration.
Uses the appropriate command for each platform:
- Cisco IOS: 'write memory'
- Cisco NX-OS: 'copy running-config startup-config'
- Juniper: 'commit'
- Arista: 'write memory'
- VyOS: 'commit ; save'
- MikroTik: Auto-saved (returns success)
The device must be connected first using connect_console.""",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the node"
            }
        },
        "required": ["node_name"]
    }
}

GET_CONSOLE_STATUS_TOOL = {
    "name": "get_console_status",
    "description": "Get the status of console connections. Shows which devices are connected and their detected OS.",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of a specific node to check (optional - omit for all nodes)"
            }
        },
        "required": []
    }
}

GET_COMMAND_HISTORY_TOOL = {
    "name": "get_command_history",
    "description": "Get the command history for a device console session. Useful for reviewing what commands were executed.",
    "input_schema": {
        "type": "object",
        "properties": {
            "node_name": {
                "type": "string",
                "description": "Name of the node"
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of commands to return (default: 20)",
                "default": 20
            }
        },
        "required": ["node_name"]
    }
}

# Export all console tool definitions
CONSOLE_TOOLS = [
    CONNECT_CONSOLE_TOOL,
    DISCONNECT_CONSOLE_TOOL,
    DETECT_DEVICE_OS_TOOL,
    CONFIGURE_DEVICE_TOOL,
    RUN_COMMAND_TOOL,
    RUN_SHOW_COMMAND_TOOL,
    GET_RUNNING_CONFIG_TOOL,
    SAVE_CONFIG_TOOL,
    GET_CONSOLE_STATUS_TOOL,
    GET_COMMAND_HISTORY_TOOL,
]
