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
Cursor-style Agent Flow Widget - orchestrates the complete agent UX flow.

This widget manages the visual state machine for agent operations:
1. Thinking state (faded text, timer)
2. File operations state (file change blocks)
3. Exploring state (collapsible summary)
4. Planning state (progress + status)
5. Complete state (files panel active)

The flow matches Cursor's agent UX exactly.
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

from ...qt import QtWidgets, QtCore, QtGui

from .build_header import BuildHeader, AgentModeHeader
from .thinking_panel import ThinkingPanel
from .file_change_block import FileChangeBlock, FileChange, FileChangeType, FileChangesGroup
from .task_list import Task, TaskStatus, CompactTodoHeader
from .exploring_section import ExploringSection, StatusSection
from .changes_panel import FilesPanel, ProgressStatusBar


class AgentState(Enum):
    """Agent flow states"""
    IDLE = "idle"
    THINKING = "thinking"
    FILE_OPERATIONS = "file_operations"
    EXPLORING = "exploring"
    PLANNING = "planning"
    EXECUTING = "executing"
    COMPLETE = "complete"
    ERROR = "error"


@dataclass
class AgentFlowState:
    """Current state of the agent flow"""
    state: AgentState
    title: str = ""
    thinking_text: str = ""
    thinking_summary: str = ""
    tasks: List[Task] = None
    file_changes: List[FileChange] = None
    exploring_summary: str = ""
    exploring_content: str = ""
    progress: int = 0
    status_text: str = ""
    error_message: str = ""
    
    def __post_init__(self):
        if self.tasks is None:
            self.tasks = []
        if self.file_changes is None:
            self.file_changes = []


