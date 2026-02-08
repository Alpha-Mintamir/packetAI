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
Guidance and help tools for the AI agent

These tools help users understand and learn about:
- GNS3 system concepts and features
- Network engineering principles
- Device configuration best practices
- Troubleshooting common issues
- Step-by-step workflows
"""

# Tool definitions for Claude API (JSON schema format)

GET_GNS3_HELP_TOOL = {
    "name": "get_gns3_help",
    "description": """Get help and information about GNS3 features and functionality.
Provides detailed guidance on:
- GNS3 architecture (GUI, Controller, Compute servers)
- Projects and topologies
- Device templates and appliances
- Console connections and configuration
- Compute server management
- Snapshots and project management
- Integration with external tools""",
    "input_schema": {
        "type": "object",
        "properties": {
            "topic": {
                "type": "string",
                "description": """Topic to get help on. Examples:
- 'architecture': GNS3 system architecture
- 'projects': Working with projects
- 'templates': Device templates and appliances
- 'compute': Compute servers
- 'console': Console connections
- 'snapshots': Project snapshots
- 'links': Connecting devices
- 'nodes': Working with network devices
- 'overview': General GNS3 overview"""
            }
        },
        "required": ["topic"]
    }
}

EXPLAIN_CONCEPT_TOOL = {
    "name": "explain_concept",
    "description": """Explain a networking or GNS3 concept in detail.
Provides educational content on:
- Networking protocols (OSPF, BGP, EIGRP, STP, etc.)
- Networking fundamentals (IP addressing, subnetting, VLANs)
- Device types and their roles (routers, switches, firewalls)
- GNS3-specific concepts
- Vendor-specific terminology (Cisco, Juniper, Arista, etc.)""",
    "input_schema": {
        "type": "object",
        "properties": {
            "concept": {
                "type": "string",
                "description": """The concept to explain. Examples:
- 'ospf': OSPF routing protocol
- 'bgp': BGP routing protocol
- 'vlan': Virtual LANs
- 'stp': Spanning Tree Protocol
- 'nat': Network Address Translation
- 'acl': Access Control Lists
- 'subnetting': IP subnetting
- 'routing': How routing works
- 'switching': Layer 2 switching
- 'osi_model': OSI reference model
- 'tcp_ip': TCP/IP protocol stack"""
            },
            "depth": {
                "type": "string",
                "enum": ["brief", "standard", "detailed"],
                "description": "How detailed the explanation should be (default: standard)",
                "default": "standard"
            }
        },
        "required": ["concept"]
    }
}

GET_WORKFLOW_GUIDE_TOOL = {
    "name": "get_workflow_guide",
    "description": """Get step-by-step guidance for common GNS3 and networking workflows.
Provides structured guides for:
- Building network topologies
- Configuring routing protocols
- Setting up VLANs and switching
- Troubleshooting connectivity
- Lab setup and best practices""",
    "input_schema": {
        "type": "object",
        "properties": {
            "workflow": {
                "type": "string",
                "description": """The workflow to get guidance on. Examples:
- 'build_basic_topology': Creating a simple network
- 'configure_ospf': Setting up OSPF routing
- 'configure_bgp': Setting up BGP routing
- 'configure_vlans': Setting up VLANs
- 'router_on_stick': Inter-VLAN routing setup
- 'troubleshoot_connectivity': Debugging network issues
- 'verify_routing': Verifying routing configuration
- 'initial_device_setup': Basic device configuration
- 'save_configurations': Saving device configs
- 'lab_best_practices': General lab setup tips"""
            }
        },
        "required": ["workflow"]
    }
}

GET_TROUBLESHOOTING_GUIDE_TOOL = {
    "name": "get_troubleshooting_guide",
    "description": """Get troubleshooting guidance for common GNS3 and networking issues.
Helps diagnose and resolve:
- Connectivity problems
- Routing issues
- Console connection problems
- Device not starting
- Link issues
- Configuration errors""",
    "input_schema": {
        "type": "object",
        "properties": {
            "issue": {
                "type": "string",
                "description": """The issue to troubleshoot. Examples:
- 'no_ping': Cannot ping between devices
- 'ospf_not_forming': OSPF neighbors not coming up
- 'bgp_not_establishing': BGP session not establishing
- 'console_not_connecting': Cannot connect to console
- 'device_not_starting': Device won't start
- 'link_down': Link showing as down
- 'no_route': No route to destination
- 'template_not_available': Template creation fails
- 'compute_offline': Compute server issues
- 'slow_performance': GNS3 running slowly"""
            },
            "context": {
                "type": "string",
                "description": "Additional context about the issue (optional)"
            }
        },
        "required": ["issue"]
    }
}

GET_CONFIGURATION_EXAMPLE_TOOL = {
    "name": "get_configuration_example",
    "description": """Get configuration examples for specific networking scenarios.
