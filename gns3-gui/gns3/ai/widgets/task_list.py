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
Task list widget for showing AI's planned steps.
Similar to Cursor's todo list visualization.
"""

from enum import Enum
from typing import List, Optional
from dataclasses import dataclass

from ...qt import QtWidgets, QtCore, QtGui


class TaskStatus(Enum):
    """Status of a task"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class Task:
    """Represents a single task in the list"""
    id: str
    description: str
    status: TaskStatus = TaskStatus.PENDING
    error: Optional[str] = None
    
    def to_dict(self):
        return {
            "id": self.id,
            "description": self.description,
            "status": self.status.value,
            "error": self.error
        }


class TaskItemWidget(QtWidgets.QWidget):
    """Widget for a single task item"""
    
    def __init__(self, task: Task, theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._task = task
        self._theme = theme
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the task item UI"""
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(8)
        
        # Status icon
        self._status_icon = QtWidgets.QLabel()
        self._status_icon.setFixedSize(20, 20)
        self._update_status_icon()
        layout.addWidget(self._status_icon)
        
        # Description
        self._description_label = QtWidgets.QLabel(self._task.description)
        self._description_label.setWordWrap(True)
        layout.addWidget(self._description_label, stretch=1)
    
    def _update_status_icon(self):
        """Update the status icon based on task status"""
        pixmap = QtGui.QPixmap(20, 20)
        pixmap.fill(QtCore.Qt.GlobalColor.transparent)
        
        painter = QtGui.QPainter(pixmap)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        
        status = self._task.status
        
        if status == TaskStatus.PENDING:
            # Empty circle
            color = QtGui.QColor("#9E9E9E")
            painter.setPen(QtGui.QPen(color, 2))
            painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
            painter.drawEllipse(3, 3, 14, 14)
            
        elif status == TaskStatus.IN_PROGRESS:
            # Half-filled circle (animated spinner would be better)
            color = QtGui.QColor("#2196F3")
            painter.setPen(QtGui.QPen(color, 2))
            painter.setBrush(QtGui.QBrush(color))
            # Draw arc to show progress
            painter.drawArc(3, 3, 14, 14, 90 * 16, 180 * 16)
            painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
            painter.drawEllipse(3, 3, 14, 14)
            
        elif status == TaskStatus.COMPLETED:
            # Checkmark in circle
            color = QtGui.QColor("#4CAF50")
            painter.setPen(QtGui.QPen(color, 2))
            painter.setBrush(QtGui.QBrush(color))
            painter.drawEllipse(3, 3, 14, 14)
            # Draw checkmark
            painter.setPen(QtGui.QPen(QtGui.QColor("#FFFFFF"), 2))
            painter.drawLine(6, 10, 9, 13)
            painter.drawLine(9, 13, 14, 6)
            
        elif status == TaskStatus.FAILED:
            # X in circle
            color = QtGui.QColor("#F44336")
            painter.setPen(QtGui.QPen(color, 2))
            painter.setBrush(QtGui.QBrush(color))
            painter.drawEllipse(3, 3, 14, 14)
            # Draw X
            painter.setPen(QtGui.QPen(QtGui.QColor("#FFFFFF"), 2))
            painter.drawLine(7, 7, 13, 13)
            painter.drawLine(13, 7, 7, 13)
            
        elif status == TaskStatus.CANCELLED:
            # Strikethrough circle
            color = QtGui.QColor("#9E9E9E")
            painter.setPen(QtGui.QPen(color, 2))
            painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
            painter.drawEllipse(3, 3, 14, 14)
            painter.drawLine(3, 10, 17, 10)
        
        painter.end()
        self._status_icon.setPixmap(pixmap)
    
    def _apply_style(self):
        """Apply theme styling"""
        status = self._task.status
        
        if self._theme == "dark":
            text_color = "#DEDEDE"
            if status == TaskStatus.COMPLETED:
                text_color = "#A5D6A7"
            elif status == TaskStatus.FAILED:
                text_color = "#EF9A9A"
            elif status == TaskStatus.IN_PROGRESS:
                text_color = "#90CAF9"
            elif status == TaskStatus.CANCELLED:
                text_color = "#888888"
        else:
            text_color = "#333333"
            if status == TaskStatus.COMPLETED:
                text_color = "#2E7D32"
            elif status == TaskStatus.FAILED:
                text_color = "#C62828"
            elif status == TaskStatus.IN_PROGRESS:
                text_color = "#1565C0"
            elif status == TaskStatus.CANCELLED:
                text_color = "#9E9E9E"
        
        # Strikethrough for completed or cancelled
        if status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED):
            self._description_label.setStyleSheet(
                f"color: {text_color}; text-decoration: line-through;"
            )
        else:
            self._description_label.setStyleSheet(f"color: {text_color};")
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
    
    def update_task(self, task: Task):
        """Update the task"""
        self._task = task
        self._description_label.setText(task.description)
        self._update_status_icon()
        self._apply_style()
    
    def get_task(self) -> Task:
        """Get the current task"""
        return self._task


class TaskListWidget(QtWidgets.QFrame):
    """
    Widget showing a list of planned tasks with status indicators.
    
    Similar to Cursor's todo list visualization:
    - Shows all planned steps
    - Updates status in real-time
    - Visual feedback for progress
    """
    
    def __init__(self, theme: str = "light", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._tasks: List[Task] = []
        self._task_widgets: List[TaskItemWidget] = []
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup the task list UI"""
        self._main_layout = QtWidgets.QVBoxLayout(self)
        self._main_layout.setContentsMargins(8, 8, 8, 8)
        self._main_layout.setSpacing(4)
        
        # Header
        header_layout = QtWidgets.QHBoxLayout()
        
        self._title_label = QtWidgets.QLabel("Planned Steps")
        font = QtGui.QFont()
        font.setBold(True)
        font.setPointSize(10)
        self._title_label.setFont(font)
        header_layout.addWidget(self._title_label)
        
        header_layout.addStretch()
        
        # Progress indicator
        self._progress_label = QtWidgets.QLabel("0/0")
        self._progress_label.setFont(QtGui.QFont("", 9))
        header_layout.addWidget(self._progress_label)
        
        self._main_layout.addLayout(header_layout)
        
        # Task list container
        self._tasks_container = QtWidgets.QWidget()
        self._tasks_layout = QtWidgets.QVBoxLayout(self._tasks_container)
        self._tasks_layout.setContentsMargins(0, 4, 0, 0)
        self._tasks_layout.setSpacing(2)
        
        self._main_layout.addWidget(self._tasks_container)
        
        # Add stretch at the end
        self._main_layout.addStretch()
        
        self.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
    
    def _apply_style(self):
        """Apply theme styling"""
        if self._theme == "dark":
            bg_color = "#3A3A3A"
            border_color = "#555555"
            text_color = "#DEDEDE"
        else:
            bg_color = "#F5F5F5"
            border_color = "#E0E0E0"
            text_color = "#333333"
        
        self.setStyleSheet(f"""
            TaskListWidget {{
                background-color: {bg_color};
                border: 1px solid {border_color};
                border-radius: 6px;
            }}
            QLabel {{
                color: {text_color};
                background: transparent;
            }}
        """)
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
        
        for widget in self._task_widgets:
            widget.set_theme(theme)
    
    def add_task(self, task_id: str, description: str, 
                 status: TaskStatus = TaskStatus.PENDING) -> Task:
        """
        Add a new task to the list.
        
        :param task_id: Unique identifier for the task
        :param description: Task description
        :param status: Initial status
        :return: The created Task
        """
        task = Task(id=task_id, description=description, status=status)
        self._tasks.append(task)
        
        # Create widget
        widget = TaskItemWidget(task, self._theme)
        self._task_widgets.append(widget)
        self._tasks_layout.addWidget(widget)
        
        self._update_progress()
        
        return task
    
    def update_task_status(self, task_id: str, status: TaskStatus, 
                          error: Optional[str] = None):
        """
        Update the status of a task.
        
        :param task_id: Task identifier
        :param status: New status
        :param error: Error message (for failed tasks)
        """
        for i, task in enumerate(self._tasks):
            if task.id == task_id:
                task.status = status
                task.error = error
                
                if i < len(self._task_widgets):
                    self._task_widgets[i].update_task(task)
                
                self._update_progress()
                break
    
    def set_tasks(self, tasks: List[dict]):
        """
        Set all tasks at once.
        
        :param tasks: List of task dicts with {id, description, status}
        """
        self.clear()
        
        for task_dict in tasks:
            status = TaskStatus(task_dict.get("status", "pending"))
            self.add_task(
                task_id=task_dict.get("id", f"task_{len(self._tasks)}"),
                description=task_dict.get("description", "Unknown task"),
                status=status
            )
    
    def get_tasks(self) -> List[Task]:
        """Get all tasks"""
        return self._tasks.copy()
    
    def get_task_by_id(self, task_id: str) -> Optional[Task]:
        """Get a task by ID"""
        for task in self._tasks:
            if task.id == task_id:
                return task
        return None
    
    def _update_progress(self):
        """Update the progress indicator"""
        total = len(self._tasks)
        completed = sum(
            1 for t in self._tasks 
            if t.status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED)
        )
        
        self._progress_label.setText(f"{completed}/{total}")
    
    def mark_current_complete(self):
        """Mark the current in-progress task as complete"""
        for task in self._tasks:
            if task.status == TaskStatus.IN_PROGRESS:
                self.update_task_status(task.id, TaskStatus.COMPLETED)
                break
    
    def start_next_task(self):
        """Start the next pending task"""
        for task in self._tasks:
            if task.status == TaskStatus.PENDING:
                self.update_task_status(task.id, TaskStatus.IN_PROGRESS)
                break
    
    def clear(self):
        """Clear all tasks"""
        self._tasks.clear()
        
        for widget in self._task_widgets:
            self._tasks_layout.removeWidget(widget)
            widget.deleteLater()
        
        self._task_widgets.clear()
        self._update_progress()
    
    def is_complete(self) -> bool:
        """Check if all tasks are complete"""
        if not self._tasks:
            return True
        
        return all(
            t.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED)
            for t in self._tasks
        )
    
    def has_failures(self) -> bool:
        """Check if any tasks failed"""
        return any(t.status == TaskStatus.FAILED for t in self._tasks)


