# Clara Answers — Zero-Cost Automation Pipeline

> Demo Call → Retell Agent Draft → Onboarding Updates → Agent Revision

## Overview
An end-to-end automation pipeline that:
1. Takes **demo call transcripts** and generates a **Preliminary Retell Agent** (v1) — Account Memo + Agent Spec
2. Takes **onboarding call transcripts** and **updates** the agent configuration (v2) with changes + changelog
3. Runs on **5 accounts** with zero external API costs

## Architecture

```
data/demo/*.txt           ─── Pipeline A ──→  outputs/accounts/{id}/v1/
  (demo transcripts)          (extract.py)        ├── account_memo.json
                              (memo_generator.py)  └── agent_spec.json
                              (agent_spec_generator.py)

data/onboarding/*.txt     ─── Pipeline B ──→  outputs/accounts/{id}/v2/
  (onboarding transcripts)    (extract.py)        ├── account_memo.json
                              (onboarding_updater.py) ├── agent_spec.json
                                                  ├── changelog.md
                                                  └── changes.json
```

### Key Components
| Component | File | Purpose |
|---|---|---|
| Extraction Engine | `scripts/extract.py` | Rule-based transcript parser (regex, keywords, heuristics) |
| Memo Generator | `scripts/memo_generator.py` | Produces structured Account Memo JSON from extracted data |
| Agent Spec Generator | `scripts/agent_spec_generator.py` | Generates Retell-compatible agent config with system prompt |
| Onboarding Updater | `scripts/onboarding_updater.py` | Merges onboarding data into v1 to produce v2 + changelog |
| Batch Runner | `scripts/batch_runner.py` | Orchestrates end-to-end processing of all transcripts |
| Task Tracker | `scripts/task_tracker.py` | JSON-based task tracking (zero-cost Asana alternative) |
| Utilities | `scripts/utils.py` | Paths, logging, SQLite, diffing, changelog formatting |
| Dashboard | `dashboard/` | HTML/CSS/JS viewer for memos, specs, diffs, changelogs |
| n8n Workflow | `workflows/clara_pipeline.json` | Importable n8n workflow for orchestration |

## Quick Start

### Prerequisites
- Python 3.8+ (no `pip install` needed — standard library only)
- Docker (optional, for n8n)

### Run the Pipeline
```bash
# Process all 5 demo + 5 onboarding transcripts
python3 scripts/batch_runner.py

# Re-run clean (regenerate all outputs)
python3 scripts/batch_runner.py --clean
```

### View Dashboard
```bash
# Start local server
python3 -m http.server 8080

# Open http://localhost:8080/dashboard/
```

### Run n8n (Optional)
```bash
docker-compose up -d
# n8n available at http://localhost:5678
# Import workflows/clara_pipeline.json
```

## Sample Accounts

| # | Account | Industry | Location |
|---|---------|----------|----------|
| 1 | Ben's Electric Solutions | Electrical Contractor | Columbus, OH |
| 2 | FireShield Protection Services | Fire Protection | Nashville, TN |
| 3 | CoolBreeze HVAC Services | HVAC | Detroit, MI |
| 4 | SafeGuard Alarm Systems | Alarm/Security | Scottsdale, AZ |
| 5 | ProPlumb Services | Plumbing | Atlanta, GA |

## Zero-Cost Constraint

| Requirement | Solution | Cost |
|---|---|---|
| Transcript extraction | Rule-based (regex + keywords) — no LLM API | $0 |
| Automation orchestration | n8n self-hosted (Docker) | $0 |
| Storage | SQLite + JSON files | $0 |
| Task tracking | Local JSON tracker | $0 |
| Dashboard | Static HTML/CSS/JS | $0 |
| Retell Integration | Agent Spec JSON for manual import | $0 |

## Output Files

After running the pipeline, the `outputs/` directory contains:
```
outputs/
  accounts/
    bens-electric/
      v1/
        account_memo.json     # Structured account data from demo call
        agent_spec.json       # Retell agent configuration
      v2/
        account_memo.json     # Updated after onboarding
        agent_spec.json       # Updated agent configuration
        changelog.md          # Human-readable v1→v2 changes
        changes.json          # Machine-readable change list
    fireshield-protection/
      ...
  accounts_index.json         # Account directory for dashboard
  pipeline_runs/              # Run history and results
```

## Agent Spec Features

Each generated agent spec includes:
- **System Prompt** with full business hours + after-hours call flows
- **Emergency Protocol** with company-specific triggers
- **Transfer Logic** with configurable timeouts and retries
- **Fallback Handling** when transfers fail
- **Tool Placeholders** (transfer_call, end_call, create_ticket) — described internally but never mentioned to callers
- **Prompt Hygiene** — no mention of "function calls" or internal systems

## Versioning & Changelog

The pipeline tracks all changes between v1 (demo) and v2 (onboarding):
- Field-level diffs computed automatically
- Changelogs in both Markdown and JSON format
- Stored in SQLite database for querying
- Viewable in the dashboard diff viewer

## Design Decisions

1. **Rule-based extraction over LLMs**: Ensures zero cost and full reproducibility. The regex/keyword approach handles the structured nature of sales and onboarding call transcripts well.

2. **Onboarding preserves v1 company name**: The same company appears in both calls, and conversational transcript extraction often picks up wrong phrases as "company names" — so the v1 name is always preserved.

3. **Merge strategy**: Onboarding data overrides demo assumptions, but null/empty fields don't overwrite existing data. Services and emergency definitions merge (union), routing rules override.

4. **Idempotent pipeline**: The batch runner checks file modification times and skips accounts whose outputs are newer than source files (unless `--clean` is used).

## Project Structure

