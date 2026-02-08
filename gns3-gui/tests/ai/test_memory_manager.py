#!/usr/bin/env python
#
# Copyright (C) 2026 GNS3 Technologies Inc.
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

"""
Unit tests for MemoryManager
"""

import os
import pytest
import tempfile
import shutil
from gns3.ai.memory_manager import (
    MemoryManager,
    ConversationTurn,
    ConversationSummary
)


@pytest.fixture
def temp_storage():
    """Create a temporary storage directory for tests"""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    # Cleanup after test
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def memory_manager(temp_storage):
    """Create a MemoryManager instance for testing"""
    return MemoryManager(
        project_id="test_project",
        storage_path=temp_storage
    )


class TestConversationTurn:
    """Tests for ConversationTurn dataclass"""
    
    def test_to_message_simple(self):
        """Test converting turn to message format"""
        turn = ConversationTurn(
            id="123",
            role="user",
            content="Hello, world!"
        )
        
        msg = turn.to_message()
        assert msg["role"] == "user"
        assert msg["content"] == "Hello, world!"
    
    def test_to_message_with_tool_calls(self):
        """Test converting turn with tool calls"""
        turn = ConversationTurn(
            id="123",
            role="assistant",
            content="Let me help.",
            tool_calls=[{"id": "call_1", "name": "test"}]
        )
        
        msg = turn.to_message()
        assert msg["role"] == "assistant"
        assert "tool_calls" in msg
    
    def test_to_dict_and_from_dict(self):
        """Test serialization and deserialization"""
        turn = ConversationTurn(
            id="123",
            role="user",
            content="Hello",
            token_count=5
        )
        
        data = turn.to_dict()
        restored = ConversationTurn.from_dict(data)
        
        assert restored.id == turn.id
        assert restored.role == turn.role
        assert restored.content == turn.content
        assert restored.token_count == turn.token_count


class TestConversationSummary:
    """Tests for ConversationSummary dataclass"""
    
    def test_to_message(self):
        """Test converting summary to message format"""
        summary = ConversationSummary(
            id="123",
            content="We discussed network topology.",
            turn_ids=["1", "2", "3"]
        )
        
        msg = summary.to_message()
        assert msg["role"] == "user"
        assert "[Previous conversation summary]" in msg["content"]
        assert "We discussed network topology." in msg["content"]
    
    def test_to_dict_and_from_dict(self):
        """Test serialization and deserialization"""
        summary = ConversationSummary(
            id="123",
            content="Summary content",
            turn_ids=["1", "2"],
            token_count=10
        )
        
        data = summary.to_dict()
        restored = ConversationSummary.from_dict(data)
        
        assert restored.id == summary.id
        assert restored.content == summary.content
        assert restored.turn_ids == summary.turn_ids


