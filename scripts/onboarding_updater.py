"""
Onboarding Updater (Pipeline B).
Takes an existing v1 Account Memo, processes an onboarding transcript,
and produces v2 memo + agent spec + changelog.
"""

import json
import copy
from datetime import datetime
from scripts.utils import (
    read_json, write_json, write_text, read_transcript,
    compute_diff, format_changelog_md,
    store_account, store_changelog_db,
    OUTPUTS_DIR, CHANGELOG_DIR, logger
)
from scripts.extract import extract_from_transcript
from scripts.memo_generator import generate_memo
from scripts.agent_spec_generator import generate_agent_spec, save_agent_spec


def merge_memo(v1_memo: dict, onboarding_extracted: dict) -> dict:
    """
    Merge onboarding data into v1 memo to produce v2.

    Rules:
    - Onboarding data overrides demo data (explicit > assumed)
    - New fields are added
    - Unchanged fields are preserved
    - null/empty onboarding fields do NOT override existing v1 data

    Args:
        v1_memo: Existing v1 Account Memo
        onboarding_extracted: Raw extraction dict from onboarding transcript

    Returns:
        Updated v2 Account Memo
    """
    v2 = copy.deepcopy(v1_memo)

    # Company name — ALWAYS preserve v1 company name
    # Onboarding is for the same company; the extractor often picks up wrong
    # phrases from conversational transcripts, so we keep v1 name
    # Account ID also stays the same

    # Business hours — override only non-null fields
    bh = onboarding_extracted.get("business_hours", {})
    if bh.get("days"):
        v2["business_hours"]["days"] = bh["days"]
    if bh.get("start"):
        v2["business_hours"]["start"] = bh["start"]
    if bh.get("end"):
        v2["business_hours"]["end"] = bh["end"]
    if bh.get("timezone"):
        v2["business_hours"]["timezone"] = bh["timezone"]

    # Office address
    if onboarding_extracted.get("office_address"):
        v2["office_address"] = onboarding_extracted["office_address"]

    # Services — merge (union), don't replace
    new_services = onboarding_extracted.get("services_supported", [])
    if new_services:
        existing = set(v2.get("services_supported", []))
        existing.update(new_services)
        v2["services_supported"] = sorted(list(existing))

    # Emergency definitions — merge
    new_emergencies = onboarding_extracted.get("emergency_definition", [])
    if new_emergencies:
        existing = set(v2.get("emergency_definition", []))
        existing.update(new_emergencies)
        v2["emergency_definition"] = sorted(list(existing))

    # Emergency routing — override if provided
    er = onboarding_extracted.get("emergency_routing_rules", {})
    if er.get("who_to_call"):
        v2["emergency_routing_rules"]["who_to_call"] = er["who_to_call"]
    if er.get("order"):
        v2["emergency_routing_rules"]["order"] = er["order"]
    if er.get("fallback"):
        v2["emergency_routing_rules"]["fallback"] = er["fallback"]

    # Non-emergency routing
    ner = onboarding_extracted.get("non_emergency_routing_rules", {})
    if ner.get("during_hours"):
        v2["non_emergency_routing_rules"]["during_hours"] = ner["during_hours"]
    if ner.get("after_hours"):
        v2["non_emergency_routing_rules"]["after_hours"] = ner["after_hours"]

    # Call transfer rules
    ctr = onboarding_extracted.get("call_transfer_rules", {})
    if ctr.get("timeout_seconds"):
        v2["call_transfer_rules"]["timeout_seconds"] = ctr["timeout_seconds"]
    if ctr.get("retries"):
        v2["call_transfer_rules"]["retries"] = ctr["retries"]
    if ctr.get("failure_message"):
        v2["call_transfer_rules"]["failure_message"] = ctr["failure_message"]

    # Integration constraints — merge
    new_constraints = onboarding_extracted.get("integration_constraints", [])
    if new_constraints:
        existing = list(v2.get("integration_constraints", []))
        for c in new_constraints:
            if c not in existing:
                existing.append(c)
        v2["integration_constraints"] = existing

    # Flow summaries — override if provided
    if onboarding_extracted.get("after_hours_flow_summary"):
        v2["after_hours_flow_summary"] = onboarding_extracted["after_hours_flow_summary"]
    if onboarding_extracted.get("office_hours_flow_summary"):
        v2["office_hours_flow_summary"] = onboarding_extracted["office_hours_flow_summary"]

    # Update version and timestamps
    v2["version"] = "v2"
    v2["updated_at"] = datetime.now().isoformat()

    # Re-evaluate unknowns
    from scripts.extract import identify_unknowns
    v2["questions_or_unknowns"] = identify_unknowns(v2)

    # Update notes
    v2["notes"] = f"{v2.get('notes', '')}. Updated from onboarding call transcript.".strip(". ")

    return v2