```
ZenTrade/
├── README.md                    # This file
├── docker-compose.yml           # n8n Docker config
├── requirements.txt             # No external deps needed
├── scripts/
│   ├── __init__.py
│   ├── utils.py                 # Core utilities
│   ├── extract.py               # Rule-based extraction engine
│   ├── memo_generator.py        # Pipeline A: transcript → memo
│   ├── agent_spec_generator.py  # Memo → Retell agent spec
│   ├── onboarding_updater.py    # Pipeline B: v1 + onboarding → v2
│   ├── batch_runner.py          # End-to-end batch processing
│   └── task_tracker.py          # JSON-based task tracking
├── data/
│   ├── demo/                    # 5 demo call transcripts
│   └── onboarding/              # 5 onboarding call transcripts
├── outputs/
│   └── accounts/                # Generated account outputs (v1/v2)
├── dashboard/
│   ├── index.html               # Dashboard UI
│   ├── style.css                # Dark theme styles
│   └── app.js                   # Dashboard logic
├── workflows/
│   └── clara_pipeline.json      # n8n workflow export
├── changelog/                   # Global changelog directory
├── db/                          # SQLite database
├── tracker/                     # Task tracker JSON
└── logs/                        # Pipeline execution logs
```

---

## Retell Setup & Agent Import

### Creating a Retell Account
1. Go to [https://www.retellai.com](https://www.retellai.com) and sign up for a free account.
2. Navigate to **Settings → API Keys** to find your API key (if available on free tier).

### Importing the Generated Agent Spec
Since Retell's free tier does not allow programmatic agent creation via API, use the manual import approach:

1. Run the pipeline to generate agent specs:
   ```bash
   python3 scripts/batch_runner.py --clean
   ```

2. Open the generated agent spec for any account:
   ```bash
   cat outputs/accounts/bens-electric/v2/agent_spec.json
   ```

3. In the Retell dashboard:
   - Click **Create Agent**
   - Set **Agent Name** to the `agent_name` field (e.g., "Clara - Bens Electric")
   - Set **Voice** to the voice specified in `voice_style`
   - Paste the `system_prompt` into the **System Prompt** field
   - Configure **Transfer Settings** based on `call_transfer_protocol`
   - Save the agent

4. Repeat for each account. The v2 spec contains the most complete configuration.

---

## n8n Setup Guide

### Prerequisites
- Docker and Docker Compose installed

### Steps
```bash
# 1. Start n8n
docker-compose up -d

# 2. Open n8n UI
open http://localhost:5678
# Login: admin / clara2025

# 3. Import the workflow
#    - Click "Workflows" → "Import from File"
#    - Select workflows/clara_pipeline.json

# 4. Run the workflow
#    - Click "Execute Workflow" to process all transcripts
```

### Environment Variables
| Variable | Default | Description |
|---|---|---|
| `N8N_BASIC_AUTH_USER` | `admin` | n8n login username |
| `N8N_BASIC_AUTH_PASSWORD` | `clara2025` | n8n login password |
| `N8N_PORT` | `5678` | n8n web UI port |
| `GENERIC_TIMEZONE` | `America/New_York` | Default timezone |

---

## How to Plug In Your Own Dataset

Replace the sample transcripts with your actual files:

```bash
# 1. Place demo call transcripts (one per account)
cp your_demo_transcript.txt data/demo/<account-name>_demo.txt

# 2. Place onboarding call transcripts
cp your_onboarding_transcript.txt data/onboarding/<account-name>_onboarding.txt

# 3. File naming convention:
#    Demo:       data/demo/<account-name>_demo.txt
#    Onboarding: data/onboarding/<account-name>_onboarding.txt
#    The <account-name> must match between demo and onboarding files.

# 4. Run the pipeline
python3 scripts/batch_runner.py --clean
```

If you have audio recordings instead of transcripts, use Whisper (free, local):
```bash
pip install openai-whisper
whisper recording.mp3 --output_format txt --output_dir data/demo/
```

---

## Known Limitations

1. **Rule-based extraction accuracy**: The regex/keyword approach works well for structured sales and onboarding transcripts but may miss nuanced or conversational phrasing. An LLM-based extraction would be more robust.

2. **Business hours parsing**: The extractor captures the first time range found in the transcript. If Saturday hours differ from weekday hours (e.g., "Mon-Fri 8-6, Sat 9-3"), only one range is captured.

3. **Address detection**: Relies on standard US address formats with recognized street types. Non-standard addresses or international formats may not be detected.

4. **No real-time Retell API integration**: Free tier doesn't support programmatic agent creation, so agent specs are output as JSON for manual import.

5. **Single-language support**: Currently English-only for transcript extraction.

---

## What I Would Improve with Production Access

1. **LLM-powered extraction**: Use GPT-4 or Claude for higher-accuracy structured data extraction, with validation against the rule-based output as a fallback.

2. **Retell API integration**: Programmatically create and update agents via the Retell API, eliminating the manual import step entirely.

3. **Webhook-driven pipeline**: Replace batch processing with real-time webhooks — trigger Pipeline A when a demo call ends, Pipeline B when onboarding form is submitted.

4. **Supabase or PostgreSQL storage**: Replace SQLite with a cloud database for multi-user access, real-time sync, and row-level security.

5. **Audio transcription**: Integrate Whisper API or Deepgram for automatic speech-to-text, accepting audio files directly.

6. **Asana integration**: Create real Asana tasks with due dates, assignees, and project boards instead of the local JSON tracker.

7. **Agent testing**: Add automated test calls against the generated Retell agent to validate prompt quality before deployment.

8. **CI/CD pipeline**: Auto-run the pipeline on git push, validate outputs, and deploy updated agents to Retell.