class TestMemoryManager:
    """Tests for MemoryManager class"""
    
    def test_init(self, temp_storage):
        """Test initialization"""
        manager = MemoryManager(
            project_id="test",
            storage_path=temp_storage
        )
        
        assert manager._project_id == "test"
        assert manager._session_id is not None
    
    def test_init_creates_database(self, temp_storage):
        """Test that initialization creates database"""
        manager = MemoryManager(
            project_id="test",
            storage_path=temp_storage
        )
        
        db_path = os.path.join(temp_storage, "gns3_ai_memory.db")
        assert os.path.exists(db_path)
    
    def test_add_turn(self, memory_manager):
        """Test adding a conversation turn"""
        turn = memory_manager.add_turn("user", "Hello!")
        
        assert turn.role == "user"
        assert turn.content == "Hello!"
        assert turn.token_count > 0
        assert len(memory_manager._turns) == 1
    
    def test_add_turn_with_tool_calls(self, memory_manager):
        """Test adding a turn with tool calls"""
        tool_calls = [{"id": "call_1", "name": "create_node"}]
        turn = memory_manager.add_turn("assistant", "Creating...", tool_calls=tool_calls)
        
        assert turn.tool_calls == tool_calls
    
    def test_get_conversation_for_llm(self, memory_manager):
        """Test getting conversation for LLM"""
        memory_manager.add_turn("user", "Hello")
        memory_manager.add_turn("assistant", "Hi!")
        
        messages = memory_manager.get_conversation_for_llm()
        
        assert len(messages) == 2
        assert messages[0]["role"] == "user"
        assert messages[1]["role"] == "assistant"
    
    def test_get_conversation_for_llm_with_max_tokens(self, memory_manager):
        """Test getting conversation with token limit"""
        # Add many messages
        for i in range(20):
            memory_manager.add_turn("user", f"Message {i} " * 100)
        
        # Get with small token limit
        messages = memory_manager.get_conversation_for_llm(max_tokens=500)
        
        # Should have fewer messages due to truncation
        assert len(messages) < 20
    
    def test_get_total_tokens(self, memory_manager):
        """Test getting total token count"""
        memory_manager.add_turn("user", "Hello")
        memory_manager.add_turn("assistant", "Hi there!")
        
        tokens = memory_manager.get_total_tokens()
        assert tokens > 0
    
    def test_get_turn_count(self, memory_manager):
        """Test getting turn count"""
        memory_manager.add_turn("user", "Hello")
        memory_manager.add_turn("assistant", "Hi!")
        
        assert memory_manager.get_turn_count() == 2
    
    def test_summarize_old_turns(self, memory_manager):
        """Test summarizing old turns"""
        # Add many turns
        for i in range(25):
            memory_manager.add_turn("user", f"Message {i}")
            memory_manager.add_turn("assistant", f"Response {i}")
        
        # Force summarization
        summary = memory_manager.summarize_old_turns(keep_recent=10)
        
        assert summary is not None
        assert len(memory_manager._summaries) == 1
    
    def test_summarize_not_enough_turns(self, memory_manager):
        """Test that summarization is skipped when not enough turns"""
        memory_manager.add_turn("user", "Hello")
        
        summary = memory_manager.summarize_old_turns(keep_recent=10)
        
        assert summary is None
    
    def test_simple_summarize(self, memory_manager):
        """Test simple summarization"""
        turns = [
            ConversationTurn(id="1", role="user", content="Create a router"),
            ConversationTurn(id="2", role="assistant", content="I'll create it.")
        ]
        
        summary = memory_manager._simple_summarize(turns)
        
        assert "Earlier in this conversation:" in summary
        assert "User asked:" in summary
    
    def test_save_and_load_session(self, temp_storage):
        """Test saving and loading session"""
        # Create manager and add data
        manager1 = MemoryManager(
            project_id="test",
            storage_path=temp_storage
        )
        manager1.add_turn("user", "Hello")
        manager1.add_turn("assistant", "Hi!")
        manager1.save_session()
        
        session_id = manager1._session_id
        
        # Create new manager and load session
        manager2 = MemoryManager(
            project_id="test",
            storage_path=temp_storage
        )
        loaded = manager2.load_session(session_id)
        
        assert loaded is True
        assert len(manager2._turns) == 2
    
    def test_load_session_not_found(self, memory_manager):
        """Test loading non-existent session"""
        loaded = memory_manager.load_session("non_existent_id")
        assert loaded is False
    
    def test_get_recent_sessions(self, temp_storage):
        """Test getting recent sessions"""
        # Create and save multiple sessions
        for i in range(3):
            manager = MemoryManager(
                project_id="test",
                storage_path=temp_storage
            )
            manager.add_turn("user", f"Session {i}")
            manager.save_session()
        
        # Get sessions
        manager = MemoryManager(
            project_id="test",
            storage_path=temp_storage
        )
        sessions = manager.get_recent_sessions(limit=10)
        
        assert len(sessions) == 3
    
    def test_add_learning(self, memory_manager):
        """Test adding project learning"""
        memory_manager.add_learning("User prefers OSPF")
        
        assert "User prefers OSPF" in memory_manager.get_learnings()
    
    def test_add_duplicate_learning(self, memory_manager):
        """Test that duplicate learnings are not added"""
        memory_manager.add_learning("User prefers OSPF")
        memory_manager.add_learning("User prefers OSPF")
        
        learnings = memory_manager.get_learnings()
        assert learnings.count("User prefers OSPF") == 1
    
    def test_get_project_memory_context(self, memory_manager):
        """Test getting project memory as context"""
        memory_manager.add_learning("User prefers OSPF")
        memory_manager.add_learning("Always use /30 for P2P links")
        
        context = memory_manager.get_project_memory_context()
        
        assert "Project Notes" in context
        assert "OSPF" in context
        assert "/30" in context
    
    def test_get_project_memory_context_empty(self, memory_manager):
        """Test getting empty project memory context"""
        context = memory_manager.get_project_memory_context()
        assert context == ""
    
    def test_clear_conversation(self, memory_manager):
        """Test clearing conversation"""
        memory_manager.add_turn("user", "Hello")
        memory_manager.add_turn("assistant", "Hi!")
        
        memory_manager.clear_conversation()
        
        assert len(memory_manager._turns) == 0
        assert len(memory_manager._summaries) == 0
    
    def test_clear_all(self, memory_manager):
        """Test clearing all data including learnings"""
        memory_manager.add_turn("user", "Hello")
        memory_manager.add_learning("Some learning")
        
        memory_manager.clear_all()
        
        assert len(memory_manager._turns) == 0
        assert len(memory_manager._project_learnings) == 0
    
    def test_set_project(self, temp_storage):
        """Test switching projects"""
        manager = MemoryManager(
            project_id="project1",
            storage_path=temp_storage
        )
        manager.add_turn("user", "Hello in project 1")
        manager.save_session()
        
        # Switch to new project
        manager.set_project("project2")
        
        assert manager._project_id == "project2"
        assert len(manager._turns) == 0  # Cleared
    
    def test_get_stats(self, memory_manager):
        """Test getting memory statistics"""
        memory_manager.add_turn("user", "Hello")
        memory_manager.add_learning("Some learning")
        
        stats = memory_manager.get_stats()
        
        assert "session_id" in stats
        assert stats["turn_count"] == 1
        assert stats["learnings_count"] == 1
    
    def test_custom_token_counter(self, temp_storage):
        """Test using a custom token counter"""
        def custom_counter(text):
            return len(text)  # Simple character count
        
        manager = MemoryManager(
            project_id="test",
            storage_path=temp_storage,
            token_counter=custom_counter
        )
        
        turn = manager.add_turn("user", "12345")
        # Token count should be character count + overhead
        assert turn.token_count > 5  # At least the character count


class TestMemoryManagerPersistence:
    """Tests for persistence functionality"""
    
    def test_learnings_persist_across_instances(self, temp_storage):
        """Test that learnings persist across manager instances"""
        # Create manager and add learning
        manager1 = MemoryManager(
            project_id="test",
            storage_path=temp_storage
        )
        manager1.add_learning("Important learning")
        
        # Create new manager for same project
        manager2 = MemoryManager(
            project_id="test",
            storage_path=temp_storage
        )
        
        learnings = manager2.get_learnings()
        assert "Important learning" in learnings
    
    def test_different_projects_have_separate_memory(self, temp_storage):
        """Test that different projects have separate memory"""
        # Add learning to project 1
        manager1 = MemoryManager(
            project_id="project1",
            storage_path=temp_storage
        )
        manager1.add_learning("Project 1 learning")
        
        # Project 2 should not have it
        manager2 = MemoryManager(
            project_id="project2",
            storage_path=temp_storage
        )
        
        learnings = manager2.get_learnings()
        assert "Project 1 learning" not in learnings