class AgentFlowWidget(QtWidgets.QWidget):
    """
    Cursor-style Agent Flow Widget.
    
    Orchestrates the complete agent UX flow with smooth transitions
    between states. This widget contains all the sub-widgets and
    manages their visibility and content based on the current state.
    
    Structure:
    +-----------------------------------------------+
    | Build ⌘= Terminal Approval UX                  |  <- BuildHeader
    +-----------------------------------------------+
    | ⏺ Create ApprovalManager...              2/5  |  <- CompactTodoHeader
    +-----------------------------------------------+
    | Thought for 1s                                 |  <- ThinkingPanel
    +-----------------------------------------------+
    | ⊕ command_approval.py    (new) +589           |  <- FileChangeBlock
    | [code preview...]                             |
    +-----------------------------------------------+
    | Completed 1 of 5 to-dos                       |  <- Progress text
    +-----------------------------------------------+
    | Exploring ▼                                   |  <- ExploringSection
    | Now let me update the widgets...              |
    +-----------------------------------------------+
    | [=========                                 ]  |  <- ProgressStatusBar
    | Planning next moves                           |
    +-----------------------------------------------+
    | > 3 Files    Ctrl+Shift+Enter  [Stop] [Review]|  <- FilesPanel
    +-----------------------------------------------+
    """
    
    # Signals
    state_changed = QtCore.Signal(str)  # AgentState value
    stop_requested = QtCore.Signal()
    review_requested = QtCore.Signal()
    task_completed = QtCore.Signal(str)  # task_id
    
    def __init__(self, theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._state = AgentState.IDLE
        self._flow_state = AgentFlowState(state=AgentState.IDLE)
        
        self._setup_ui()
        self._connect_signals()
        self._apply_style()
        
        # Start in idle state (most widgets hidden)
        self._update_visibility()
    
    def _setup_ui(self):
        """Setup the agent flow UI"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Build header
        self._build_header = AgentModeHeader(theme=self._theme)
        self._build_header.setVisible(False)
        layout.addWidget(self._build_header)
        
        # Compact todo header
        self._todo_header = CompactTodoHeader(theme=self._theme)
        self._todo_header.setVisible(False)
        layout.addWidget(self._todo_header)
        
        # Thinking panel
        self._thinking_panel = ThinkingPanel(theme=self._theme)
        self._thinking_panel.setVisible(False)
        layout.addWidget(self._thinking_panel)
        
        # File changes container
        self._file_changes_group = FileChangesGroup(theme=self._theme)
        self._file_changes_group.setVisible(False)
        layout.addWidget(self._file_changes_group)
        
        # Completed todos text
        self._completed_label = QtWidgets.QLabel("")
        font = QtGui.QFont()
        font.setPointSize(11)
        self._completed_label.setFont(font)
        self._completed_label.setVisible(False)
        layout.addWidget(self._completed_label)
        
        # Exploring section
        self._exploring_section = StatusSection(section_type="exploring", theme=self._theme)
        self._exploring_section.setVisible(False)
        layout.addWidget(self._exploring_section)
        
        # Progress status bar
        self._progress_bar = ProgressStatusBar(theme=self._theme)
        self._progress_bar.setVisible(False)
        layout.addWidget(self._progress_bar)
        
        # Files panel (bottom bar)
        self._files_panel = FilesPanel(theme=self._theme)
        self._files_panel.setVisible(False)
        layout.addWidget(self._files_panel)
        
        # Add stretch to push everything up
        layout.addStretch()
    
    def _connect_signals(self):
        """Connect internal signals"""
        self._files_panel.stop_requested.connect(self.stop_requested.emit)
        self._files_panel.review_requested.connect(self.review_requested.emit)
        self._todo_header.expand_requested.connect(self._on_todo_expand)
        self._thinking_panel.thinking_complete.connect(self._on_thinking_complete)
    
    def _apply_style(self):
        """Apply Cursor-style theme"""
        if self._theme == "dark":
            text_color = "#6e6e6e"
            bg_color = "transparent"
        else:
            text_color = "#656d76"
            bg_color = "transparent"
        
        self.setStyleSheet(f"""
            AgentFlowWidget {{
                background: {bg_color};
            }}
        """)
        
        self._completed_label.setStyleSheet(f"""
            color: {text_color};
            padding: 4px 0;
        """)
    
    def _update_visibility(self):
        """Update widget visibility based on current state"""
        state = self._state
        
        # Build header - visible when we have a title
        self._build_header.setVisible(bool(self._flow_state.title))
        
        # Todo header - visible when we have tasks
        self._todo_header.setVisible(len(self._flow_state.tasks) > 0)
        
        # Thinking panel - visible during thinking state
        self._thinking_panel.setVisible(state == AgentState.THINKING)
        
        # File changes - visible when we have file changes
        has_files = len(self._flow_state.file_changes) > 0
        self._file_changes_group.setVisible(has_files)
        
        # Completed label - visible after thinking with completed tasks
        show_completed = (
            state in (AgentState.FILE_OPERATIONS, AgentState.EXPLORING, 
                      AgentState.PLANNING, AgentState.COMPLETE) and
            len(self._flow_state.tasks) > 0
        )
        self._completed_label.setVisible(show_completed)
        
        # Exploring section - visible during exploring state
        self._exploring_section.setVisible(
            state in (AgentState.EXPLORING, AgentState.PLANNING, AgentState.COMPLETE)
        )
        
        # Progress bar - visible during planning/executing
        self._progress_bar.setVisible(
            state in (AgentState.PLANNING, AgentState.EXECUTING)
        )
        
        # Files panel - visible when we have file changes or complete
        self._files_panel.setVisible(
            has_files or state == AgentState.COMPLETE
        )
    
    def _on_todo_expand(self):
        """Handle todo header expansion request"""
        # Could emit signal to show full task list
        pass
    
    def _on_thinking_complete(self, elapsed_seconds: int):
        """Handle thinking completion"""
        # Transition to next state if we have file changes
        if self._flow_state.file_changes:
            self.set_state(AgentState.FILE_OPERATIONS)
    
    # ========== Public API ==========
    
    def set_theme(self, theme: str):
        """Update theme for all widgets"""
        self._theme = theme
        self._apply_style()
        
        self._build_header.set_theme(theme)
        self._todo_header.set_theme(theme)
        self._thinking_panel.set_theme(theme)
        self._file_changes_group.set_theme(theme)
        self._exploring_section.set_theme(theme)
        self._progress_bar.set_theme(theme)
        self._files_panel.set_theme(theme)
    
    def set_state(self, state: AgentState):
        """Set the current agent state"""
        old_state = self._state
        self._state = state
        self._flow_state.state = state
        
        # Handle state transitions
        if state == AgentState.THINKING:
            self._thinking_panel.start_thinking()
            self._build_header.set_status("working")
        elif state == AgentState.COMPLETE:
            self._build_header.set_status("complete")
            self._files_panel.set_active(False)
        elif state == AgentState.ERROR:
            self._build_header.set_status("error")
        elif state == AgentState.IDLE:
            self._build_header.set_status("idle")
        
        self._update_visibility()
        self.state_changed.emit(state.value)
    
    def get_state(self) -> AgentState:
        """Get the current state"""
        return self._state
    
    def set_title(self, title: str):
        """Set the task title"""
        self._flow_state.title = title
        self._build_header.set_title(title)
        self._update_visibility()
    
    def set_tasks(self, tasks: List[Task]):
        """Set the tasks"""
        self._flow_state.tasks = tasks
        self._todo_header.set_tasks(tasks)
        self._update_completed_label()
        self._update_visibility()
    
    def add_task(self, task: Task):
        """Add a task"""
        self._flow_state.tasks.append(task)
        self._todo_header.add_task(task)
        self._update_completed_label()
        self._update_visibility()
    
    def update_task(self, task_id: str, status: TaskStatus):
        """Update a task's status"""
        for task in self._flow_state.tasks:
            if task.id == task_id:
                task.status = status
                break
        self._todo_header.update_task(task_id, status)
        self._update_completed_label()
        
        if status == TaskStatus.COMPLETED:
            self.task_completed.emit(task_id)
    
    def _update_completed_label(self):
        """Update the completed todos label"""
        completed, total = self._todo_header.get_progress()
        if total > 0:
            self._completed_label.setText(f"Completed {completed} of {total} to-do{'s' if total != 1 else ''}")
    
    def start_thinking(self):
        """Start thinking state"""
        self.set_state(AgentState.THINKING)
    
    def append_thinking(self, text: str):
        """Append text to thinking content"""
        self._flow_state.thinking_text += text
        self._thinking_panel.append_text(text)
    
    def finish_thinking(self, summary: str = None):
        """Finish thinking and show summary"""
        self._flow_state.thinking_summary = summary or ""
        self._thinking_panel.finish_thinking(summary)
    
    def add_file_change(self, file_change: FileChange) -> FileChangeBlock:
        """Add a file change"""
        self._flow_state.file_changes.append(file_change)
        block = self._file_changes_group.add_file_change(file_change)
        self._files_panel.set_file_count(len(self._flow_state.file_changes))
        self._update_visibility()
        return block
    
    def set_exploring_content(self, summary: str, content: str = ""):
        """Set exploring section content"""
        self._flow_state.exploring_summary = summary
        self._flow_state.exploring_content = content
        self._exploring_section.set_summary(summary)
        if content:
            self._exploring_section.set_content(content)
    
    def append_exploring_content(self, text: str):
        """Append to exploring content"""
        self._flow_state.exploring_content += text
        self._exploring_section.append_content(text)
    
    def set_progress(self, progress: int, status: str = ""):
        """Set progress bar value and status"""
        self._flow_state.progress = progress
        self._flow_state.status_text = status
        self._progress_bar.set_progress(progress)
        if status:
            self._progress_bar.set_status(status)
    
    def set_status(self, status: str):
        """Set status text"""
        self._flow_state.status_text = status
        self._progress_bar.set_status(status)
    
    def set_error(self, message: str):
        """Set error state"""
        self._flow_state.error_message = message
        self.set_state(AgentState.ERROR)
    
    def set_active(self, active: bool):
        """Set whether agent is actively working"""
        self._files_panel.set_active(active)
        if active:
            self._build_header.set_status("working")
        else:
            self._build_header.set_status("idle")
    
    def complete(self):
        """Mark agent flow as complete"""
        self.set_state(AgentState.COMPLETE)
    
    def clear(self):
        """Clear all content and reset to idle"""
        self._flow_state = AgentFlowState(state=AgentState.IDLE)
        
        self._build_header.set_title("")
        self._todo_header.clear()
        self._thinking_panel.clear()
        self._file_changes_group.clear()
        self._completed_label.setText("")
        self._exploring_section.clear()
        self._progress_bar.clear()
        self._files_panel.set_file_count(0)
        
        self.set_state(AgentState.IDLE)
    
    def get_flow_state(self) -> AgentFlowState:
        """Get the current flow state"""
        return self._flow_state


class CompactAgentFlow(QtWidgets.QWidget):
    """
    Compact version of AgentFlowWidget for inline use.
    
    Shows only the essential elements in a more compact layout.
    """
    
    def __init__(self, theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._state = AgentState.IDLE
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup compact UI"""
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(4)
        
        # Single-line status with progress
        self._status_line = QtWidgets.QWidget()
        status_layout = QtWidgets.QHBoxLayout(self._status_line)
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.setSpacing(8)
        
        # Status icon
        self._status_icon = QtWidgets.QLabel("●")
        font = QtGui.QFont()
        font.setPointSize(10)
        self._status_icon.setFont(font)
        status_layout.addWidget(self._status_icon)
        
        # Status text
        self._status_text = QtWidgets.QLabel("Idle")
        font = QtGui.QFont()
        font.setPointSize(12)
        self._status_text.setFont(font)
        status_layout.addWidget(self._status_text)
        
        status_layout.addStretch()
        
        # Progress counter
        self._progress_text = QtWidgets.QLabel("")
        font = QtGui.QFont()
        font.setPointSize(11)
        self._progress_text.setFont(font)
        status_layout.addWidget(self._progress_text)
        
        layout.addWidget(self._status_line)
    
    def _apply_style(self):
        """Apply Cursor-style theme"""
        if self._theme == "dark":
            text_color = "#6e6e6e"
            icon_color = "#8b8b8b"
        else:
            text_color = "#656d76"
            icon_color = "#8b949e"
        
        self._status_icon.setStyleSheet(f"color: {icon_color};")
        self._status_text.setStyleSheet(f"color: {text_color};")
        self._progress_text.setStyleSheet(f"color: {text_color};")
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def set_status(self, text: str, icon: str = "●"):
        """Set status text and icon"""
        self._status_text.setText(text)
        self._status_icon.setText(icon)
    
    def set_progress(self, completed: int, total: int):
        """Set progress counter"""
        if total > 0:
            self._progress_text.setText(f"{completed}/{total}")
        else:
            self._progress_text.setText("")
