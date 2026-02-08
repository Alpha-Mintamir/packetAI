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
Memory Manager for conversation persistence and summarization.

Implements:
- Sliding window conversation management
- Automatic summarization of old turns
- SQLite-based persistent storage
- Project-level memory for cross-session learnings
"""

import json
import logging
import os
import sqlite3
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from enum import Enum

log = logging.getLogger(__name__)


class SummarizationStrategy(Enum):
    """Strategy for summarizing old conversation turns"""
    SIMPLE = "simple"  # Just concatenate key points
    LLM = "llm"  # Use LLM to generate summary (requires callback)


@dataclass
class ConversationTurn:
    """A single turn in the conversation"""
    id: str
    role: str  # user, assistant, tool, system
    content: Any  # str or list of content blocks
    tool_calls: Optional[List[Dict]] = None
    tool_call_id: Optional[str] = None  # For tool result messages
    timestamp: float = field(default_factory=time.time)
    token_count: int = 0
    is_summarized: bool = False
    
    def to_message(self) -> Dict[str, Any]:
        """Convert to LLM message format"""
        msg = {"role": self.role, "content": self.content}
        if self.tool_calls:
            msg["tool_calls"] = self.tool_calls
        if self.tool_call_id:
            msg["tool_call_id"] = self.tool_call_id
        return msg
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage"""
        return {
            "id": self.id,
            "role": self.role,
            "content": self.content,
            "tool_calls": self.tool_calls,
            "tool_call_id": self.tool_call_id,
            "timestamp": self.timestamp,
            "token_count": self.token_count,
            "is_summarized": self.is_summarized
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConversationTurn":
        """Create from dictionary"""
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            role=data["role"],
            content=data["content"],
            tool_calls=data.get("tool_calls"),
            tool_call_id=data.get("tool_call_id"),
            timestamp=data.get("timestamp", time.time()),
            token_count=data.get("token_count", 0),
            is_summarized=data.get("is_summarized", False)
        )


@dataclass 
class ConversationSummary:
    """Summary of older conversation turns"""
    id: str
    content: str
    turn_ids: List[str]  # IDs of turns that were summarized
    created_at: float = field(default_factory=time.time)
    token_count: int = 0
    
    def to_message(self) -> Dict[str, Any]:
        """Convert to a system/user message for context"""
        return {
            "role": "user",
            "content": f"[Previous conversation summary]\n{self.content}"
        }
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "content": self.content,
            "turn_ids": self.turn_ids,
            "created_at": self.created_at,
            "token_count": self.token_count
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConversationSummary":
        return cls(
            id=data["id"],
            content=data["content"],
            turn_ids=data.get("turn_ids", []),
            created_at=data.get("created_at", time.time()),
            token_count=data.get("token_count", 0)
        )


