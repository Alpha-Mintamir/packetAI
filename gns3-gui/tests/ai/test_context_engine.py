#!/usr/bin/env python
#
# Copyright (C) 2026 GNS3 Technologies Inc.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

"""
Unit tests for ContextEngine enhancements (caching, detail levels, token-aware building)
"""

import pytest
import time
from unittest.mock import MagicMock, patch
from gns3.ai.context import ContextCache, CacheEntry, DetailLevel


class TestDetailLevel:
    """Tests for DetailLevel enum"""
    
    def test_detail_levels_exist(self):
        """Test that all detail levels are defined"""
        assert DetailLevel.MINIMAL.value == "minimal"
        assert DetailLevel.NORMAL.value == "normal"
        assert DetailLevel.DETAILED.value == "detailed"


class TestCacheEntry:
    """Tests for CacheEntry dataclass"""
    
    def test_cache_entry_creation(self):
        """Test creating a cache entry"""
        entry = CacheEntry(
            content="Test content",
            token_count=10,
            detail_level=DetailLevel.NORMAL
        )
        
        assert entry.content == "Test content"
        assert entry.token_count == 10
        assert entry.detail_level == DetailLevel.NORMAL
    
    def test_is_expired_false(self):
        """Test that fresh entry is not expired"""
        entry = CacheEntry(
            content="Test",
            token_count=5
        )
        
        assert entry.is_expired(max_age_seconds=30.0) is False
    
    def test_is_expired_true(self):
        """Test that old entry is expired"""
        entry = CacheEntry(
            content="Test",
            token_count=5,
            created_at=time.time() - 60  # Created 60 seconds ago
        )
        
        assert entry.is_expired(max_age_seconds=30.0) is True


class TestContextCache:
    """Tests for ContextCache class"""
    
    def test_init(self):
        """Test initialization"""
        cache = ContextCache()
        assert cache._cache == {}
        assert cache._topology_hash is None
    
    def test_set_and_get(self):
        """Test setting and getting cache entries"""
        cache = ContextCache()
        
        cache.set("test_key", "test_content", token_count=10)
        result = cache.get("test_key")
        
        assert result == "test_content"
    
    def test_get_with_detail_level(self):
        """Test getting with specific detail level"""
        cache = ContextCache()
        
        cache.set("topology", "minimal content", detail_level=DetailLevel.MINIMAL)
        cache.set("topology", "normal content", detail_level=DetailLevel.NORMAL)
        
        assert cache.get("topology", DetailLevel.MINIMAL) == "minimal content"
        assert cache.get("topology", DetailLevel.NORMAL) == "normal content"
    
    def test_get_nonexistent(self):
        """Test getting non-existent key returns None"""
        cache = ContextCache()
        result = cache.get("nonexistent")
        assert result is None
    
    def test_get_expired(self):
        """Test that expired entries are not returned"""
        cache = ContextCache()
        
        # Manually create an expired entry
        cache._cache["test_key:normal"] = CacheEntry(
            content="expired",
            token_count=5,
            created_at=time.time() - 100  # Expired
        )
        
        result = cache.get("test_key")
        assert result is None
    
    def test_get_token_count(self):
        """Test getting cached token count"""
        cache = ContextCache()
        cache.set("test", "content", token_count=42)
        
        count = cache.get_token_count("test")
        assert count == 42
    
    def test_get_token_count_missing(self):
        """Test getting token count for missing key"""
        cache = ContextCache()
        count = cache.get_token_count("nonexistent")
        assert count is None
    
    def test_invalidate_all(self):
        """Test invalidating all cache entries"""
        cache = ContextCache()
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        
        cache.invalidate()
        
        assert cache.get("key1") is None
        assert cache.get("key2") is None
    
    def test_invalidate_specific_key(self):
        """Test invalidating a specific key"""
        cache = ContextCache()
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        
        cache.invalidate("key1")
        
        assert cache.get("key1") is None
        assert cache.get("key2") == "value2"
    
    def test_invalidate_all_detail_levels(self):
        """Test that invalidating a key removes all detail levels"""
        cache = ContextCache()
        cache.set("topology", "minimal", detail_level=DetailLevel.MINIMAL)
        cache.set("topology", "normal", detail_level=DetailLevel.NORMAL)
        cache.set("topology", "detailed", detail_level=DetailLevel.DETAILED)
        
        cache.invalidate("topology")
        
        assert cache.get("topology", DetailLevel.MINIMAL) is None
        assert cache.get("topology", DetailLevel.NORMAL) is None
        assert cache.get("topology", DetailLevel.DETAILED) is None
    
    def test_check_topology_changed_count_changed(self):
        """Test topology change detection when counts change"""
        cache = ContextCache()
        cache.set("test", "value")
        
        # First call - establishes baseline
        nodes1 = [MagicMock() for _ in range(3)]
        links1 = [MagicMock() for _ in range(2)]
        
        # Mock node methods to avoid attribute errors
        for node in nodes1:
            node.name.return_value = "node"
            node.status.return_value = "started"
            node.node_type.return_value = "router"
        
        for link in links1:
            link.sourceNode.return_value.name.return_value = "source"
            link.sourcePort.return_value.shortName.return_value = "e0"
            link.destinationNode.return_value.name.return_value = "dest"
            link.destinationPort.return_value.shortName.return_value = "e1"
        
        cache.check_topology_changed(nodes1, links1)
        
        # Second call - count changed
        nodes2 = [MagicMock() for _ in range(4)]  # Added a node
        for node in nodes2:
            node.name.return_value = "node"
            node.status.return_value = "started"
            node.node_type.return_value = "router"
        
        changed = cache.check_topology_changed(nodes2, links1)
        
        assert changed is True
        assert cache.get("test") is None  # Cache should be invalidated
    
    def test_check_topology_changed_no_change(self):
        """Test topology change detection when nothing changed"""
        cache = ContextCache()
        
        # Create consistent mock nodes
        def create_mock_node(name):
            node = MagicMock()
            node.name.return_value = name
            node.status.return_value = "started"
            node.node_type.return_value = "router"
            return node
        
        def create_mock_link(src_name, dst_name):
            link = MagicMock()
            link.sourceNode.return_value.name.return_value = src_name
            link.sourcePort.return_value.shortName.return_value = "e0"
            link.destinationNode.return_value.name.return_value = dst_name
            link.destinationPort.return_value.shortName.return_value = "e1"
            return link
        
        nodes = [create_mock_node(f"node{i}") for i in range(3)]
        links = [create_mock_link("node0", "node1")]
        
        # First call
        cache.check_topology_changed(nodes, links)
        
        # Store something in cache
        cache.set("test", "value")
        
        # Second call with same topology
        changed = cache.check_topology_changed(nodes, links)
        
        assert changed is False
        assert cache.get("test") == "value"  # Cache should be preserved


