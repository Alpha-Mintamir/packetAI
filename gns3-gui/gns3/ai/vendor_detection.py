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
Network device vendor/OS detection and command translation

Supports multiple network operating systems:
- Cisco IOS / IOS-XE / IOS-XR / NX-OS
- Juniper JunOS
- Arista EOS
- MikroTik RouterOS
- VyOS
- Linux (various distros)
- VPCS (GNS3 Virtual PC)
- Open vSwitch
"""

import re
import logging
from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Callable

log = logging.getLogger(__name__)


class VendorOS(Enum):
    """Supported network operating systems"""
    UNKNOWN = "unknown"
    
    # Cisco
    CISCO_IOS = "cisco_ios"
    CISCO_IOSXE = "cisco_iosxe"
    CISCO_IOSXR = "cisco_iosxr"
    CISCO_NXOS = "cisco_nxos"
    CISCO_ASA = "cisco_asa"
    
    # Juniper
    JUNIPER_JUNOS = "juniper_junos"
    
    # Arista
    ARISTA_EOS = "arista_eos"
    
    # MikroTik
    MIKROTIK_ROUTEROS = "mikrotik_routeros"
    
    # VyOS
    VYOS = "vyos"
    
    # Linux
    LINUX_GENERIC = "linux_generic"
    LINUX_ALPINE = "linux_alpine"
    LINUX_UBUNTU = "linux_ubuntu"
    LINUX_DEBIAN = "linux_debian"
    LINUX_CENTOS = "linux_centos"
    
    # GNS3 Specific
    VPCS = "vpcs"
    
    # Open vSwitch
    OVS = "openvswitch"
    
    # Fortinet
    FORTINET_FORTIOS = "fortinet_fortios"
    
    # Palo Alto
    PALOALTO_PANOS = "paloalto_panos"


@dataclass
class PromptPattern:
    """Defines a prompt pattern for OS detection"""
    pattern: str           # Regex pattern
    os_type: VendorOS      # Detected OS
    mode: str = "exec"     # Current mode (exec, privileged, config, etc.)
    priority: int = 100    # Higher = checked first


@dataclass
class VendorProfile:
    """Complete profile for a network vendor/OS"""
    os_type: VendorOS
    name: str
    description: str
    
    # Prompts (for detection and mode tracking)
    prompt_patterns: List[PromptPattern] = field(default_factory=list)
    
    # Command templates
    enter_config_mode: str = ""
    exit_config_mode: str = ""
    save_config: str = ""
    show_version: str = ""
    show_running_config: str = ""
    show_interfaces: str = ""
    ping_template: str = ""
    traceroute_template: str = ""
    
    # Pagination disable command (for show commands)
    disable_paging: str = ""
    
    # Line ending
    line_ending: str = "\n"
    
    # Expected bootup prompt (for initial detection)
    initial_prompt_hint: str = ""
    
    # Enable/privilege escalation
    enable_command: str = ""
    enable_prompt: str = ""
    
    # Error patterns
    error_patterns: List[str] = field(default_factory=list)
    
    # Success indicators
    success_patterns: List[str] = field(default_factory=list)


# ============================================================
# Vendor Profile Definitions
# ============================================================

CISCO_IOS_PROFILE = VendorProfile(
    os_type=VendorOS.CISCO_IOS,
    name="Cisco IOS",
    description="Cisco IOS (Internetwork Operating System)",
    prompt_patterns=[
        PromptPattern(r"^[\w\-]+>$", VendorOS.CISCO_IOS, "user_exec", 100),
        PromptPattern(r"^[\w\-]+#$", VendorOS.CISCO_IOS, "privileged_exec", 100),
        PromptPattern(r"^[\w\-]+\(config\)#$", VendorOS.CISCO_IOS, "global_config", 100),
        PromptPattern(r"^[\w\-]+\(config-[\w\-]+\)#$", VendorOS.CISCO_IOS, "sub_config", 100),
        PromptPattern(r"^[\w\-]+\(config-if\)#$", VendorOS.CISCO_IOS, "interface_config", 100),
        PromptPattern(r"^[\w\-]+\(config-router\)#$", VendorOS.CISCO_IOS, "router_config", 100),
        PromptPattern(r"^[\w\-]+\(config-line\)#$", VendorOS.CISCO_IOS, "line_config", 100),
    ],
    enter_config_mode="configure terminal",
    exit_config_mode="end",
    save_config="write memory",
    show_version="show version",
    show_running_config="show running-config",
    show_interfaces="show ip interface brief",
    ping_template="ping {destination} repeat {count}",
    traceroute_template="traceroute {destination}",
    disable_paging="terminal length 0",
    enable_command="enable",
    enable_prompt="Password:",
    error_patterns=[
        r"% Invalid input detected",
        r"% Ambiguous command",
        r"% Incomplete command",
        r"% Unknown command",
        r"% Access denied",
    ],
    success_patterns=[
        r"^\[OK\]$",
        r"^Building configuration\.\.\.",
    ],
    initial_prompt_hint="Router>",
)

CISCO_NXOS_PROFILE = VendorProfile(
    os_type=VendorOS.CISCO_NXOS,
    name="Cisco NX-OS",
    description="Cisco NX-OS (Nexus Operating System)",
    prompt_patterns=[
        PromptPattern(r"^[\w\-]+# ?$", VendorOS.CISCO_NXOS, "exec", 90),
        PromptPattern(r"^[\w\-]+\(config\)# ?$", VendorOS.CISCO_NXOS, "global_config", 90),
        PromptPattern(r"^[\w\-]+\(config-[\w\-]+\)# ?$", VendorOS.CISCO_NXOS, "sub_config", 90),
    ],
    enter_config_mode="configure terminal",
    exit_config_mode="end",
    save_config="copy running-config startup-config",
    show_version="show version",
    show_running_config="show running-config",
    show_interfaces="show ip interface brief",
    ping_template="ping {destination} count {count}",
    traceroute_template="traceroute {destination}",
    disable_paging="terminal length 0",
    error_patterns=[
        r"% Invalid command",
        r"% Incomplete command",
    ],
)

JUNIPER_JUNOS_PROFILE = VendorProfile(
    os_type=VendorOS.JUNIPER_JUNOS,
    name="Juniper JunOS",
    description="Juniper Networks JunOS",
    prompt_patterns=[
        PromptPattern(r"^[\w@\-]+> ?$", VendorOS.JUNIPER_JUNOS, "operational", 100),
        PromptPattern(r"^[\w@\-]+# ?$", VendorOS.JUNIPER_JUNOS, "configuration", 100),
        PromptPattern(r"^\[edit\]$", VendorOS.JUNIPER_JUNOS, "configuration", 90),
        PromptPattern(r"^\[edit [\w\-\/ ]+\]$", VendorOS.JUNIPER_JUNOS, "configuration", 90),
    ],
    enter_config_mode="configure",
    exit_config_mode="exit",
    save_config="commit",
    show_version="show version",
    show_running_config="show configuration",
    show_interfaces="show interfaces terse",
    ping_template="ping {destination} count {count}",
    traceroute_template="traceroute {destination}",
    disable_paging="set cli screen-length 0",
    error_patterns=[
        r"syntax error",
        r"unknown command",
        r"error:",
        r"invalid",
    ],
    success_patterns=[
        r"commit complete",
    ],
    initial_prompt_hint="user@router>",
)

ARISTA_EOS_PROFILE = VendorProfile(
    os_type=VendorOS.ARISTA_EOS,
    name="Arista EOS",
    description="Arista Extensible Operating System",
    prompt_patterns=[
        PromptPattern(r"^[\w\-]+>$", VendorOS.ARISTA_EOS, "user_exec", 95),
        PromptPattern(r"^[\w\-]+#$", VendorOS.ARISTA_EOS, "privileged_exec", 95),
        PromptPattern(r"^[\w\-]+\(config\)#$", VendorOS.ARISTA_EOS, "global_config", 95),
        PromptPattern(r"^[\w\-]+\(config-[\w\-]+\)#$", VendorOS.ARISTA_EOS, "sub_config", 95),
    ],
    enter_config_mode="configure terminal",
    exit_config_mode="end",
    save_config="write memory",
    show_version="show version",
    show_running_config="show running-config",
    show_interfaces="show ip interface brief",
    ping_template="ping {destination} repeat {count}",
    traceroute_template="traceroute {destination}",
    disable_paging="terminal length 0",
    enable_command="enable",
    error_patterns=[
        r"% Invalid input",
        r"% Ambiguous command",
    ],
)

MIKROTIK_ROUTEROS_PROFILE = VendorProfile(
    os_type=VendorOS.MIKROTIK_ROUTEROS,
    name="MikroTik RouterOS",
    description="MikroTik RouterOS",
    prompt_patterns=[
        PromptPattern(r"^\[[\w@\-\.]+\] > ?$", VendorOS.MIKROTIK_ROUTEROS, "root", 100),
        PromptPattern(r"^\[[\w@\-\.]+\] /[\w\-/]* ?> ?$", VendorOS.MIKROTIK_ROUTEROS, "submenu", 100),
    ],
    enter_config_mode="",  # RouterOS has no config mode
    exit_config_mode="/",
    save_config="",  # Auto-save
    show_version="/system resource print",
    show_running_config="/export",
    show_interfaces="/interface print",
    ping_template="/ping {destination} count={count}",
    traceroute_template="/tool traceroute {destination}",
    disable_paging="",  # Not needed
    error_patterns=[
        r"bad command name",
        r"syntax error",
        r"expected end of command",
    ],
    initial_prompt_hint="[admin@MikroTik] >",
)

VYOS_PROFILE = VendorProfile(
    os_type=VendorOS.VYOS,
    name="VyOS",
    description="VyOS Network Operating System",
    prompt_patterns=[
        PromptPattern(r"^[\w@\-]+\$ ?$", VendorOS.VYOS, "operational", 100),
        PromptPattern(r"^[\w@\-]+# ?$", VendorOS.VYOS, "configuration", 100),
        PromptPattern(r"^\[edit\]$", VendorOS.VYOS, "configuration", 90),
        PromptPattern(r"^\[edit [\w\-\/ ]+\]$", VendorOS.VYOS, "configuration", 90),
    ],
    enter_config_mode="configure",
    exit_config_mode="exit",
    save_config="commit ; save",
    show_version="show version",
    show_running_config="show configuration",
    show_interfaces="show interfaces",
    ping_template="ping {destination} count {count}",
    traceroute_template="traceroute {destination}",
    disable_paging="set terminal length 0",
    error_patterns=[
        r"Invalid command:",
        r"Command failed:",
    ],
    success_patterns=[
        r"Done",
        r"Saving configuration",
    ],
)

LINUX_GENERIC_PROFILE = VendorProfile(
    os_type=VendorOS.LINUX_GENERIC,
    name="Linux",
    description="Generic Linux distribution",
    prompt_patterns=[
        PromptPattern(r"^[\w@\-\.]+:[\~\/\w]+\$ ?$", VendorOS.LINUX_GENERIC, "user", 80),
        PromptPattern(r"^[\w@\-\.]+:[\~\/\w]+# ?$", VendorOS.LINUX_GENERIC, "root", 80),
        PromptPattern(r"^root@[\w\-]+:[\~\/\w]+# ?$", VendorOS.LINUX_GENERIC, "root", 85),
        PromptPattern(r"^\$ ?$", VendorOS.LINUX_GENERIC, "user", 50),
        PromptPattern(r"^# ?$", VendorOS.LINUX_GENERIC, "root", 50),
        PromptPattern(r"^[\w\-]+:~# ?$", VendorOS.LINUX_GENERIC, "root", 85),
    ],
    enter_config_mode="",  # No config mode
    exit_config_mode="",
    save_config="",  # Commands are immediate
    show_version="uname -a",
    show_running_config="ip addr ; ip route",
    show_interfaces="ip -br addr",
    ping_template="ping -c {count} {destination}",
    traceroute_template="traceroute {destination}",
    disable_paging="",
    error_patterns=[
        r"command not found",
        r"No such file or directory",
        r"Permission denied",
        r"Operation not permitted",
    ],
    success_patterns=[
        r"^$",  # Empty line often means success
    ],
)

VPCS_PROFILE = VendorProfile(
    os_type=VendorOS.VPCS,
    name="VPCS",
    description="GNS3 Virtual PC Simulator",
    prompt_patterns=[
        PromptPattern(r"^[\w\-]+> ?$", VendorOS.VPCS, "normal", 110),
        PromptPattern(r"^VPCS> ?$", VendorOS.VPCS, "normal", 110),
        PromptPattern(r"^PC\d+> ?$", VendorOS.VPCS, "normal", 110),
    ],
    enter_config_mode="",  # No config mode
    exit_config_mode="",
    save_config="save",
    show_version="show",
    show_running_config="show",
    show_interfaces="show ip",
    ping_template="ping {destination} -c {count}",
    traceroute_template="trace {destination}",
    disable_paging="",
    error_patterns=[
        r"Invalid address",
        r"Bad command",
    ],
    initial_prompt_hint="PC1>",
)

FORTINET_FORTIOS_PROFILE = VendorProfile(
    os_type=VendorOS.FORTINET_FORTIOS,
    name="FortiOS",
    description="Fortinet FortiOS",
    prompt_patterns=[
        PromptPattern(r"^[\w\-]+ [#\$] ?$", VendorOS.FORTINET_FORTIOS, "cli", 90),
        PromptPattern(r"^[\w\-]+ \([\w\-]+\) [#\$] ?$", VendorOS.FORTINET_FORTIOS, "vdom", 90),
    ],
    enter_config_mode="config system global",
    exit_config_mode="end",
    save_config="",  # Auto-commit
    show_version="get system status",
    show_running_config="show full-configuration",
    show_interfaces="get system interface physical",
    ping_template="execute ping {destination}",
    traceroute_template="execute traceroute {destination}",
    disable_paging="config system console\nset output standard\nend",
    error_patterns=[
        r"command parse error",
        r"Unknown action",
    ],
)

# ============================================================
# Profile Registry
# ============================================================

ALL_VENDOR_PROFILES: Dict[VendorOS, VendorProfile] = {
    VendorOS.CISCO_IOS: CISCO_IOS_PROFILE,
    VendorOS.CISCO_NXOS: CISCO_NXOS_PROFILE,
    VendorOS.JUNIPER_JUNOS: JUNIPER_JUNOS_PROFILE,
    VendorOS.ARISTA_EOS: ARISTA_EOS_PROFILE,
    VendorOS.MIKROTIK_ROUTEROS: MIKROTIK_ROUTEROS_PROFILE,
    VendorOS.VYOS: VYOS_PROFILE,
    VendorOS.LINUX_GENERIC: LINUX_GENERIC_PROFILE,
    VendorOS.VPCS: VPCS_PROFILE,
    VendorOS.FORTINET_FORTIOS: FORTINET_FORTIOS_PROFILE,
}


class VendorDetector:
    """
    Detects the vendor/OS of a network device based on:
    1. Node template/type information
    2. Console output patterns
    3. Prompt analysis
    """
    
    # Template name patterns to OS mapping
    TEMPLATE_PATTERNS = [
        (r"(?i)cisco|ios|router|switch|c\d{4}", VendorOS.CISCO_IOS),
        (r"(?i)nexus|nx-?os|n\d{4}", VendorOS.CISCO_NXOS),
        (r"(?i)juniper|junos|srx|mx|qfx", VendorOS.JUNIPER_JUNOS),
        (r"(?i)arista|eos|veos", VendorOS.ARISTA_EOS),
        (r"(?i)mikrotik|routeros|chr", VendorOS.MIKROTIK_ROUTEROS),
        (r"(?i)vyos|vyatta", VendorOS.VYOS),
        (r"(?i)linux|ubuntu|debian|centos|alpine|docker", VendorOS.LINUX_GENERIC),
        (r"(?i)vpcs|vpc|virtual.?pc", VendorOS.VPCS),
        (r"(?i)fortinet|fortigate|fortios", VendorOS.FORTINET_FORTIOS),
    ]
    
    # Version string patterns for detection from "show version" output
    VERSION_PATTERNS = [
        (r"Cisco IOS.+Version", VendorOS.CISCO_IOS),
        (r"Cisco IOS XE", VendorOS.CISCO_IOSXE),
        (r"Cisco IOS XR", VendorOS.CISCO_IOSXR),
        (r"Cisco Nexus|NX-OS", VendorOS.CISCO_NXOS),
        (r"JUNOS", VendorOS.JUNIPER_JUNOS),
        (r"Arista|EOS", VendorOS.ARISTA_EOS),
        (r"MikroTik RouterOS", VendorOS.MIKROTIK_ROUTEROS),
        (r"VyOS", VendorOS.VYOS),
        (r"Linux version", VendorOS.LINUX_GENERIC),
        (r"VPCS|Virtual PC Simulator", VendorOS.VPCS),
        (r"FortiOS|Fortinet", VendorOS.FORTINET_FORTIOS),
    ]
    
    def __init__(self):
        self._cache: Dict[str, VendorOS] = {}
    
    def detect_from_template(self, template_name: str, node_type: str = "") -> VendorOS:
        """
        Detect vendor/OS from template name and node type
        
        :param template_name: Name of the device template
        :param node_type: Type of node (e.g., "qemu", "docker", "vpcs")
        :return: Detected VendorOS or UNKNOWN
        """
        combined = f"{template_name} {node_type}"
        
        # Check VPCS first (specific node type)
        if node_type.lower() == "vpcs":
            return VendorOS.VPCS
        
        # Check template patterns
        for pattern, os_type in self.TEMPLATE_PATTERNS:
            if re.search(pattern, combined):
                log.info(f"Detected {os_type.value} from template: {template_name}")
                return os_type
        
        # Default: if it looks like a router/switch template, assume Cisco IOS
        if re.search(r"(?i)^r\d+|^router|^sw\d+|^switch", template_name):
            log.info(f"Defaulting to Cisco IOS for: {template_name}")
            return VendorOS.CISCO_IOS
        
        return VendorOS.UNKNOWN
    
    def detect_from_prompt(self, prompt: str) -> Optional[tuple]:
        """
        Detect vendor/OS from a command prompt
        
        :param prompt: Current prompt text
        :return: Tuple of (VendorOS, mode) or None if not detected
        """
        prompt = prompt.strip()
        
        # Collect all matching patterns
        matches = []
        for os_type, profile in ALL_VENDOR_PROFILES.items():
            for pp in profile.prompt_patterns:
                if re.match(pp.pattern, prompt):
                    matches.append((pp.priority, pp.os_type, pp.mode))
        
        if matches:
            # Return highest priority match
            matches.sort(reverse=True, key=lambda x: x[0])
            _, os_type, mode = matches[0]
            return (os_type, mode)
        
        return None
    
    def detect_from_version_output(self, output: str) -> VendorOS:
        """
        Detect vendor/OS from show version / uname output
        
        :param output: Output from version command
        :return: Detected VendorOS
        """
        for pattern, os_type in self.VERSION_PATTERNS:
            if re.search(pattern, output, re.IGNORECASE):
                log.info(f"Detected {os_type.value} from version output")
                return os_type
        
        return VendorOS.UNKNOWN
    
    def get_profile(self, os_type: VendorOS) -> Optional[VendorProfile]:
        """
        Get the vendor profile for an OS type
        
        :param os_type: VendorOS enum value
        :return: VendorProfile or None
        """
        return ALL_VENDOR_PROFILES.get(os_type)
    
    def get_profile_by_name(self, name: str) -> Optional[VendorProfile]:
        """
        Get vendor profile by OS name string
        
        :param name: OS name (e.g., "cisco_ios", "juniper_junos")
        :return: VendorProfile or None
        """
        try:
            os_type = VendorOS(name.lower())
            return ALL_VENDOR_PROFILES.get(os_type)
        except ValueError:
            return None
    
    def cache_detection(self, node_id: str, os_type: VendorOS):
        """Cache a detection result"""
        self._cache[node_id] = os_type
    
    def get_cached(self, node_id: str) -> Optional[VendorOS]:
        """Get cached detection result"""
        return self._cache.get(node_id)
    
    def clear_cache(self, node_id: str = None):
        """Clear detection cache"""
        if node_id:
            self._cache.pop(node_id, None)
        else:
            self._cache.clear()


class CommandTranslator:
    """
    Translates generic network commands to vendor-specific syntax
    """
    
    def __init__(self, detector: VendorDetector = None):
        self._detector = detector or VendorDetector()
    
    def get_config_commands(self, os_type: VendorOS, commands: List[str]) -> List[str]:
        """
        Wrap commands with config mode entry/exit if needed
        
        :param os_type: Target OS
        :param commands: List of configuration commands
        :return: Complete command list with mode transitions
        """
        profile = self._detector.get_profile(os_type)
        if not profile:
            return commands
        
        result = []
        
        # Disable paging first
        if profile.disable_paging:
            result.append(profile.disable_paging)
        
        # Enter config mode if needed
        if profile.enter_config_mode:
            result.append(profile.enter_config_mode)
        
        # Add commands
        result.extend(commands)
        
        # Exit config mode
        if profile.exit_config_mode:
            result.append(profile.exit_config_mode)
        
        return result
    
    def translate_ping(self, os_type: VendorOS, destination: str, count: int = 5) -> str:
        """Generate vendor-specific ping command"""
        profile = self._detector.get_profile(os_type)
        if not profile or not profile.ping_template:
            return f"ping {destination}"
        
        return profile.ping_template.format(destination=destination, count=count)
    
    def translate_traceroute(self, os_type: VendorOS, destination: str) -> str:
        """Generate vendor-specific traceroute command"""
        profile = self._detector.get_profile(os_type)
        if not profile or not profile.traceroute_template:
            return f"traceroute {destination}"
        
        return profile.traceroute_template.format(destination=destination)
    
    def translate_show_running(self, os_type: VendorOS) -> str:
        """Get show running config command for OS"""
        profile = self._detector.get_profile(os_type)
        if not profile:
            return "show running-config"
        
        return profile.show_running_config
    
    def translate_save_config(self, os_type: VendorOS) -> str:
        """Get save config command for OS"""
        profile = self._detector.get_profile(os_type)
        if not profile:
            return "write memory"
        
        return profile.save_config
    
    def translate_show_interfaces(self, os_type: VendorOS) -> str:
        """Get show interfaces command for OS"""
        profile = self._detector.get_profile(os_type)
        if not profile:
            return "show ip interface brief"
        
        return profile.show_interfaces
    
    def check_for_errors(self, os_type: VendorOS, output: str) -> Optional[str]:
        """
        Check command output for error patterns
        
        :param os_type: OS type
        :param output: Command output
        :return: Error message if found, None otherwise
        """
        profile = self._detector.get_profile(os_type)
        if not profile:
            return None
        
        for pattern in profile.error_patterns:
            match = re.search(pattern, output, re.MULTILINE | re.IGNORECASE)
            if match:
                return match.group(0)
        
        return None
    
    def check_for_success(self, os_type: VendorOS, output: str) -> bool:
        """
        Check if command output indicates success
        
        :param os_type: OS type
        :param output: Command output
        :return: True if success pattern found
        """
        profile = self._detector.get_profile(os_type)
        if not profile or not profile.success_patterns:
            return True  # No specific success pattern, assume OK
        
        for pattern in profile.success_patterns:
            if re.search(pattern, output, re.MULTILINE):
                return True
        
        return False


# Singleton instances for easy access
_detector_instance: Optional[VendorDetector] = None
_translator_instance: Optional[CommandTranslator] = None


def get_vendor_detector() -> VendorDetector:
    """Get singleton VendorDetector instance"""
    global _detector_instance
    if _detector_instance is None:
        _detector_instance = VendorDetector()
    return _detector_instance


def get_command_translator() -> CommandTranslator:
    """Get singleton CommandTranslator instance"""
    global _translator_instance
    if _translator_instance is None:
        _translator_instance = CommandTranslator(get_vendor_detector())
    return _translator_instance