def process_onboarding(account_id: str, onboarding_filepath: str) -> dict:
    """
    Full Pipeline B: Onboarding transcript → v2 memo + agent spec + changelog.

    Args:
        account_id: Account ID to update
        onboarding_filepath: Path to onboarding transcript file

    Returns:
        dict with keys: 'v2_memo', 'v2_spec', 'changelog', 'changes'
    """
    # Load v1 memo
    v1_path = OUTPUTS_DIR / account_id / "v1" / "account_memo.json"
    if not v1_path.exists():
        raise FileNotFoundError(f"No v1 memo found for account: {account_id} at {v1_path}")

    v1_memo = read_json(v1_path)
    logger.info(f"Loaded v1 memo for: {account_id}")

    # Read and extract from onboarding transcript
    text = read_transcript(onboarding_filepath)
    onboarding_extracted = extract_from_transcript(text, "onboarding")
    logger.info(f"Extracted onboarding data for: {account_id}")

    # Merge to create v2
    v2_memo = merge_memo(v1_memo, onboarding_extracted)

    # Compute diff
    changes = compute_diff(v1_memo, v2_memo)
    logger.info(f"Computed {len(changes)} changes for: {account_id}")

    # Save v2 memo
    v2_memo_path = OUTPUTS_DIR / account_id / "v2" / "account_memo.json"
    write_json(v2_memo, v2_memo_path)

    # Generate and save v2 agent spec
    v2_spec = generate_agent_spec(v2_memo)
    save_agent_spec(v2_spec, "v2")

    # Generate changelog
    changelog_md = format_changelog_md(account_id, v2_memo["company_name"], changes)

    # Save changelog to account output dir
    changelog_account_path = OUTPUTS_DIR / account_id / "v2" / "changelog.md"
    write_text(changelog_md, changelog_account_path)

    # Save changelog to global changelog dir
    changelog_global_path = CHANGELOG_DIR / f"{account_id}_changelog.md"
    write_text(changelog_md, changelog_global_path)

    # Store in database
    store_account(account_id, v2_memo["company_name"], "v2", v2_memo, v2_spec)
    store_changelog_db(account_id, "v1", "v2", changes)

    # Also save changes as JSON
    changes_json_path = OUTPUTS_DIR / account_id / "v2" / "changes.json"
    write_json({"account_id": account_id, "from_version": "v1", "to_version": "v2",
                "changes": changes, "generated_at": datetime.now().isoformat()}, changes_json_path)

    logger.info(f"Pipeline B complete: {account_id} v1 → v2 ({len(changes)} changes)")

    return {
        "v2_memo": v2_memo,
        "v2_spec": v2_spec,
        "changelog": changelog_md,
        "changes": changes
    }


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 2:
        acc_id = sys.argv[1]
        onb_file = sys.argv[2]
        result = process_onboarding(acc_id, onb_file)
        print(f"Updated {acc_id}: {len(result['changes'])} changes")
        print(result["changelog"])
    else:
        print("Usage: python -m scripts.onboarding_updater <account_id> <onboarding_transcript.txt>")