Provides ready-to-use configuration templates for:
- Basic router/switch setup
- Routing protocols
- Switching and VLANs
- Security features
- NAT and access control""",
    "input_schema": {
        "type": "object",
        "properties": {
            "scenario": {
                "type": "string",
                "description": """The scenario to get an example for. Examples:
- 'basic_router': Basic router configuration
- 'basic_switch': Basic switch configuration
- 'ospf_single_area': Single-area OSPF setup
- 'ospf_multi_area': Multi-area OSPF setup
- 'ebgp': External BGP peering
- 'ibgp': Internal BGP peering
- 'vlan_setup': VLAN configuration
- 'trunk_port': Trunk port configuration
- 'access_port': Access port configuration
- 'router_on_stick': Inter-VLAN routing
- 'standard_acl': Standard ACL example
- 'extended_acl': Extended ACL example
- 'nat_pat': NAT/PAT configuration
- 'static_routing': Static route configuration
- 'default_route': Default route setup
- 'loopback': Loopback interface setup"""
            },
            "vendor": {
                "type": "string",
                "enum": ["cisco_ios", "cisco_nxos", "juniper", "arista", "vyos", "linux"],
                "description": "Target vendor/platform (default: cisco_ios)",
                "default": "cisco_ios"
            }
        },
        "required": ["scenario"]
    }
}

SUGGEST_NEXT_STEPS_TOOL = {
    "name": "suggest_next_steps",
    "description": """Analyze the current topology and suggest logical next steps.
Based on what exists in the topology, suggests:
- Missing connections
- Recommended configurations
- Verification steps
- Best practice improvements
- Common next actions""",
    "input_schema": {
        "type": "object",
        "properties": {
            "goal": {
                "type": "string",
                "description": "What the user is trying to achieve (optional - helps provide more relevant suggestions)"
            }
        },
        "required": []
    }
}

GET_DEVICE_QUICK_REFERENCE_TOOL = {
    "name": "get_device_quick_reference",
    "description": """Get quick reference information for a specific device type or vendor.
Provides:
- Common commands
- Default behaviors
- Interface naming conventions
- Configuration modes
- Platform-specific notes""",
    "input_schema": {
        "type": "object",
        "properties": {
            "device_type": {
                "type": "string",
                "description": """The device type or vendor to get reference for. Examples:
- 'cisco_ios': Cisco IOS routers
- 'cisco_iosxe': Cisco IOS-XE routers
- 'cisco_nxos': Cisco Nexus switches
- 'cisco_iosvl2': Cisco IOSv Layer 2 switches
- 'juniper': Juniper JunOS
- 'arista': Arista EOS
- 'mikrotik': MikroTik RouterOS
- 'vyos': VyOS
- 'linux': Linux-based devices
- 'vpcs': VPCS (Virtual PC Simulator)
- 'openvswitch': Open vSwitch"""
            }
        },
        "required": ["device_type"]
    }
}

GET_COMMON_MISTAKES_TOOL = {
    "name": "get_common_mistakes",
    "description": """Get information about common mistakes and how to avoid them.
Covers:
- Configuration mistakes
- Design errors
- GNS3-specific pitfalls
- Best practice violations""",
    "input_schema": {
        "type": "object",
        "properties": {
            "area": {
                "type": "string",
                "description": """The area to get common mistakes for. Examples:
- 'ospf': Common OSPF configuration mistakes
- 'bgp': Common BGP mistakes
- 'vlans': VLAN configuration errors
- 'ip_addressing': IP addressing mistakes
- 'subnetting': Subnetting errors
- 'routing': General routing mistakes
- 'switching': Switching errors
- 'gns3_setup': GNS3-specific mistakes
- 'console_access': Console connection issues
- 'general': General networking mistakes"""
            }
        },
        "required": ["area"]
    }
}

# Export all guidance tool definitions
GUIDANCE_TOOLS = [
    GET_GNS3_HELP_TOOL,
    EXPLAIN_CONCEPT_TOOL,
    GET_WORKFLOW_GUIDE_TOOL,
    GET_TROUBLESHOOTING_GUIDE_TOOL,
    GET_CONFIGURATION_EXAMPLE_TOOL,
    SUGGEST_NEXT_STEPS_TOOL,
    GET_DEVICE_QUICK_REFERENCE_TOOL,
    GET_COMMON_MISTAKES_TOOL,
]