class MemoryManager:
    """
    Manages conversation memory with persistence and summarization.
    
    Features:
    - Sliding window: keeps recent turns in full, summarizes older ones
    - Persistence: saves to SQLite for cross-session continuity
    - Project memory: stores learnings specific to a project
    - Token-aware: tracks token counts for budget management
    """
    
    # Default storage location
    DEFAULT_DB_NAME = "gns3_ai_memory.db"
    
    # Summarization thresholds
    SUMMARIZE_THRESHOLD_TURNS = 20  # Summarize when exceeding this many turns
    KEEP_RECENT_TURNS = 10  # Always keep this many recent turns in full
    
    def __init__(
        self,
        project_id: Optional[str] = None,
        storage_path: Optional[str] = None,
        token_counter: Optional[callable] = None
    ):
        """
        Initialize memory manager.
        
        :param project_id: Current project ID (for project-specific memory)
        :param storage_path: Path to storage directory (default: user data dir)
        :param token_counter: Function to count tokens (text -> int)
        """
        self._project_id = project_id
        self._session_id = str(uuid.uuid4())
        self._token_counter = token_counter or self._default_token_counter
        
        # In-memory conversation state
        self._turns: List[ConversationTurn] = []
        self._summaries: List[ConversationSummary] = []
        self._project_learnings: List[str] = []
        
        # Set up storage
        self._storage_path = storage_path or self._get_default_storage_path()
        self._db_path = os.path.join(self._storage_path, self.DEFAULT_DB_NAME)
        self._ensure_storage()
        
        # Load project memory if available
        if project_id:
            self._load_project_memory()
        
        log.info(f"MemoryManager initialized (session: {self._session_id[:8]}...)")
    
    def _get_default_storage_path(self) -> str:
        """Get default storage path in user's data directory"""
        # Use GNS3's standard data directory
        if os.name == "nt":
            base = os.environ.get("APPDATA", os.path.expanduser("~"))
            path = os.path.join(base, "GNS3", "ai_memory")
        elif os.name == "darwin":
            path = os.path.expanduser("~/Library/Application Support/GNS3/ai_memory")
        else:
            path = os.path.expanduser("~/.local/share/gns3/ai_memory")
        
        return path
    
    def _ensure_storage(self):
        """Ensure storage directory and database exist"""
        os.makedirs(self._storage_path, exist_ok=True)
        self._init_database()
    
    def _init_database(self):
        """Initialize SQLite database schema"""
        try:
            conn = sqlite3.connect(self._db_path)
            cursor = conn.cursor()
            
            # Conversations table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    project_id TEXT,
                    session_id TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    summary TEXT,
                    turns_json TEXT,
                    summaries_json TEXT
                )
            """)
            
            # Project memory table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS project_memory (
                    project_id TEXT PRIMARY KEY,
                    learnings_json TEXT,
                    last_topology_hash TEXT,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create indexes
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_conversations_project 
                ON conversations(project_id)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_conversations_session 
                ON conversations(session_id)
            """)
            
            conn.commit()
            conn.close()
            log.debug(f"Database initialized at {self._db_path}")
        except Exception as e:
            log.error(f"Failed to initialize database: {e}")
    
    def _default_token_counter(self, text: str) -> int:
        """Default token counter using character estimation"""
        if not text:
            return 0
        return int(len(str(text)) / 3.5) + 1
    
    # ========== Conversation Management ==========
    
    def add_turn(
        self,
        role: str,
        content: Any,
        tool_calls: Optional[List[Dict]] = None,
        tool_call_id: Optional[str] = None
    ) -> ConversationTurn:
        """
        Add a turn to the conversation.
        
        :param role: Message role (user, assistant, tool)
        :param content: Message content
        :param tool_calls: Tool calls (for assistant messages)
        :param tool_call_id: Tool call ID (for tool result messages)
        :return: The created turn
        """
        # Count tokens
        token_count = self._count_turn_tokens(role, content, tool_calls)
        
        turn = ConversationTurn(
            id=str(uuid.uuid4()),
            role=role,
            content=content,
            tool_calls=tool_calls,
            tool_call_id=tool_call_id,
            token_count=token_count
        )
        
        self._turns.append(turn)
        
        log.debug(f"Added turn: {role} ({token_count} tokens)")
        
        # Check if summarization is needed
        self._maybe_auto_summarize()
        
        return turn
    
    def _count_turn_tokens(
        self,
        role: str,
        content: Any,
        tool_calls: Optional[List[Dict]] = None
    ) -> int:
        """Count tokens for a turn"""
        tokens = 4  # Message overhead
        
        if isinstance(content, str):
            tokens += self._token_counter(content)
        elif isinstance(content, list):
            for block in content:
                if isinstance(block, dict):
                    tokens += self._token_counter(json.dumps(block))
        
        if tool_calls:
            tokens += self._token_counter(json.dumps(tool_calls))
        
        return tokens
    
    def get_conversation_for_llm(
        self,
        max_tokens: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get conversation formatted for LLM API call.
        
        Includes summaries of older turns and full recent turns.
        Respects token budget if specified.
        
        :param max_tokens: Maximum tokens allowed (optional)
        :return: List of message dicts for LLM
        """
        messages = []
        
        # Add summaries first (as context)
        for summary in self._summaries:
            messages.append(summary.to_message())
        
        # Add all turns
        for turn in self._turns:
            if not turn.is_summarized:
                messages.append(turn.to_message())
        
        # Truncate if needed
        if max_tokens:
            messages = self._truncate_messages(messages, max_tokens)
        
        return messages
    
    def _truncate_messages(
        self,
        messages: List[Dict[str, Any]],
        max_tokens: int
    ) -> List[Dict[str, Any]]:
        """Truncate messages to fit within token budget"""
        if not messages:
            return []
        
        # Count current tokens
        total_tokens = sum(
            self._token_counter(json.dumps(m)) for m in messages
        )
        
        if total_tokens <= max_tokens:
            return messages
        
        # Remove from the beginning (oldest), preserving at least recent turns
        truncated = list(messages)
        min_keep = min(4, len(truncated))  # Keep at least last 4 messages
        
        while len(truncated) > min_keep:
            current_tokens = sum(
                self._token_counter(json.dumps(m)) for m in truncated
            )
            if current_tokens <= max_tokens:
                break
            truncated.pop(0)
        
        log.info(f"Truncated messages from {len(messages)} to {len(truncated)}")
        return truncated
    
    def get_total_tokens(self) -> int:
        """Get total token count for current conversation"""
        summary_tokens = sum(s.token_count for s in self._summaries)
        turn_tokens = sum(t.token_count for t in self._turns if not t.is_summarized)
        return summary_tokens + turn_tokens
    
    def get_turn_count(self) -> int:
        """Get number of turns in current conversation"""
        return len([t for t in self._turns if not t.is_summarized])
    
    # ========== Summarization ==========
    
    def _maybe_auto_summarize(self):
        """Check if auto-summarization is needed"""
        active_turns = [t for t in self._turns if not t.is_summarized]
        
        if len(active_turns) >= self.SUMMARIZE_THRESHOLD_TURNS:
            self.summarize_old_turns()
    
    def summarize_old_turns(
        self,
        keep_recent: Optional[int] = None,
        summarizer: Optional[callable] = None
    ) -> Optional[ConversationSummary]:
        """
        Summarize older turns to reduce token count.
        
        :param keep_recent: Number of recent turns to keep (default: KEEP_RECENT_TURNS)
        :param summarizer: Optional LLM-based summarizer function
        :return: Created summary or None if nothing to summarize
        """
        if keep_recent is None:
            keep_recent = self.KEEP_RECENT_TURNS
        
        active_turns = [t for t in self._turns if not t.is_summarized]
        
        if len(active_turns) <= keep_recent:
            log.debug("Not enough turns to summarize")
            return None
        
        # Split turns
        to_summarize = active_turns[:-keep_recent]
        
        if not to_summarize:
            return None
        
        # Generate summary
        if summarizer:
            summary_content = summarizer(to_summarize)
        else:
            summary_content = self._simple_summarize(to_summarize)
        
        # Create summary object
        summary = ConversationSummary(
            id=str(uuid.uuid4()),
            content=summary_content,
            turn_ids=[t.id for t in to_summarize],
            token_count=self._token_counter(summary_content)
        )
        
        self._summaries.append(summary)
        
        # Mark turns as summarized
        for turn in to_summarize:
            turn.is_summarized = True
        
        log.info(f"Summarized {len(to_summarize)} turns into {summary.token_count} tokens")
        
        return summary
    
    def _simple_summarize(self, turns: List[ConversationTurn]) -> str:
        """
        Generate a simple text summary of conversation turns.
        
        :param turns: Turns to summarize
        :return: Summary text
        """
        if not turns:
            return ""
        
        summary_parts = ["Earlier in this conversation:"]
        
        # Extract key actions and topics
        for turn in turns:
            role = turn.role
            content = turn.content
            
            if isinstance(content, str):
                text = content
            elif isinstance(content, list):
                # Extract text from content blocks
                text_parts = []
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        text_parts.append(block.get("text", ""))
                text = " ".join(text_parts)
            else:
                text = str(content)
            
            # Truncate long content
            if len(text) > 200:
                text = text[:200] + "..."
            
            if role == "user":
                summary_parts.append(f"- User asked: {text}")
            elif role == "assistant":
                if turn.tool_calls:
                    tool_names = [tc.get("function", {}).get("name", "unknown") 
                                  for tc in turn.tool_calls]
                    summary_parts.append(f"- Assistant used tools: {', '.join(tool_names)}")
                elif text:
                    summary_parts.append(f"- Assistant responded: {text}")
            elif role == "tool":
                # Skip detailed tool results in summary
                pass
        
        return "\n".join(summary_parts[:15])  # Limit summary length
    
    def create_llm_summarizer(self, llm_call: callable) -> callable:
        """
        Create an LLM-based summarizer function.
        
        :param llm_call: Function that takes a prompt and returns response
        :return: Summarizer function
        """
        def summarizer(turns: List[ConversationTurn]) -> str:
            # Build conversation text
            conv_text = []
            for turn in turns:
                content = turn.content if isinstance(turn.content, str) else json.dumps(turn.content)
                conv_text.append(f"{turn.role}: {content[:500]}")
            
            prompt = f"""Summarize this conversation concisely, preserving key actions and decisions:

{chr(10).join(conv_text)}

Summary (focus on what was done, what was configured, any issues encountered):"""
            
            try:
                return llm_call(prompt)
            except Exception as e:
                log.warning(f"LLM summarization failed: {e}, using simple summary")
                return self._simple_summarize(turns)
        
        return summarizer
    
    # ========== Persistence ==========
    
    def save_session(self):
        """Save current session to database"""
        if not self._project_id:
            log.debug("No project ID, skipping session save")
            return
        
        try:
            conn = sqlite3.connect(self._db_path)
            cursor = conn.cursor()
            
            # Serialize data
            turns_json = json.dumps([t.to_dict() for t in self._turns])
            summaries_json = json.dumps([s.to_dict() for s in self._summaries])
            
            # Generate overall summary for quick reference
            overall_summary = self._generate_session_summary()
            
            cursor.execute("""
                INSERT OR REPLACE INTO conversations 
                (id, project_id, session_id, updated_at, summary, turns_json, summaries_json)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP, ?, ?, ?)
            """, (
                self._session_id,
                self._project_id,
                self._session_id,
                overall_summary,
                turns_json,
                summaries_json
            ))
            
            conn.commit()
            conn.close()
            
            log.info(f"Session saved: {len(self._turns)} turns")
        except Exception as e:
            log.error(f"Failed to save session: {e}")
    
    def load_session(self, session_id: Optional[str] = None) -> bool:
        """
        Load a previous session.
        
        :param session_id: Session to load (default: most recent for project)
        :return: True if session was loaded
        """
        if not self._project_id:
            return False
        
        try:
            conn = sqlite3.connect(self._db_path)
            cursor = conn.cursor()
            
            if session_id:
                cursor.execute("""
                    SELECT turns_json, summaries_json, session_id
                    FROM conversations
                    WHERE id = ? AND project_id = ?
                """, (session_id, self._project_id))
            else:
                # Load most recent session for project
                cursor.execute("""
                    SELECT turns_json, summaries_json, session_id
                    FROM conversations
                    WHERE project_id = ?
                    ORDER BY updated_at DESC
                    LIMIT 1
                """, (self._project_id,))
            
            row = cursor.fetchone()
            conn.close()
            
            if not row:
                log.debug("No previous session found")
                return False
            
            turns_json, summaries_json, loaded_session_id = row
            
            # Restore state
            self._turns = [ConversationTurn.from_dict(t) for t in json.loads(turns_json)]
            self._summaries = [ConversationSummary.from_dict(s) for s in json.loads(summaries_json)]
            self._session_id = loaded_session_id
            
            log.info(f"Session loaded: {len(self._turns)} turns, {len(self._summaries)} summaries")
            return True
            
        except Exception as e:
            log.error(f"Failed to load session: {e}")
            return False
    
    def _generate_session_summary(self) -> str:
        """Generate a brief summary of the session"""
        if not self._turns:
            return "Empty session"
        
        turn_count = len(self._turns)
        user_turns = len([t for t in self._turns if t.role == "user"])
        tool_uses = sum(1 for t in self._turns if t.tool_calls)
        
        return f"{user_turns} user messages, {tool_uses} tool uses, {turn_count} total turns"
    
    def get_recent_sessions(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get list of recent sessions for current project.
        
        :param limit: Maximum sessions to return
        :return: List of session metadata
        """
        if not self._project_id:
            return []
        
        try:
            conn = sqlite3.connect(self._db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT id, session_id, created_at, updated_at, summary
                FROM conversations
                WHERE project_id = ?
                ORDER BY updated_at DESC
                LIMIT ?
            """, (self._project_id, limit))
            
            rows = cursor.fetchall()
            conn.close()
            
            return [
                {
                    "id": row[0],
                    "session_id": row[1],
                    "created_at": row[2],
                    "updated_at": row[3],
                    "summary": row[4]
                }
                for row in rows
            ]
        except Exception as e:
            log.error(f"Failed to get recent sessions: {e}")
            return []
    
    # ========== Project Memory ==========
    
    def _load_project_memory(self):
        """Load project-specific learnings"""
        if not self._project_id:
            return
        
        try:
            conn = sqlite3.connect(self._db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT learnings_json FROM project_memory WHERE project_id = ?
            """, (self._project_id,))
            
            row = cursor.fetchone()
            conn.close()
            
            if row and row[0]:
                self._project_learnings = json.loads(row[0])
                log.debug(f"Loaded {len(self._project_learnings)} project learnings")
        except Exception as e:
            log.error(f"Failed to load project memory: {e}")
    
    def add_learning(self, learning: str):
        """
        Add a learning/preference to project memory.
        
        :param learning: Learning to remember (e.g., "User prefers OSPF over EIGRP")
        """
        if learning not in self._project_learnings:
            self._project_learnings.append(learning)
            self._save_project_memory()
            log.info(f"Added learning: {learning[:50]}...")
    
    def get_learnings(self) -> List[str]:
        """Get all learnings for current project"""
        return list(self._project_learnings)
    
    def get_project_memory_context(self) -> str:
        """
        Get project memory as context string for LLM.
        
        :return: Formatted context string
        """
        if not self._project_learnings:
            return ""
        
        context = "## Project Notes (from previous sessions)\n\n"
        for learning in self._project_learnings[:10]:  # Limit to 10
            context += f"- {learning}\n"
        
        return context
    
    def _save_project_memory(self):
        """Save project learnings to database"""
        if not self._project_id:
            return
        
        try:
            conn = sqlite3.connect(self._db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT OR REPLACE INTO project_memory 
                (project_id, learnings_json, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
            """, (self._project_id, json.dumps(self._project_learnings)))
            
            conn.commit()
            conn.close()
        except Exception as e:
            log.error(f"Failed to save project memory: {e}")
    
    # ========== Utility Methods ==========
    
    def clear_conversation(self):
        """Clear current conversation (keeps project memory)"""
        self._turns = []
        self._summaries = []
        self._session_id = str(uuid.uuid4())
        log.info("Conversation cleared")
    
    def clear_all(self):
        """Clear everything including project memory"""
        self.clear_conversation()
        self._project_learnings = []
        log.info("All memory cleared")
    
    def set_project(self, project_id: str):
        """
        Switch to a different project.
        
        :param project_id: New project ID
        """
        # Save current session first
        if self._project_id:
            self.save_session()
        
        # Switch project
        self._project_id = project_id
        self.clear_conversation()
        self._load_project_memory()
        
        log.info(f"Switched to project: {project_id}")
    
    def set_token_counter(self, counter: callable):
        """
        Set the token counting function.
        
        :param counter: Function that takes text and returns token count
        """
        self._token_counter = counter
    
    def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics"""
        return {
            "session_id": self._session_id,
            "project_id": self._project_id,
            "turn_count": len(self._turns),
            "active_turns": len([t for t in self._turns if not t.is_summarized]),
            "summary_count": len(self._summaries),
            "total_tokens": self.get_total_tokens(),
            "learnings_count": len(self._project_learnings)
        }
