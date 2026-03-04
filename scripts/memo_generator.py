"""
Account Memo JSON Generator (Pipeline A).
Takes extracted data from extract.py and produces structured Account Memo JSON.
"""

import json
from datetime import datetime
from scripts.utils import (
    create_empty_memo, generate_account_id, write_json,
    store_account, OUTPUTS_DIR, logger
)
from scripts.extract import extract_from_transcript, identify_unknowns


def generate_memo(transcript_text: str, transcript_type: str = "demo",
                  company_name_override: str = None) -> dict:
    """
    Generate an Account Memo JSON from a transcript.

    Args:
        transcript_text: Raw transcript text
        transcript_type: "demo" or "onboarding"
        company_name_override: Override extracted company name if provided

    Returns:
        Complete Account Memo dict
    """
    # Extract structured data
    extracted = extract_from_transcript(transcript_text, transcript_type)

    # Build memo from template
    memo = create_empty_memo()

    # Company name
    company_name = company_name_override or extracted["company_name"] or "Unknown Company"
    account_id = generate_account_id(company_name)

    memo["account_id"] = account_id
    memo["company_name"] = company_name
    memo["business_hours"] = extracted["business_hours"]
    memo["office_address"] = extracted["office_address"]
    memo["services_supported"] = extracted["services_supported"]
    memo["emergency_definition"] = extracted["emergency_definition"]
    memo["emergency_routing_rules"] = extracted["emergency_routing_rules"]
    memo["non_emergency_routing_rules"] = extracted["non_emergency_routing_rules"]
    memo["call_transfer_rules"] = extracted["call_transfer_rules"]
    memo["integration_constraints"] = extracted["integration_constraints"]
    memo["after_hours_flow_summary"] = extracted["after_hours_flow_summary"]
    memo["office_hours_flow_summary"] = extracted["office_hours_flow_summary"]

    # Version and timestamps
    version = "v1" if transcript_type == "demo" else "v2"
    memo["version"] = version
    memo["created_at"] = datetime.now().isoformat()
    memo["updated_at"] = datetime.now().isoformat()

    # Identify unknowns — only truly missing data
    memo["questions_or_unknowns"] = identify_unknowns(memo)

    # Notes
    phone_numbers = extracted.get("phone_numbers", [])
    notes_parts = []
    if phone_numbers:
        notes_parts.append(f"Phone numbers found: {', '.join(phone_numbers)}")
    notes_parts.append(f"Extracted from {transcript_type} call transcript")
    memo["notes"] = ". ".join(notes_parts)

    return memo


def save_memo(memo: dict, version: str = "v1") -> str:
    """
    Save Account Memo to JSON file and database.

    Args:
        memo: Account Memo dict
        version: "v1" or "v2"

    Returns:
        Path to saved JSON file
    """
    account_id = memo["account_id"]
    output_dir = OUTPUTS_DIR / account_id / version
    output_path = output_dir / "account_memo.json"

    # Write to JSON file
    write_json(memo, output_path)

    # Store in SQLite
    store_account(
        account_id=account_id,
        company_name=memo["company_name"],
        version=version,
        memo=memo
    )

    logger.info(f"Memo saved: {account_id} ({version}) -> {output_path}")
    return str(output_path)


def process_demo_transcript(filepath: str, company_name_override: str = None) -> dict:
    """
    Full Pipeline A: Demo transcript → Account Memo v1.

    Args:
        filepath: Path to demo transcript .txt file
        company_name_override: Optional company name override

    Returns:
        Generated Account Memo dict
    """
    from scripts.utils import read_transcript

    logger.info(f"Processing demo transcript: {filepath}")
    text = read_transcript(filepath)
    memo = generate_memo(text, "demo", company_name_override)
    save_memo(memo, "v1")
    logger.info(f"Pipeline A complete: {memo['account_id']} v1")
    return memo


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        filepath = sys.argv[1]
        company = sys.argv[2] if len(sys.argv) > 2 else None
        memo = process_demo_transcript(filepath, company)
        print(json.dumps(memo, indent=2))
    else:
        print("Usage: python -m scripts.memo_generator <transcript.txt> [company_name]")
