"""
Shared utilities for Clara Answers Pipeline.
File I/O, JSON schema validation, ID generation, logging setup.
"""

import os
import re
import json
import hashlib
import logging
import sqlite3
from datetime import datetime
from pathlib import Path

# ─── Paths ───────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DEMO_DIR = DATA_DIR / "demo"
ONBOARDING_DIR = DATA_DIR / "onboarding"
OUTPUTS_DIR = PROJECT_ROOT / "outputs" / "accounts"
DB_PATH = PROJECT_ROOT / "db" / "clara.db"
TRACKER_PATH = PROJECT_ROOT / "tracker" / "tasks.json"
CHANGELOG_DIR = PROJECT_ROOT / "changelog"
LOG_PATH = PROJECT_ROOT / "pipeline.log"

# ─── Logging ─────────────────────────────────────────────────────────────────
def setup_logging(level=logging.INFO):
    """Configure logging to file and console."""
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(LOG_PATH, mode="a"),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger("clara-pipeline")

logger = setup_logging()

# ─── ID Generation ───────────────────────────────────────────────────────────
def generate_account_id(company_name: str) -> str:
    """Generate a deterministic account ID from company name (slugified)."""
    slug = re.sub(r'[^a-z0-9]+', '-', company_name.lower().strip())
    slug = slug.strip('-')
    return slug

