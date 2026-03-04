"""
Batch Runner for Clara Answers Pipeline.
Processes all demo + onboarding transcripts end-to-end.
"""

import os
import sys
import json
import time
from datetime import datetime
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.utils import (
    match_demo_onboarding_files, init_db, generate_run_id,
    OUTPUTS_DIR, DB_PATH, logger, setup_logging
)
from scripts.memo_generator import process_demo_transcript
from scripts.agent_spec_generator import process_memo_to_spec
from scripts.onboarding_updater import process_onboarding
from scripts.task_tracker import create_task, update_task_status


def run_pipeline(clean: bool = False):
    """
    Run the full pipeline on all transcript files.

    Args:
        clean: If True, clear existing outputs before running
    """
    run_id = generate_run_id()
    logger.info(f"{'='*60}")
    logger.info(f"Pipeline Run: {run_id}")
    logger.info(f"{'='*60}")

    # Initialize database
    init_db()

    # Get matched file pairs
    pairs = match_demo_onboarding_files()

    if not pairs:
        logger.error("No transcript files found in data/demo/ or data/onboarding/")
        print("\nNo transcript files found!")
        print("Place demo transcripts in:       data/demo/<name>_demo.txt")
        print("Place onboarding transcripts in:  data/onboarding/<name>_onboarding.txt")
        return

    logger.info(f"Found {len(pairs)} account(s) to process")

    # Track results
    results = {
        "run_id": run_id,
        "started_at": datetime.now().isoformat(),
        "accounts": [],
        "errors": [],
        "summary": {}
    }

    # ─── Pipeline A: Process all demo transcripts ────────────────────────
    logger.info(f"\n{'─'*40}")
    logger.info("PIPELINE A: Demo Call → v1 Agent")
    logger.info(f"{'─'*40}")

    demo_count = 0
    for pair in pairs:
        account_id = pair["account_id"]
        demo_file = pair.get("demo_file")

        if not demo_file:
            logger.warning(f"No demo file for: {account_id}")
            continue

        try:
            # Check idempotency — skip if output exists and source unchanged
            v1_memo_path = OUTPUTS_DIR / account_id / "v1" / "account_memo.json"
            if v1_memo_path.exists() and not clean:
                source_mtime = os.path.getmtime(demo_file)
                output_mtime = os.path.getmtime(v1_memo_path)
                if output_mtime > source_mtime:
                    logger.info(f"Skipping {account_id} (v1 up to date)")
                    demo_count += 1
                    continue

            # Extract company name from filename
            account_name = pair["account_name"]
            company_name = account_name.replace("-", " ").replace("_", " ").title()

            # Run Pipeline A
            print(f"\n  ▸ Processing demo: {account_name}")
            memo = process_demo_transcript(demo_file, company_name)

            # Generate agent spec from memo
            spec = process_memo_to_spec(memo)

            # Create tracking task
            create_task(
                account_id=account_id,
                title=f"Review v1 agent for {memo['company_name']}",
                description=f"Review the preliminary agent configuration generated from demo call.",
                status="pending"
            )

            demo_count += 1
            results["accounts"].append({
                "account_id": account_id,
                "company_name": memo["company_name"],
                "v1_status": "success",
                "unknowns_count": len(memo.get("questions_or_unknowns", []))
            })

            print(f"    ✓ v1 memo: {len(memo.get('services_supported', []))} services, "
                  f"{len(memo.get('questions_or_unknowns', []))} unknowns")

        except Exception as e:
            logger.error(f"Error processing demo for {account_id}: {e}")
            results["errors"].append({
                "account_id": account_id,
                "pipeline": "A",
                "error": str(e)
            })
            print(f"    ✗ Error: {e}")

    logger.info(f"Pipeline A: {demo_count}/{len(pairs)} demo transcripts processed")

    # ─── Pipeline B: Process all onboarding transcripts ──────────────────
    logger.info(f"\n{'─'*40}")
    logger.info("PIPELINE B: Onboarding → v2 Agent")
    logger.info(f"{'─'*40}")

    onboarding_count = 0
    for pair in pairs:
        account_id = pair["account_id"]
        onboarding_file = pair.get("onboarding_file")

        if not onboarding_file:
            logger.warning(f"No onboarding file for: {account_id}")
            continue

        try:
            # Check idempotency
            v2_memo_path = OUTPUTS_DIR / account_id / "v2" / "account_memo.json"
            if v2_memo_path.exists() and not clean:
                source_mtime = os.path.getmtime(onboarding_file)
                output_mtime = os.path.getmtime(v2_memo_path)
                if output_mtime > source_mtime:
                    logger.info(f"Skipping {account_id} (v2 up to date)")
                    onboarding_count += 1
                    continue

            # Run Pipeline B
            print(f"\n  ▸ Processing onboarding: {pair['account_name']}")
            result = process_onboarding(account_id, onboarding_file)

            # Update tracking task
            update_task_status(account_id, "completed",
                             note=f"v2 generated: {len(result['changes'])} changes")

            # Create new tracking task for v2 review
            create_task(
                account_id=account_id,
                title=f"Review v2 agent for {result['v2_memo']['company_name']}",
                description=f"Review updated agent after onboarding. {len(result['changes'])} changes applied.",
                status="pending"
            )

            onboarding_count += 1

            # Update results
            for acc in results["accounts"]:
                if acc["account_id"] == account_id:
                    acc["v2_status"] = "success"
                    acc["changes_count"] = len(result["changes"])
                    break

            print(f"    ✓ v2 memo: {len(result['changes'])} changes applied")

        except Exception as e:
            logger.error(f"Error processing onboarding for {account_id}: {e}")
            results["errors"].append({
                "account_id": account_id,
                "pipeline": "B",
                "error": str(e)
            })
            print(f"    ✗ Error: {e}")

    logger.info(f"Pipeline B: {onboarding_count}/{len(pairs)} onboarding transcripts processed")

    # ─── Summary ─────────────────────────────────────────────────────────
    results["completed_at"] = datetime.now().isoformat()
    results["summary"] = {
        "total_accounts": len(pairs),
        "demo_processed": demo_count,
        "onboarding_processed": onboarding_count,
        "total_errors": len(results["errors"]),
        "run_duration_seconds": 0
    }

    # Save run results
    from scripts.utils import write_json
    run_results_path = OUTPUTS_DIR.parent / "pipeline_runs" / f"{run_id}.json"
    write_json(results, run_results_path)

    # Print summary
    print(f"\n{'='*60}")
    print(f"  PIPELINE RUN COMPLETE: {run_id}")
    print(f"{'='*60}")
    print(f"  Accounts found:       {len(pairs)}")
    print(f"  Demo → v1:            {demo_count} processed")
    print(f"  Onboarding → v2:      {onboarding_count} processed")
    print(f"  Errors:               {len(results['errors'])}")
    print(f"  Results:              outputs/pipeline_runs/{run_id}.json")
    print(f"{'='*60}")

    if results["errors"]:
        print("\n  Errors:")
        for err in results["errors"]:
            print(f"    - [{err['pipeline']}] {err['account_id']}: {err['error']}")

    return results


if __name__ == "__main__":
    clean = "--clean" in sys.argv
    run_pipeline(clean=clean)