class CompactTodoHeader(QtWidgets.QWidget):
    """
    Cursor-style compact single-line todo progress display.
    
    Shows: "⏺ Create ApprovalManager to handle approval queue...  2/5"
    
    Features:
    - Single line with current task description
    - Progress counter (completed/total)
    - Click to expand full task list
    - Status icon showing current task state
    """
    
    # Signals
    expand_requested = QtCore.Signal()
    
    def __init__(self, theme: str = "dark", parent=None):
        super().__init__(parent)
        
        self._theme = theme
        self._tasks: List[Task] = []
        self._expanded = False
        
        self._setup_ui()
        self._apply_style()
    
    def _setup_ui(self):
        """Setup compact single-line UI"""
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 6, 0, 6)
        layout.setSpacing(8)
        
        # Status icon (shows current task state)
        self._status_icon = QtWidgets.QLabel("⏺")
        font = QtGui.QFont()
        font.setPointSize(10)
        self._status_icon.setFont(font)
        self._status_icon.setFixedWidth(16)
        layout.addWidget(self._status_icon)
        
        # Current task description (truncated if needed)
        self._task_label = QtWidgets.QLabel("")
        font = QtGui.QFont()
        font.setPointSize(12)
        self._task_label.setFont(font)
        self._task_label.setWordWrap(False)
        layout.addWidget(self._task_label, stretch=1)
        
        # Progress counter (2/5)
        self._progress_label = QtWidgets.QLabel("0/0")
        font = QtGui.QFont()
        font.setPointSize(12)
        font.setBold(True)
        self._progress_label.setFont(font)
        layout.addWidget(self._progress_label)
        
        # Make clickable
        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
    
    def mousePressEvent(self, event):
        """Handle click to expand"""
        self.expand_requested.emit()
        super().mousePressEvent(event)
    
    def _apply_style(self):
        """Apply Cursor-style compact theme"""
        if self._theme == "dark":
            text_color = "#cccccc"
            dim_color = "#6e6e6e"
            progress_color = "#8b8b8b"
        else:
            text_color = "#1f2328"
            dim_color = "#656d76"
            progress_color = "#656d76"
        
        self.setStyleSheet(f"""
            CompactTodoHeader {{
                background: transparent;
            }}
        """)
        
        self._task_label.setStyleSheet(f"color: {text_color};")
        self._progress_label.setStyleSheet(f"color: {progress_color};")
    
    def _update_status_icon(self):
        """Update status icon based on current task"""
        current = self._get_current_task()
        
        if self._theme == "dark":
            pending_color = "#6e6e6e"
            progress_color = "#60a5fa"
            complete_color = "#22c55e"
            failed_color = "#ef4444"
        else:
            pending_color = "#9ca3af"
            progress_color = "#2563eb"
            complete_color = "#16a34a"
            failed_color = "#dc2626"
        
        if current:
            if current.status == TaskStatus.IN_PROGRESS:
                self._status_icon.setText("◐")
                self._status_icon.setStyleSheet(f"color: {progress_color};")
            elif current.status == TaskStatus.COMPLETED:
                self._status_icon.setText("✓")
                self._status_icon.setStyleSheet(f"color: {complete_color};")
            elif current.status == TaskStatus.FAILED:
                self._status_icon.setText("✗")
                self._status_icon.setStyleSheet(f"color: {failed_color};")
            else:
                self._status_icon.setText("○")
                self._status_icon.setStyleSheet(f"color: {pending_color};")
        else:
            self._status_icon.setText("○")
            self._status_icon.setStyleSheet(f"color: {pending_color};")
    
    def _get_current_task(self) -> Optional[Task]:
        """Get the current in-progress task, or next pending task"""
        for task in self._tasks:
            if task.status == TaskStatus.IN_PROGRESS:
                return task
        for task in self._tasks:
            if task.status == TaskStatus.PENDING:
                return task
        return self._tasks[-1] if self._tasks else None
    
    def _update_display(self):
        """Update the display with current task info"""
        current = self._get_current_task()
        
        if current:
            # Truncate description if too long
            desc = current.description
            if len(desc) > 60:
                desc = desc[:57] + "..."
            self._task_label.setText(desc)
        else:
            self._task_label.setText("No tasks")
        
        # Update progress counter
        total = len(self._tasks)
        completed = sum(
            1 for t in self._tasks
            if t.status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED)
        )
        self._progress_label.setText(f"{completed}/{total}")
        
        self._update_status_icon()
    
    def set_theme(self, theme: str):
        """Update theme"""
        self._theme = theme
        self._apply_style()
        self._update_status_icon()
    
    def set_tasks(self, tasks: List[Task]):
        """Set all tasks"""
        self._tasks = tasks.copy()
        self._update_display()
    
    def add_task(self, task: Task):
        """Add a task"""
        self._tasks.append(task)
        self._update_display()
    
    def update_task(self, task_id: str, status: TaskStatus):
        """Update a task's status"""
        for task in self._tasks:
            if task.id == task_id:
                task.status = status
                break
        self._update_display()
    
    def get_progress(self) -> tuple:
        """Get progress as (completed, total)"""
        total = len(self._tasks)
        completed = sum(
            1 for t in self._tasks
            if t.status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED)
        )
        return (completed, total)
    
    def get_completed_text(self) -> str:
        """Get 'Completed X of Y to-dos' text"""
        completed, total = self.get_progress()
        return f"Completed {completed} of {total} to-do{'s' if total != 1 else ''}"
    
    def clear(self):
        """Clear all tasks"""
        self._tasks.clear()
        self._update_display()