def generate_run_id() -> str:
    """Generate unique run ID based on timestamp."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")

# ─── File I/O ────────────────────────────────────────────────────────────────
def read_transcript(filepath: str) -> str:
    """Read transcript file and return text content."""
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Transcript not found: {filepath}")
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

def write_json(data: dict, filepath: str | Path) -> None:
    """Write JSON data to file, creating directories as needed."""
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    logger.info(f"Written: {path}")

def read_json(filepath: str | Path) -> dict:
    """Read JSON file and return parsed dict."""
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"JSON not found: {filepath}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def write_text(content: str, filepath: str | Path) -> None:
    """Write text content to file."""
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    logger.info(f"Written: {path}")

# ─── Account Memo Schema ────────────────────────────────────────────────────
MEMO_SCHEMA_FIELDS = [
    "account_id",
    "company_name",
    "business_hours",
    "office_address",
    "services_supported",
    "emergency_definition",
    "emergency_routing_rules",
    "non_emergency_routing_rules",
    "call_transfer_rules",
    "integration_constraints",
    "after_hours_flow_summary",
    "office_hours_flow_summary",
    "questions_or_unknowns",
    "notes"
]

def create_empty_memo() -> dict:
    """Create an empty account memo with all required fields."""
    return {
        "account_id": None,
        "company_name": None,
        "business_hours": {
            "days": None,
            "start": None,
            "end": None,
            "timezone": None
        },
        "office_address": None,
        "services_supported": [],
        "emergency_definition": [],
        "emergency_routing_rules": {
            "who_to_call": [],
            "order": [],
            "fallback": None
        },
        "non_emergency_routing_rules": {
            "during_hours": None,
            "after_hours": None
        },
        "call_transfer_rules": {
            "timeout_seconds": None,
            "retries": None,
            "failure_message": None
        },
        "integration_constraints": [],
        "after_hours_flow_summary": None,
        "office_hours_flow_summary": None,
        "questions_or_unknowns": [],
        "notes": None,
        "version": "v1",
        "created_at": None,
        "updated_at": None
    }

def validate_memo(memo: dict) -> list:
    """Validate memo has required fields. Returns list of issues."""
    issues = []
    for field in MEMO_SCHEMA_FIELDS:
        if field not in memo:
            issues.append(f"Missing field: {field}")
    return issues

# ─── SQLite Database ─────────────────────────────────────────────────────────
def init_db():
    """Initialize SQLite database with schema."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS accounts (
            account_id TEXT PRIMARY KEY,
            company_name TEXT NOT NULL,
            version TEXT NOT NULL DEFAULT 'v1',
            memo_json TEXT NOT NULL,
            agent_spec_json TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS changelog (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id TEXT NOT NULL,
            from_version TEXT NOT NULL,
            to_version TEXT NOT NULL,
            changes_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (account_id) REFERENCES accounts(account_id)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pipeline_runs (
            run_id TEXT PRIMARY KEY,
            started_at TEXT NOT NULL,
            completed_at TEXT,
            status TEXT NOT NULL DEFAULT 'running',
            accounts_processed INTEGER DEFAULT 0,
            errors TEXT,
            summary TEXT
        )
    ''')
    conn.commit()
    conn.close()
    logger.info(f"Database initialized: {DB_PATH}")

def store_account(account_id: str, company_name: str, version: str,
                  memo: dict, agent_spec: dict = None):
    """Store or update an account in the database."""
    init_db()
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute('''
        INSERT INTO accounts (account_id, company_name, version, memo_json, agent_spec_json, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(account_id) DO UPDATE SET
            version = excluded.version,
            memo_json = excluded.memo_json,
            agent_spec_json = excluded.agent_spec_json,
            updated_at = excluded.updated_at
    ''', (account_id, company_name, version,
          json.dumps(memo), json.dumps(agent_spec) if agent_spec else None,
          now, now))
    conn.commit()
    conn.close()

def store_changelog_db(account_id: str, from_version: str, to_version: str, changes: list):
    """Store changelog entry in database."""
    init_db()
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    cursor.execute('''
        INSERT INTO changelog (account_id, from_version, to_version, changes_json, created_at)
        VALUES (?, ?, ?, ?, ?)
    ''', (account_id, from_version, to_version, json.dumps(changes), now))
    conn.commit()
    conn.close()

# ─── File Matching ───────────────────────────────────────────────────────────
def match_demo_onboarding_files() -> list:
    """
    Match demo files to onboarding files by account name.
    Expects filenames like: bens-electric_demo.txt / bens-electric_onboarding.txt
    Returns list of dicts with 'account_id', 'demo_file', 'onboarding_file'.
    """
    demo_files = {}
    onboarding_files = {}

    if DEMO_DIR.exists():
        for f in sorted(DEMO_DIR.glob("*.txt")):
            # Extract account name from filename (before _demo)
            name = f.stem.replace("_demo", "").replace("-demo", "")
            demo_files[name] = str(f)

    if ONBOARDING_DIR.exists():
        for f in sorted(ONBOARDING_DIR.glob("*.txt")):
            name = f.stem.replace("_onboarding", "").replace("-onboarding", "")
            onboarding_files[name] = str(f)

    # Build matched pairs
    all_accounts = set(list(demo_files.keys()) + list(onboarding_files.keys()))
    pairs = []
    for account_name in sorted(all_accounts):
        pairs.append({
            "account_id": generate_account_id(account_name),
            "account_name": account_name,
            "demo_file": demo_files.get(account_name),
            "onboarding_file": onboarding_files.get(account_name)
        })

    return pairs

# ─── Diff Computation ────────────────────────────────────────────────────────
def compute_diff(old: dict, new: dict, path: str = "") -> list:
    """
    Compute a structured diff between two dicts.
    Returns list of changes: {field, action, old_value, new_value}
    """
    changes = []

    all_keys = set(list(old.keys()) + list(new.keys()))
    skip_keys = {"version", "created_at", "updated_at"}

    for key in sorted(all_keys):
        if key in skip_keys:
            continue
        full_path = f"{path}.{key}" if path else key
        old_val = old.get(key)
        new_val = new.get(key)

        if old_val == new_val:
            continue

        if isinstance(old_val, dict) and isinstance(new_val, dict):
            changes.extend(compute_diff(old_val, new_val, full_path))
        elif old_val is None and new_val is not None:
            changes.append({
                "field": full_path,
                "action": "added",
                "old_value": old_val,
                "new_value": new_val
            })
        elif old_val is not None and new_val is None:
            changes.append({
                "field": full_path,
                "action": "removed",
                "old_value": old_val,
                "new_value": new_val
            })
        else:
            changes.append({
                "field": full_path,
                "action": "modified",
                "old_value": old_val,
                "new_value": new_val
            })

    return changes

def format_changelog_md(account_id: str, company_name: str, changes: list) -> str:
    """Format a list of changes into a markdown changelog."""
    lines = [
        f"# Changelog: {company_name}",
        f"**Account ID:** {account_id}",
        f"**Updated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"**Version:** v1 → v2",
        "",
        "## Changes",
        ""
    ]

    if not changes:
        lines.append("_No changes detected._")
        return "\n".join(lines)

    for change in changes:
        action = change["action"]
        field = change["field"]
        old_val = json.dumps(change["old_value"], indent=None) if change["old_value"] is not None else "_(empty)_"
        new_val = json.dumps(change["new_value"], indent=None) if change["new_value"] is not None else "_(empty)_"

        if action == "added":
            lines.append(f"### ✅ Added: `{field}`")
            lines.append(f"- **Value:** {new_val}")
        elif action == "removed":
            lines.append(f"### ❌ Removed: `{field}`")
            lines.append(f"- **Was:** {old_val}")
        elif action == "modified":
            lines.append(f"### ✏️ Modified: `{field}`")
            lines.append(f"- **Before:** {old_val}")
            lines.append(f"- **After:** {new_val}")
        lines.append("")

    return "\n".join(lines)
