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
Configuration templates for common network scenarios
"""

# Basic router configuration
ROUTER_BASIC_CONFIG = """
! Basic router configuration
enable
configure terminal
hostname {hostname}
no ip domain-lookup
line console 0
 logging synchronous
 exec-timeout 0 0
exit
line vty 0 4
 logging synchronous
exit
end
write memory
"""

# OSPF configuration template
OSPF_CONFIG = """
! OSPF Configuration
configure terminal
router ospf {process_id}
 router-id {router_id}
 {networks}
 passive-interface Loopback0
exit
end
write memory
"""

# Example: networks = "network 10.0.0.0 0.0.255.255 area 0\n network 1.1.1.1 0.0.0.0 area 0"

# BGP configuration template
BGP_CONFIG = """
! BGP Configuration
configure terminal
router bgp {local_as}
 bgp router-id {router_id}
 {neighbors}
 {networks}
exit
end
write memory
"""

# Example neighbors = "neighbor 10.0.0.2 remote-as 65002\n neighbor 10.0.0.2 update-source GigabitEthernet0/0"
# Example networks = "network 1.1.1.1 mask 255.255.255.255"

# EIGRP configuration template
EIGRP_CONFIG = """
! EIGRP Configuration
configure terminal
router eigrp {as_number}
 {networks}
 passive-interface Loopback0
 no auto-summary
exit
end
write memory
"""

# VLAN configuration template
VLAN_CONFIG = """
! VLAN Configuration
configure terminal
vlan {vlan_id}
 name {vlan_name}
exit
end
write memory
"""

# SVI (Switch Virtual Interface) configuration
SVI_CONFIG = """
! SVI Configuration
configure terminal
ip routing
interface vlan {vlan_id}
 ip address {ip_address} {subnet_mask}
 no shutdown
exit
end
write memory
"""

# Trunk port configuration
TRUNK_PORT_CONFIG = """
! Trunk Port Configuration
configure terminal
interface {interface}
 switchport trunk encapsulation dot1q
 switchport mode trunk
 switchport trunk allowed vlan {vlans}
 no shutdown
exit
end
write memory
"""

# Access port configuration
ACCESS_PORT_CONFIG = """
! Access Port Configuration
configure terminal
interface {interface}
 switchport mode access
 switchport access vlan {vlan_id}
 spanning-tree portfast
 no shutdown
exit
end
write memory
"""

# Router-on-a-stick configuration
ROUTER_ON_STICK_CONFIG = """
! Router-on-a-Stick Configuration
configure terminal
interface {physical_interface}
 no ip address
 no shutdown
exit

{subinterfaces}

end
write memory
"""

# Example subinterfaces:
# interface GigabitEthernet0/0.10
#  encapsulation dot1Q 10
#  ip address 192.168.10.1 255.255.255.0
# exit

# NAT configuration (PAT)
NAT_PAT_CONFIG = """
! NAT/PAT Configuration
configure terminal
interface {inside_interface}
 ip nat inside
exit

interface {outside_interface}
 ip nat outside
exit

access-list 1 permit {inside_network} {wildcard}

ip nat inside source list 1 interface {outside_interface} overload
end
write memory
"""

# Static route configuration
STATIC_ROUTE_CONFIG = """
! Static Route Configuration
configure terminal
ip route {destination_network} {subnet_mask} {next_hop}
end
write memory
"""

# Default route configuration
DEFAULT_ROUTE_CONFIG = """
! Default Route Configuration
configure terminal
ip route 0.0.0.0 0.0.0.0 {next_hop}
end
write memory
"""

# ACL configuration (Extended)
EXTENDED_ACL_CONFIG = """
! Extended ACL Configuration
configure terminal
ip access-list extended {acl_name}
 {rules}
exit

interface {interface}
 ip access-group {acl_name} {direction}
exit
end
write memory
"""

# Example rules:
# deny tcp any any eq 23
# permit ip any any

# DHCP server configuration
DHCP_SERVER_CONFIG = """
! DHCP Server Configuration
configure terminal
ip dhcp excluded-address {start_excluded} {end_excluded}

ip dhcp pool {pool_name}
 network {network} {subnet_mask}
 default-router {gateway}
 dns-server {dns_server}
exit
end
write memory
"""

# Interface configuration with IP address
INTERFACE_CONFIG = """
! Interface Configuration
configure terminal
interface {interface}
 description {description}
 ip address {ip_address} {subnet_mask}
 no shutdown
exit
end
write memory
"""

# Loopback interface configuration
LOOPBACK_CONFIG = """
! Loopback Interface Configuration
configure terminal
interface Loopback0
 ip address {ip_address} 255.255.255.255
exit
end
write memory
"""

# Common scenarios

SCENARIO_BASIC_TWO_ROUTER = {
    "description": "Two routers connected with static routes",
    "topology": [
        {"type": "router", "name": "R1", "template": "Cisco IOSv"},
        {"type": "router", "name": "R2", "template": "Cisco IOSv"}
    ],
    "links": [
        {"src": "R1", "src_port": "GigabitEthernet0/0", "dst": "R2", "dst_port": "GigabitEthernet0/0"}
    ],
    "config_r1": [
        "configure terminal",
        "interface GigabitEthernet0/0",
        "ip address 10.0.12.1 255.255.255.252",
        "no shutdown",
        "exit",
        "interface Loopback0",
        "ip address 1.1.1.1 255.255.255.255",
        "exit",
        "ip route 2.2.2.2 255.255.255.255 10.0.12.2",
        "end",
        "write memory"
    ],
    "config_r2": [
        "configure terminal",
        "interface GigabitEthernet0/0",
        "ip address 10.0.12.2 255.255.255.252",
        "no shutdown",
        "exit",
        "interface Loopback0",
        "ip address 2.2.2.2 255.255.255.255",
        "exit",
        "ip route 1.1.1.1 255.255.255.255 10.0.12.1",
        "end",
        "write memory"
    ]
}

SCENARIO_TRIANGLE_OSPF = {
    "description": "Three routers in triangle topology running OSPF",
    "topology": [
        {"type": "router", "name": "R1", "template": "Cisco IOSv"},
        {"type": "router", "name": "R2", "template": "Cisco IOSv"},
        {"type": "router", "name": "R3", "template": "Cisco IOSv"}
    ],
    "links": [
        {"src": "R1", "src_port": "GigabitEthernet0/0", "dst": "R2", "dst_port": "GigabitEthernet0/0"},
        {"src": "R2", "src_port": "GigabitEthernet0/1", "dst": "R3", "dst_port": "GigabitEthernet0/0"},
        {"src": "R3", "src_port": "GigabitEthernet0/1", "dst": "R1", "dst_port": "GigabitEthernet0/1"}
    ]
}

__all__ = [
    'ROUTER_BASIC_CONFIG',
    'OSPF_CONFIG',
    'BGP_CONFIG',
    'EIGRP_CONFIG',
    'VLAN_CONFIG',
    'SVI_CONFIG',
    'TRUNK_PORT_CONFIG',
    'ACCESS_PORT_CONFIG',
    'ROUTER_ON_STICK_CONFIG',
    'NAT_PAT_CONFIG',
    'STATIC_ROUTE_CONFIG',
    'DEFAULT_ROUTE_CONFIG',
    'EXTENDED_ACL_CONFIG',
    'DHCP_SERVER_CONFIG',
    'INTERFACE_CONFIG',
    'LOOPBACK_CONFIG',
    'SCENARIO_BASIC_TWO_ROUTER',
    'SCENARIO_TRIANGLE_OSPF'
]