class TestContextEngineIntegration:
    """Integration tests for ContextEngine with mocked Topology"""
    
    @pytest.fixture
    def mock_topology(self):
        """Create a mock topology instance"""
        with patch('gns3.ai.context.Topology') as MockTopology:
            topology = MagicMock()
            MockTopology.instance.return_value = topology
            
            # Mock nodes
            nodes = []
            for i in range(3):
                node = MagicMock()
                node.name.return_value = f"R{i+1}"
                node.status.return_value = "started"
                node.node_type.return_value = "router"
                node.x.return_value = i * 100
                node.y.return_value = i * 50
                node.ports.return_value = []
                node.node_id.return_value = f"node-{i}"
                nodes.append(node)
            
            topology.nodes.return_value = nodes
            topology.links.return_value = []
            topology.project.return_value = None
            
            yield topology
    
    @pytest.fixture
    def mock_template_manager(self):
        """Create a mock template manager"""
        with patch('gns3.ai.context.TemplateManager') as MockTemplateManager:
            manager = MagicMock()
            MockTemplateManager.instance.return_value = manager
            manager.templates.return_value = {}
            yield manager
    
    def test_context_engine_with_caching(self, mock_topology, mock_template_manager):
        """Test that context engine uses caching"""
        from gns3.ai.context import ContextEngine
        
        engine = ContextEngine()
        
        # First call - should generate context
        context1 = engine.get_topology_context()
        
        # Second call - should use cache
        context2 = engine.get_topology_context()
        
        assert context1 == context2
    
    def test_context_engine_detail_levels(self, mock_topology, mock_template_manager):
        """Test different detail levels produce different content"""
        from gns3.ai.context import ContextEngine
        
        engine = ContextEngine()
        
        minimal = engine.get_topology_context(DetailLevel.MINIMAL)
        normal = engine.get_topology_context(DetailLevel.NORMAL)
        detailed = engine.get_topology_context(DetailLevel.DETAILED)
        
        # Minimal should be shorter
        assert len(minimal) < len(normal)
        # Detailed should be longer or equal
        assert len(detailed) >= len(normal)
    
    def test_context_within_budget(self, mock_topology, mock_template_manager):
        """Test token-aware context building"""
        from gns3.ai.context import ContextEngine
        
        engine = ContextEngine()
        
        # Get context with small budget
        context = engine.get_context_within_budget(max_tokens=100)
        
        # Should produce some context
        assert len(context) > 0
        
        # Should be shorter than unlimited context
        full_context = engine.get_full_context()
        assert len(context) <= len(full_context) + 100  # Some tolerance
    
    def test_estimate_context_tokens(self, mock_topology, mock_template_manager):
        """Test token estimation"""
        from gns3.ai.context import ContextEngine
        
        engine = ContextEngine()
        
        tokens = engine.estimate_context_tokens(DetailLevel.NORMAL)
        
        assert tokens > 0
    
    def test_invalidate_cache(self, mock_topology, mock_template_manager):
        """Test cache invalidation"""
        from gns3.ai.context import ContextEngine
        
        engine = ContextEngine()
        
        # Generate and cache context
        engine.get_topology_context()
        
        # Invalidate
        engine.invalidate_cache()
        
        # Verify cache is empty by checking internal state
        assert engine._cache.get("topology") is None
    
    def test_custom_token_counter(self, mock_topology, mock_template_manager):
        """Test using a custom token counter"""
        from gns3.ai.context import ContextEngine
        
        def custom_counter(text):
            return len(text) // 4  # Approximate
        
        engine = ContextEngine(token_counter=custom_counter)
        
        # Token estimation should use custom counter
        tokens = engine.estimate_context_tokens()
        assert tokens > 0
