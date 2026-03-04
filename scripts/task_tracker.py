"""
Local Task Tracker for Clara Answers Pipeline.
Zero-cost alternative to Asana — JSON-based task management.
"""

import json
from datetime import datetime
from pathlib import Path
from scripts.utils import TRACKER_PATH, logger


def _load_tasks() -> dict:
    """Load tasks from JSON file."""
    if TRACKER_PATH.exists():
        with open(TRACKER_PATH, "r") as f:
            return json.load(f)
    return {"tasks": [], "updated_at": None}


def _save_tasks(data: dict):
    """Save tasks to JSON file."""
    TRACKER_PATH.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = datetime.now().isoformat()
    with open(TRACKER_PATH, "w") as f:
        json.dump(data, f, indent=2)


def create_task(account_id: str, title: str, description: str = "",
                status: str = "pending") -> dict:
    """
    Create a new task.

    Args:
        account_id: Associated account ID
        title: Task title
        description: Task description
        status: Initial status (pending, in_progress, completed)

    Returns:
        Created task dict
    """
    data = _load_tasks()

    # Check for duplicate (idempotency)
    for task in data["tasks"]:
        if task["account_id"] == account_id and task["title"] == title:
            logger.info(f"Task already exists: {title}")
            return task

    task = {
        "id": len(data["tasks"]) + 1,
        "account_id": account_id,
        "title": title,
        "description": description,
        "status": status,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
        "notes": []
    }

    data["tasks"].append(task)
    _save_tasks(data)
    logger.info(f"Task created: [{task['id']}] {title}")
    return task


def update_task_status(account_id: str, status: str, note: str = "") -> bool:
    """
    Update the latest task for an account.

    Args:
        account_id: Account to update
        status: New status
        note: Optional note to add

    Returns:
        True if updated, False if not found
    """
    data = _load_tasks()

    # Find latest task for this account
    matching = [t for t in data["tasks"] if t["account_id"] == account_id]
    if not matching:
        logger.warning(f"No tasks found for account: {account_id}")
        return False

    task = matching[-1]
    task["status"] = status
    task["updated_at"] = datetime.now().isoformat()
    if note:
        task["notes"].append({
            "text": note,
            "timestamp": datetime.now().isoformat()
        })

    _save_tasks(data)
    logger.info(f"Task updated: [{task['id']}] → {status}")
    return True


def get_tasks(status: str = None, account_id: str = None) -> list:
    """Get tasks, optionally filtered by status or account."""
    data = _load_tasks()
    tasks = data["tasks"]

    if status:
        tasks = [t for t in tasks if t["status"] == status]
    if account_id:
        tasks = [t for t in tasks if t["account_id"] == account_id]

    return tasks


def print_task_summary():
    """Print a summary of all tasks."""
    data = _load_tasks()
    tasks = data["tasks"]

    if not tasks:
        print("No tasks found.")
        return

    pending = [t for t in tasks if t["status"] == "pending"]
    in_progress = [t for t in tasks if t["status"] == "in_progress"]
    completed = [t for t in tasks if t["status"] == "completed"]

    print(f"\n📋 Task Summary ({len(tasks)} total)")
    print(f"  ⏳ Pending:     {len(pending)}")
    print(f"  🔄 In Progress: {len(in_progress)}")
    print(f"  ✅ Completed:   {len(completed)}")
    print()

    for task in tasks:
        icon = {"pending": "⏳", "in_progress": "🔄", "completed": "✅"}.get(task["status"], "❓")
        print(f"  {icon} [{task['id']}] {task['title']} ({task['account_id']})")


if __name__ == "__main__":
    print_task_summary()
