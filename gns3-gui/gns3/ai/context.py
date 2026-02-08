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
Context engine for injecting topology state and available resources into AI prompts

Implements Notion-style block-based intelligence:
- Treats topology elements as structured "blocks" with metadata and relationships
- Provides semantic understanding of node relationships, not just raw data
- Enables the AI to reason about network topology intelligently

Enhanced with:
- @ mention parsing for targeted context injection
- Selection-based context from canvas
- Focused context generation for mentioned items
- Context caching for performance
- Progressive detail levels (minimal, normal, detailed)
- Token-aware context building
"""

import hashlib
import json
import logging
import re
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Any, Optional, Set, Callable
from collections import defaultdict

from ..topology import Topology
from ..template_manager import TemplateManager

log = logging.getLogger(__name__)


class DetailLevel(Enum):
    """Context detail levels for token budget management"""
    MINIMAL = "minimal"    # Just node names and counts
    NORMAL = "normal"      # Standard detail (connections, status)
    DETAILED = "detailed"  # Full port info, positions, etc.


@dataclass
class CacheEntry:
    """A cached context entry with metadata"""
    content: str
    token_count: int
    created_at: float = field(default_factory=time.time)
    detail_level: DetailLevel = DetailLevel.NORMAL
    
    def is_expired(self, max_age_seconds: float = 30.0) -> bool:
        """Check if cache entry has expired"""
        return (time.time() - self.created_at) > max_age_seconds


class ContextCache:
    """
    Cache for context strings to avoid rebuilding on every request.
    
    Invalidates automatically when topology changes.
    """
    
    # Cache expiry time in seconds
    DEFAULT_CACHE_TTL = 30.0
    
    def __init__(self):
        self._cache: Dict[str, CacheEntry] = {}
        self._topology_hash: Optional[str] = None
        self._last_node_count: int = 0
        self._last_link_count: int = 0
    
    def get(self, key: str, detail_level: DetailLevel = DetailLevel.NORMAL) -> Optional[str]:
        """
        Get cached context if available and valid.
        
        :param key: Cache key (e.g., "full_context", "topology")
        :param detail_level: Required detail level
        :return: Cached content or None
        """
        cache_key = f"{key}:{detail_level.value}"
        entry = self._cache.get(cache_key)
        
        if entry is None:
            return None
        
        if entry.is_expired(self.DEFAULT_CACHE_TTL):
            del self._cache[cache_key]
            return None
        
        return entry.content
    
    def set(
        self,
        key: str,
        content: str,
        token_count: int = 0,
        detail_level: DetailLevel = DetailLevel.NORMAL
    ):
        """
        Store content in cache.
        
        :param key: Cache key
        :param content: Content to cache
        :param token_count: Token count of content
        :param detail_level: Detail level of content
        """
        cache_key = f"{key}:{detail_level.value}"
        self._cache[cache_key] = CacheEntry(
            content=content,
            token_count=token_count,
            detail_level=detail_level
        )
    
    def get_token_count(self, key: str, detail_level: DetailLevel = DetailLevel.NORMAL) -> Optional[int]:
        """Get cached token count if available"""
        cache_key = f"{key}:{detail_level.value}"
        entry = self._cache.get(cache_key)
        return entry.token_count if entry else None
    
    def invalidate(self, key: Optional[str] = None):
        """
        Invalidate cache entries.
        
        :param key: Specific key to invalidate, or None for all
        """
        if key is None:
            self._cache.clear()
            self._topology_hash = None
        else:
            # Remove all entries for this key (all detail levels)
            keys_to_remove = [k for k in self._cache if k.startswith(f"{key}:")]
            for k in keys_to_remove:
                del self._cache[k]
    
    def check_topology_changed(self, nodes: List, links: List) -> bool:
        """
        Check if topology has changed since last cache.
        
        :param nodes: Current nodes list
        :param links: Current links list
        :return: True if topology changed
        """
        current_node_count = len(nodes)
        current_link_count = len(links)
        
        # Quick check: count changed?
        if current_node_count != self._last_node_count or \
           current_link_count != self._last_link_count:
            self._last_node_count = current_node_count
            self._last_link_count = current_link_count
            self.invalidate()
            return True
        
        # Deeper check: compute hash of topology structure
        current_hash = self._compute_topology_hash(nodes, links)
        if current_hash != self._topology_hash:
            self._topology_hash = current_hash
            self.invalidate()
            return True
        
        return False
    
    def _compute_topology_hash(self, nodes: List, links: List) -> str:
        """Compute a hash of the topology structure"""
        try:
            # Build a hashable representation
            node_data = []
            for node in nodes:
                node_data.append((
                    node.name(),
                    node.status(),
                    node.node_type() if hasattr(node, 'node_type') else ""
                ))
            
            link_data = []
            for link in links:
                link_data.append((
                    link.sourceNode().name(),
                    link.sourcePort().shortName(),
                    link.destinationNode().name(),
                    link.destinationPort().shortName()
                ))
            
            # Sort for consistent ordering
            node_data.sort()
            link_data.sort()
            
            # Create hash
            content = json.dumps({"nodes": node_data, "links": link_data})
            return hashlib.md5(content.encode()).hexdigest()
        except Exception as e:
            log.warning(f"Failed to compute topology hash: {e}")
            return str(time.time())  # Force cache miss on error


# Pattern to extract @ mentions from user messages
MENTION_PATTERN = re.compile(r'@([\w:/-]+)')

# Pattern for interface mentions (e.g., @R1:Gi0/0)
INTERFACE_MENTION_PATTERN = re.compile(r'@([\w-]+):([\w/]+)')

# Pattern for link mentions (e.g., @R1--R2)
LINK_MENTION_PATTERN = re.compile(r'@([\w-]+)--([\w-]+)')


class ContextEngine:
    """
    Builds context information to inject into AI prompts.
    
    Enhanced with:
    - @ mention parsing for focused context
    - Selection context from canvas
    - Detailed context for mentioned items
    - Context caching for performance
    - Progressive detail levels
    - Token-aware context building
    """
    
    # Default token estimator (4 chars per token)
    DEFAULT_CHARS_PER_TOKEN = 3.5
    
    def __init__(self, token_counter: Optional[Callable[[str], int]] = None):
        """
        Initialize context engine.
        
        :param token_counter: Optional function to count tokens (text -> int)
        """
        self._topology = Topology.instance()
        self._template_manager = TemplateManager.instance()
        self._selected_nodes: List[str] = []  # Currently selected nodes on canvas
        self._mentioned_items: Dict[str, Any] = {}  # Parsed mentions from message
        self._cache = ContextCache()
        self._token_counter = token_counter or self._default_token_counter
    
    def _default_token_counter(self, text: str) -> int:
        """Default token counter using character estimation"""
        if not text:
            return 0
        return int(len(text) / self.DEFAULT_CHARS_PER_TOKEN) + 1
    
    def set_token_counter(self, counter: Callable[[str], int]):
        """Set a custom token counter function"""
        self._token_counter = counter
    
    def invalidate_cache(self):
        """Force cache invalidation (call after topology changes)"""
        self._cache.invalidate()
    
    def get_topology_context(
        self,
        detail_level: DetailLevel = DetailLevel.NORMAL,
        use_cache: bool = True
    ) -> str:
        """
        Generate a markdown description of the current topology.
        
        :param detail_level: Level of detail to include
        :param use_cache: Whether to use cached version if available
        :return: Markdown-formatted topology state
        """
        nodes = self._topology.nodes()
        links = self._topology.links()
        
        # Check cache validity
        self._cache.check_topology_changed(nodes, links)
        
        # Try cache first
        if use_cache:
            cached = self._cache.get("topology", detail_level)
            if cached:
                return cached
        
        # Build context based on detail level
        if detail_level == DetailLevel.MINIMAL:
            context = self._build_minimal_topology_context(nodes, links)
        elif detail_level == DetailLevel.DETAILED:
            context = self._build_detailed_topology_context(nodes, links)
        else:
            context = self._build_normal_topology_context(nodes, links)
        
        # Cache the result
        token_count = self._token_counter(context)
        self._cache.set("topology", context, token_count, detail_level)
        
        return context
    
    def _build_minimal_topology_context(self, nodes: List, links: List) -> str:
        """Build minimal topology context (just names and counts)"""
        if not nodes:
            return "## Topology\n\nEmpty (no nodes).\n"
        
        node_names = [n.name() for n in nodes]
        started_count = len([n for n in nodes if n.status() == "started"])
        
        context = "## Topology\n\n"
        context += f"**Nodes ({len(nodes)}):** {', '.join(node_names)}\n"
        context += f"**Links:** {len(links)}\n"
        context += f"**Status:** {started_count}/{len(nodes)} running\n"
        
        return context
    
    def _build_normal_topology_context(self, nodes: List, links: List) -> str:
        """Build normal topology context (standard detail)"""
        if not nodes:
            return "## Current Topology\n\nThe topology is empty (no nodes or links).\n"
        
        context = "## Current Topology\n\n"
        context += f"**Total nodes:** {len(nodes)}\n"
        context += f"**Total links:** {len(links)}\n\n"
        
        # Group nodes by status
        started_nodes = [n for n in nodes if n.status() == "started"]
        stopped_nodes = [n for n in nodes if n.status() == "stopped"]
        
        # List nodes
        context += "### Nodes\n\n"
        
        if started_nodes:
            context += "**Started nodes:**\n"
            for node in started_nodes:
                node_type = node.node_type() if hasattr(node, 'node_type') else "unknown"
                context += f"- **{node.name()}** ({node_type})\n"
                
                # List ports and connections
                ports_with_links = [p for p in node.ports() if p.link()]
                if ports_with_links:
                    for port in ports_with_links:
                        dest_node = port.destinationNode()
                        if dest_node:
                            context += f"  - {port.shortName()} → {dest_node.name()}\n"
            context += "\n"
        
        if stopped_nodes:
            context += "**Stopped nodes:**\n"
            for node in stopped_nodes:
                node_type = node.node_type() if hasattr(node, 'node_type') else "unknown"
                context += f"- **{node.name()}** ({node_type})\n"
            context += "\n"
        
        # List links
        if links:
            context += "### Links\n\n"
            for link in links:
                source = link.sourceNode().name()
                source_port = link.sourcePort().shortName()
                dest = link.destinationNode().name()
                dest_port = link.destinationPort().shortName()
                context += f"- {source}[{source_port}] ↔ {dest}[{dest_port}]\n"
        
        return context
    
    def _build_detailed_topology_context(self, nodes: List, links: List) -> str:
        """Build detailed topology context (full information)"""
        if not nodes:
            return "## Current Topology\n\nThe topology is empty (no nodes or links).\n"
        
        context = "## Current Topology (Detailed)\n\n"
        context += f"**Total nodes:** {len(nodes)}\n"
        context += f"**Total links:** {len(links)}\n\n"
        
        # Detailed node information
        context += "### Nodes\n\n"
        for node in nodes:
            node_type = node.node_type() if hasattr(node, 'node_type') else "unknown"
            context += f"#### {node.name()}\n\n"
            context += f"- **Type:** {node_type}\n"
            context += f"- **Status:** {node.status()}\n"
            
            if hasattr(node, 'x') and hasattr(node, 'y'):
                context += f"- **Position:** ({node.x()}, {node.y()})\n"
            
            if hasattr(node, 'node_id'):
                context += f"- **ID:** {node.node_id()}\n"
            
            # All ports with full details
            ports = node.ports()
            if ports:
                context += f"- **Ports ({len(ports)}):**\n"
                for port in ports:
                    status = "connected" if port.link() else "available"
                    context += f"  - {port.name()} ({port.shortName()}) - {status}\n"
                    if port.link():
                        dest_node = port.destinationNode()
                        dest_port = port.destinationPort()
                        if dest_node:
                            context += f"    → {dest_node.name()}[{dest_port.shortName()}]\n"
            
            context += "\n"
        
        # Detailed link information
        if links:
            context += "### Links\n\n"
            for i, link in enumerate(links, 1):
                source = link.sourceNode().name()
                source_port = link.sourcePort().shortName()
                dest = link.destinationNode().name()
                dest_port = link.destinationPort().shortName()
                context += f"{i}. {source}[{source_port}] ↔ {dest}[{dest_port}]\n"
        
        return context
    
    def get_available_templates(
        self,
        detail_level: DetailLevel = DetailLevel.NORMAL,
        use_cache: bool = True
    ) -> str:
        """
        Generate a markdown description of available device templates.
        
        :param detail_level: Level of detail to include
        :param use_cache: Whether to use cached version if available
        :return: Markdown-formatted list of templates
        """
        # Try cache first
        if use_cache:
            cached = self._cache.get("templates", detail_level)
            if cached:
                return cached
        
        templates = self._template_manager.templates()
        
        if not templates:
            return "## Available Device Templates\n\nNo templates available. Check GNS3 server connection.\n"
        
        # Group templates by category
        templates_by_category: Dict[str, List] = {}
        
        for template_id, template in templates.items():
            category = template.category() if hasattr(template, 'category') else "Other"
            if category not in templates_by_category:
                templates_by_category[category] = []
            
            templates_by_category[category].append({
                "name": template.name(),
                "type": template.template_type() if hasattr(template, 'template_type') else "unknown"
            })
        
        # Build context based on detail level
        if detail_level == DetailLevel.MINIMAL:
            # Just list template names
            all_names = [t.name() for t in templates.values()]
            context = f"## Templates ({len(templates)})\n\n"
            context += ", ".join(sorted(all_names)[:20])
            if len(all_names) > 20:
                context += f" (+{len(all_names) - 20} more)"
            context += "\n"
        else:
            # Normal/Detailed: Full categorized list
            context = "## Available Device Templates\n\n"
            context += f"**Total templates:** {len(templates)}\n\n"
            
            # Sort categories
            for category in sorted(templates_by_category.keys()):
                template_list = templates_by_category[category]
                context += f"### {category}\n\n"
                
                # Sort templates by name within category
                for template_info in sorted(template_list, key=lambda t: t["name"]):
                    context += f"- **{template_info['name']}** ({template_info['type']})\n"
                
                context += "\n"
        
        # Cache the result
        token_count = self._token_counter(context)
        self._cache.set("templates", context, token_count, detail_level)
        
        return context
    
    def get_project_context(self) -> str:
        """
        Generate project information context
        
        :return: Markdown-formatted project info
        """
        project = self._topology.project()
        
        if not project:
            return "## Project\n\nNo project is currently open.\n"
        
        context = "## Project\n\n"
        context += f"**Name:** {project.name()}\n"
        
        if hasattr(project, 'path') and project.path():
            context += f"**Path:** {project.path()}\n"
        
        return context
    
    def get_full_context(
        self,
        detail_level: DetailLevel = DetailLevel.NORMAL,
        use_cache: bool = True
    ) -> str:
        """
        Get complete context including topology, templates, and project info.
        
        Includes a semantic summary (Notion-style) for better AI understanding
        of the current topology state.
        
        :param detail_level: Level of detail to include
        :param use_cache: Whether to use cached version if available
        :return: Full markdown-formatted context
        """
        # Try cache first
        if use_cache:
            cached = self._cache.get("full_context", detail_level)
            if cached:
                return cached
        
        parts = [
            self.get_project_context(),
            self._get_semantic_context_section(),
            self.get_topology_context(detail_level, use_cache=False),
            self.get_available_templates(detail_level, use_cache=False)
        ]
        
        context = "\n".join(parts)
        
        # Cache the result
        token_count = self._token_counter(context)
        self._cache.set("full_context", context, token_count, detail_level)
        
        return context
    
    def get_context_within_budget(
        self,
        max_tokens: int,
        include_templates: bool = True,
        include_semantic: bool = True
    ) -> str:
        """
        Build context that fits within a token budget.
        
        Progressively reduces detail level to fit within budget.
        Priority: project > semantic > topology > templates
        
        :param max_tokens: Maximum tokens allowed for context
        :param include_templates: Whether to include template list
        :param include_semantic: Whether to include semantic summary
        :return: Context string within token budget
        """
        nodes = self._topology.nodes()
        links = self._topology.links()
        
        # Check cache for topology changes
        self._cache.check_topology_changed(nodes, links)
        
        # Start with minimal required context
        project_context = self.get_project_context()
        project_tokens = self._token_counter(project_context)
        
        if project_tokens >= max_tokens:
            # Even project context is too big, return truncated
            return project_context[:max_tokens * 3]  # Rough char estimate
        
        remaining_budget = max_tokens - project_tokens
        parts = [project_context]
        
        # Try detailed topology first, then reduce detail if needed
        for detail_level in [DetailLevel.DETAILED, DetailLevel.NORMAL, DetailLevel.MINIMAL]:
            topology_context = self.get_topology_context(detail_level)
            topology_tokens = self._token_counter(topology_context)
            
            if topology_tokens <= remaining_budget * 0.6:  # Leave room for other context
                parts.append(topology_context)
                remaining_budget -= topology_tokens
                break
        else:
            # Even minimal is too big, use it anyway
            parts.append(self.get_topology_context(DetailLevel.MINIMAL))
            remaining_budget -= self._token_counter(parts[-1])
        
        # Add semantic summary if budget allows
        if include_semantic and remaining_budget > 200:
            semantic_context = self._get_semantic_context_section()
            semantic_tokens = self._token_counter(semantic_context)
            
            if semantic_tokens <= remaining_budget * 0.4:
                # Insert after project, before topology
                parts.insert(1, semantic_context)
                remaining_budget -= semantic_tokens
        
        # Add templates if budget allows
        if include_templates and remaining_budget > 300:
            for detail_level in [DetailLevel.NORMAL, DetailLevel.MINIMAL]:
                template_context = self.get_available_templates(detail_level)
                template_tokens = self._token_counter(template_context)
                
                if template_tokens <= remaining_budget:
                    parts.append(template_context)
                    break
        
        return "\n".join(parts)
    
    def estimate_context_tokens(self, detail_level: DetailLevel = DetailLevel.NORMAL) -> int:
        """
        Estimate token count for full context at given detail level.
        
        Uses cache if available, otherwise computes.
        
        :param detail_level: Detail level to estimate for
        :return: Estimated token count
        """
        # Check cache first
        cached_count = self._cache.get_token_count("full_context", detail_level)
        if cached_count:
            return cached_count
        
        # Compute by generating context
        context = self.get_full_context(detail_level)
        return self._token_counter(context)
    
    def _get_semantic_context_section(self) -> str:
        """
        Generate a semantic understanding section.
        
        This helps the AI understand what has been done and what might be needed.
        
        :return: Markdown-formatted semantic context
        """
        summary = self.get_semantic_summary()
        
        context = "## Topology Understanding\n\n"
        context += f"{summary}\n"
        
        # Add hints about available actions based on current state
        nodes = self._topology.nodes()
        links = self._topology.links()
        
        if not nodes:
            context += "\n**Available Actions:** Create nodes using available templates.\n"
        elif len(nodes) >= 2 and not links:
            node_names = [n.name() for n in nodes[:3]]
            context += f"\n**Suggestion:** Nodes exist but are not connected. Consider creating links between {', '.join(node_names)}.\n"
        elif nodes and all(n.status() == "stopped" for n in nodes):
            context += "\n**Note:** All nodes are stopped. Start them to make the network operational.\n"
        
        return context
    
    def get_node_details(self, node_name: str) -> str:
        """
        Get detailed information about a specific node
        
        :param node_name: Name of the node
        :return: Markdown-formatted node details
        """
        node = None
        for n in self._topology.nodes():
            if n.name() == node_name:
                node = n
                break
        
        if not node:
            return f"Node '{node_name}' not found.\n"
        
        context = f"## Node: {node.name()}\n\n"
        context += f"**Type:** {node.node_type() if hasattr(node, 'node_type') else 'unknown'}\n"
        context += f"**Status:** {node.status()}\n"
        
        if hasattr(node, 'x') and hasattr(node, 'y'):
            context += f"**Position:** ({node.x()}, {node.y()})\n"
        
        # List ports
        ports = node.ports()
        if ports:
            context += f"\n**Ports ({len(ports)}):**\n\n"
            for port in ports:
                status = "connected" if port.link() else "free"
                context += f"- {port.name()} ({port.shortName()}) - {status}\n"
                
                if port.link():
                    dest_node = port.destinationNode()
                    if dest_node:
                        dest_port = port.destinationPort()
                        context += f"  → {dest_node.name()}[{dest_port.shortName()}]\n"
        
        return context
    
    # ========== Notion-Style Block-Based Intelligence ==========
    
    def get_topology_blocks(self) -> List[Dict[str, Any]]:
        """
        Get topology as structured blocks (Notion-style).
        
        Each node is treated as a "block" with:
        - Properties (name, type, status, position)
        - Relationships (connections to other nodes)
        - Metadata (available ports, node ID)
        
        This enables semantic understanding of the network topology.
        
        :return: List of node blocks with full metadata
        """
        nodes = self._topology.nodes()
        blocks = []
        
        for node in nodes:
            # Build port information with connection details
            ports = []
            connected_nodes = []
            
            for port in node.ports():
                port_info = {
                    "name": port.name(),
                    "short_name": port.shortName(),
                    "is_connected": bool(port.link()),
                    "connected_to": None
                }
                
                if port.link():
                    dest_node = port.destinationNode()
                    dest_port = port.destinationPort()
                    if dest_node:
                        port_info["connected_to"] = {
                            "node": dest_node.name(),
                            "port": dest_port.shortName() if dest_port else None
                        }
                        if dest_node.name() not in connected_nodes:
                            connected_nodes.append(dest_node.name())
                
                ports.append(port_info)
            
            # Build node block
            block = {
                "type": "node",
                "properties": {
                    "name": node.name(),
                    "node_type": node.node_type() if hasattr(node, 'node_type') else "unknown",
                    "status": node.status(),
                    "position": {
                        "x": node.x() if hasattr(node, 'x') else 0,
                        "y": node.y() if hasattr(node, 'y') else 0
                    }
                },
                "ports": ports,
                "relationships": {
                    "connected_to": connected_nodes,
                    "connection_count": len(connected_nodes)
                },
                "metadata": {
                    "node_id": node.node_id() if hasattr(node, 'node_id') else None,
                    "total_ports": len(ports),
                    "available_ports": len([p for p in ports if not p["is_connected"]])
                }
            }
            
            blocks.append(block)
        
        return blocks
    
    def get_link_blocks(self) -> List[Dict[str, Any]]:
        """
        Get links as structured blocks.
        
        :return: List of link blocks
        """
        links = self._topology.links()
        blocks = []
        
        for link in links:
            block = {
                "type": "link",
                "properties": {
                    "source": {
                        "node": link.sourceNode().name(),
                        "port": link.sourcePort().shortName()
                    },
                    "destination": {
                        "node": link.destinationNode().name(),
                        "port": link.destinationPort().shortName()
                    }
                }
            }
            blocks.append(block)
        
        return blocks
    
    def get_semantic_summary(self) -> str:
        """
        Generate a Notion-style semantic summary of the topology.
        
        Instead of just listing nodes and links, this provides a
        human-readable description that helps the AI understand
        the network's purpose and structure.
        
        :return: Semantic description of the topology
        """
        nodes = self._topology.nodes()
        links = self._topology.links()
        
        if not nodes:
            return "The topology is empty. No network devices have been created yet."
        
        # Analyze node types
        node_types = defaultdict(list)
        for node in nodes:
            node_type = node.node_type() if hasattr(node, 'node_type') else "device"
            node_types[node_type].append(node.name())
        
        # Analyze connectivity
        connected_nodes = set()
        isolated_nodes = set()
        
        for node in nodes:
            has_connection = any(p.link() for p in node.ports())
            if has_connection:
                connected_nodes.add(node.name())
            else:
                isolated_nodes.add(node.name())
        
        # Build semantic description
        parts = []
        
        # Describe node composition
        if len(node_types) == 1:
            node_type, names = list(node_types.items())[0]
            if len(names) == 1:
                parts.append(f"The topology contains 1 {node_type} named {names[0]}.")
            else:
                parts.append(f"The topology contains {len(names)} {node_type}s: {', '.join(names)}.")
        else:
            type_descriptions = []
            for node_type, names in sorted(node_types.items()):
                if len(names) == 1:
                    type_descriptions.append(f"1 {node_type} ({names[0]})")
                else:
                    type_descriptions.append(f"{len(names)} {node_type}s ({', '.join(names)})")
            parts.append(f"The topology contains {' and '.join(type_descriptions)}.")
        
        # Describe connectivity
        if links:
            if len(links) == 1:
                link = links[0]
                parts.append(
                    f"{link.sourceNode().name()} is connected to {link.destinationNode().name()} "
                    f"via {link.sourcePort().shortName()} to {link.destinationPort().shortName()}."
                )
            else:
                # Describe network shape
                if len(connected_nodes) == len(nodes) and len(links) == len(nodes):
                    parts.append(f"All {len(nodes)} nodes are connected in a ring topology.")
                elif len(connected_nodes) == len(nodes) and len(links) == len(nodes) - 1:
                    parts.append(f"All {len(nodes)} nodes are connected in a line/chain topology.")
                elif len(connected_nodes) == len(nodes):
                    parts.append(f"All {len(nodes)} nodes are interconnected with {len(links)} links.")
                else:
                    parts.append(f"{len(connected_nodes)} nodes are connected via {len(links)} links.")
        
        if isolated_nodes:
            if len(isolated_nodes) == 1:
                parts.append(f"{list(isolated_nodes)[0]} is not connected to any other device.")
            else:
                parts.append(f"Isolated nodes (not connected): {', '.join(isolated_nodes)}.")
        
        # Describe status
        started = [n.name() for n in nodes if n.status() == "started"]
        stopped = [n.name() for n in nodes if n.status() == "stopped"]
        
        if started and not stopped:
            parts.append("All nodes are running.")
        elif stopped and not started:
            parts.append("All nodes are stopped.")
        elif started:
            parts.append(f"Running nodes: {', '.join(started)}. Stopped: {', '.join(stopped)}.")
        
        return " ".join(parts)
    
    def get_node_relationships(self, node_name: str) -> Dict[str, List[str]]:
        """
        Get semantic relationships for a specific node.
        
        :param node_name: Name of the node
        :return: Dictionary of relationship types to connected nodes
        """
        relationships = {
            "directly_connected": [],
            "reachable": [],  # Nodes reachable via other nodes
            "isolated_from": []  # Nodes not connected at all
        }
        
        # Find the node
        target_node = None
        for n in self._topology.nodes():
            if n.name() == node_name:
                target_node = n
                break
        
        if not target_node:
            return relationships
        
        # Find directly connected nodes
        for port in target_node.ports():
            if port.link():
                dest_node = port.destinationNode()
                if dest_node:
                    relationships["directly_connected"].append(dest_node.name())
        
        # Find all other nodes for isolation detection
        all_node_names = {n.name() for n in self._topology.nodes()}
        connected = set(relationships["directly_connected"])
        relationships["isolated_from"] = list(all_node_names - connected - {node_name})
        
        return relationships
    
    def get_full_context_with_blocks(self) -> Dict[str, Any]:
        """
        Get complete context in structured block format (for advanced AI processing).
        
        This is the Notion-style approach: instead of plain text, we provide
        structured data that the AI can reason about semantically.
        
        :return: Dictionary with blocks, semantic summary, and metadata
        """
        return {
            "semantic_summary": self.get_semantic_summary(),
            "topology": {
                "nodes": self.get_topology_blocks(),
                "links": self.get_link_blocks(),
                "stats": {
                    "node_count": len(self._topology.nodes()),
                    "link_count": len(self._topology.links())
                }
            },
            "templates": {
                "available": [
                    {
                        "name": t.name(),
                        "category": t.category() if hasattr(t, 'category') else "Other",
                        "type": t.template_type() if hasattr(t, 'template_type') else "unknown"
                    }
                    for t in self._template_manager.templates().values()
                ]
            },
            "project": {
                "name": self._topology.project().name() if self._topology.project() else None,
                "is_open": self._topology.project() is not None
            }
        }
    
    # ========== @ Mention Parsing ==========
    
    def parse_mentions(self, message: str) -> Dict[str, List[str]]:
        """
        Parse @ mentions from a user message.
        
        Supports:
        - @NodeName - Reference a device
        - @NodeName:InterfaceName - Reference a specific interface
        - @Node1--Node2 - Reference a link between nodes
        - @templates - Reference available templates
        
        :param message: User message to parse
        :return: Dictionary with mention types and their values
        """
        mentions = {
            "nodes": [],
            "interfaces": [],
            "links": [],
            "templates": False,
            "raw": []
        }
        
        # Find all raw mentions
        raw_mentions = MENTION_PATTERN.findall(message)
        mentions["raw"] = raw_mentions
        
        # Parse link mentions first (most specific)
        link_matches = LINK_MENTION_PATTERN.findall(message)
        for source, dest in link_matches:
            mentions["links"].append({"source": source, "destination": dest})
        
        # Parse interface mentions
        interface_matches = INTERFACE_MENTION_PATTERN.findall(message)
        for node, interface in interface_matches:
            mentions["interfaces"].append({"node": node, "interface": interface})
        
        # Parse remaining as node mentions
        link_nodes = set()
        for link in mentions["links"]:
            link_nodes.add(link["source"])
            link_nodes.add(link["destination"])
        
        interface_nodes = {iface["node"] for iface in mentions["interfaces"]}
        
        for raw in raw_mentions:
            # Skip if already parsed as link or interface
            if "--" in raw or ":" in raw:
                continue
            
            # Check for special keywords
            if raw.lower() == "templates":
                mentions["templates"] = True
            elif raw not in link_nodes and raw not in interface_nodes:
                mentions["nodes"].append(raw)
        
        self._mentioned_items = mentions
        return mentions
    
    def get_mentioned_context(self, message: str) -> str:
        """
        Get focused context for items mentioned in the message.
        
        This provides detailed information only for mentioned items,
        making the context more relevant and focused.
        
        :param message: User message with @ mentions
        :return: Markdown-formatted context for mentioned items
        """
        mentions = self.parse_mentions(message)
        
        if not any([mentions["nodes"], mentions["interfaces"], 
                    mentions["links"], mentions["templates"]]):
            return ""
        
        context_parts = ["## Mentioned Items\n"]
        
        # Add node details for mentioned nodes
        for node_name in mentions["nodes"]:
            node_context = self._get_focused_node_context(node_name)
            if node_context:
                context_parts.append(node_context)
        
        # Add interface details
        for iface_info in mentions["interfaces"]:
            iface_context = self._get_interface_context(
                iface_info["node"], 
                iface_info["interface"]
            )
            if iface_context:
                context_parts.append(iface_context)
        
        # Add link details
        for link_info in mentions["links"]:
            link_context = self._get_link_context(
                link_info["source"], 
                link_info["destination"]
            )
            if link_context:
                context_parts.append(link_context)
        
        # Add template list if mentioned
        if mentions["templates"]:
            context_parts.append(self.get_available_templates())
        
        return "\n".join(context_parts)
    
    def _get_focused_node_context(self, node_name: str) -> str:
        """Get focused context for a specific node"""
        node = None
        for n in self._topology.nodes():
            if n.name().lower() == node_name.lower():
                node = n
                break
        
        if not node:
            return f"**Note:** Node '{node_name}' not found in topology.\n"
        
        context = f"### {node.name()}\n\n"
        context += f"- **Type:** {node.node_type() if hasattr(node, 'node_type') else 'unknown'}\n"
        context += f"- **Status:** {node.status()}\n"
        
        # List connections
        connections = []
        for port in node.ports():
            if port.link():
                dest_node = port.destinationNode()
                if dest_node:
                    dest_port = port.destinationPort()
                    connections.append(
                        f"{port.shortName()} → {dest_node.name()}[{dest_port.shortName()}]"
                    )
        
        if connections:
            context += f"- **Connections:** {', '.join(connections)}\n"
        else:
            context += "- **Connections:** None (isolated)\n"
        
        # List available ports
        free_ports = [p.shortName() for p in node.ports() if not p.link()]
        if free_ports:
            context += f"- **Available ports:** {', '.join(free_ports[:5])}"
            if len(free_ports) > 5:
                context += f" (+{len(free_ports) - 5} more)"
            context += "\n"
        
        return context + "\n"
    
    def _get_interface_context(self, node_name: str, interface_name: str) -> str:
        """Get context for a specific interface"""
        node = None
        for n in self._topology.nodes():
            if n.name().lower() == node_name.lower():
                node = n
                break
        
        if not node:
            return f"**Note:** Node '{node_name}' not found.\n"
        
        port = None
        for p in node.ports():
            if p.shortName().lower() == interface_name.lower() or \
               p.name().lower() == interface_name.lower():
                port = p
                break
        
        if not port:
            return f"**Note:** Interface '{interface_name}' not found on {node_name}.\n"
        
        context = f"### {node.name()}:{port.shortName()}\n\n"
        
        if port.link():
            dest_node = port.destinationNode()
            dest_port = port.destinationPort()
            if dest_node:
                context += f"- **Connected to:** {dest_node.name()}[{dest_port.shortName()}]\n"
        else:
            context += "- **Status:** Not connected\n"
        
        return context + "\n"
    
    def _get_link_context(self, source_name: str, dest_name: str) -> str:
        """Get context for a link between two nodes"""
        source_node = None
        dest_node = None
        
        for n in self._topology.nodes():
            if n.name().lower() == source_name.lower():
                source_node = n
            if n.name().lower() == dest_name.lower():
                dest_node = n
        
        if not source_node:
            return f"**Note:** Node '{source_name}' not found.\n"
        if not dest_node:
            return f"**Note:** Node '{dest_name}' not found.\n"
        
        # Find the link
        link_info = None
        for port in source_node.ports():
            if port.link():
                connected_node = port.destinationNode()
                if connected_node and connected_node.name() == dest_node.name():
                    dest_port = port.destinationPort()
                    link_info = {
                        "source_port": port.shortName(),
                        "dest_port": dest_port.shortName() if dest_port else "?"
                    }
                    break
        
        if link_info:
            context = f"### Link: {source_name} ↔ {dest_name}\n\n"
            context += f"- **Connection:** {source_name}[{link_info['source_port']}] ↔ "
            context += f"{dest_name}[{link_info['dest_port']}]\n"
            return context + "\n"
        else:
            return f"**Note:** No direct link between {source_name} and {dest_name}.\n"
    
    # ========== Selection Context ==========
    
    def set_selected_nodes(self, node_names: List[str]):
        """
        Set the currently selected nodes from the canvas.
        
        :param node_names: List of selected node names
        """
        self._selected_nodes = node_names
    
    def get_selected_nodes(self) -> List[str]:
        """Get currently selected node names"""
        return self._selected_nodes
    
    def get_selection_context(self) -> str:
        """
        Get context for currently selected nodes.
        
        :return: Markdown-formatted context for selected nodes
        """
        if not self._selected_nodes:
            return ""
        
        context = "## Selected Items\n\n"
        context += f"The user has selected {len(self._selected_nodes)} node(s) on the canvas:\n\n"
        
        for node_name in self._selected_nodes:
            node_context = self._get_focused_node_context(node_name)
            if node_context:
                context += node_context
        
        return context
    
    def get_context_with_mentions(self, message: str) -> str:
        """
        Get full context enhanced with mention-specific details.
        
        This combines:
        1. Selection context (if any nodes selected)
        2. Mention context (for @ mentioned items)
        3. Full topology context (as background)
        
        :param message: User message to parse for mentions
        :return: Complete context string
        """
        parts = [
            self.get_project_context(),
        ]
        
        # Add selection context if any
        selection_ctx = self.get_selection_context()
        if selection_ctx:
            parts.append(selection_ctx)
        
        # Add mention context if any
        mention_ctx = self.get_mentioned_context(message)
        if mention_ctx:
            parts.append(mention_ctx)
        
        # Add semantic summary and topology
        parts.append(self._get_semantic_context_section())
        parts.append(self.get_topology_context())
        parts.append(self.get_available_templates())
        
        return "\n".join(parts)
    
    def clear_context(self):
        """Clear selection and mention context"""
        self._selected_nodes = []
        self._mentioned_items = {}
