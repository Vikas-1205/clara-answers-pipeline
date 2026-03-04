"""
Retell Agent Spec Generator.
Takes Account Memo JSON and generates a Retell-compatible agent configuration
with system prompt, voice settings, and call flow logic.
"""

import json
from datetime import datetime
from scripts.utils import write_json, OUTPUTS_DIR, logger


# ═══════════════════════════════════════════════════════════════════════════════
# PROMPT TEMPLATES
# ═══════════════════════════════════════════════════════════════════════════════

def build_system_prompt(memo: dict) -> str:
    """
    Generate the agent system prompt from Account Memo.
    Includes business hours + after-hours flows with proper call hygiene.
    """
    company = memo.get("company_name", "the company")
    bh = memo.get("business_hours", {})
    days = bh.get("days", "Monday through Friday")
    start = bh.get("start", "8:00 AM")
    end = bh.get("end", "5:00 PM")
    tz = bh.get("timezone", "Eastern")
    address = memo.get("office_address", "")
    services = memo.get("services_supported", [])
    emergencies = memo.get("emergency_definition", [])
    emergency_routing = memo.get("emergency_routing_rules", {})
    non_emergency_routing = memo.get("non_emergency_routing_rules", {})
    transfer_rules = memo.get("call_transfer_rules", {})
    integration_constraints = memo.get("integration_constraints", [])

    # Build services list
    services_text = ", ".join(services) if services else "general services"

    # Build emergency list
    emergency_text = ""
    if emergencies:
        emergency_items = "\n".join(f"  - {e}" for e in emergencies)
        emergency_text = f"""The following situations are considered EMERGENCIES:
{emergency_items}"""
    else:
        emergency_text = """An emergency is any situation involving immediate danger to life or property,
  such as fire, flooding, gas leak, electrical hazard, or system failure affecting safety."""

    # Build routing info
    who_to_call = emergency_routing.get("who_to_call", [])
    routing_text = ""
    if who_to_call:
        routing_text = "For emergencies, route the call to: " + ", ".join(who_to_call) + "."
    else:
        routing_text = "For emergencies, attempt to transfer the call to the on-call personnel."

    fallback_text = emergency_routing.get("fallback", "")
    if not fallback_text:
        fallback_text = "If the transfer fails, apologize, assure the caller someone will call back within 15 minutes, and collect their name, number, and a brief description of the emergency."

    # Transfer rules
    timeout = transfer_rules.get("timeout_seconds", 30)
    retries = transfer_rules.get("retries", 2)
    failure_msg = transfer_rules.get("failure_message", "")

    # Integration constraints
    constraints_text = ""
    if integration_constraints:
        constraints_items = "\n".join(f"  - {c}" for c in integration_constraints)
        constraints_text = f"""
## Integration Constraints
{constraints_items}
"""

    prompt = f"""You are Clara, an AI-powered answering agent for {company}. You handle inbound calls professionally and efficiently.

## Company Information
- Company: {company}
- Business Hours: {days}, {start} to {end} ({tz} Time)
{f'- Address: {address}' if address else ''}
- Services: {services_text}

## CALL FLOW — DURING BUSINESS HOURS

1. **Greeting**: "Thank you for calling {company}. This is Clara, how may I help you today?"

2. **Determine Purpose**: Listen to the caller's request. Identify whether it is:
   - A service request
   - An emergency
   - A general inquiry
   - A request to speak with someone specific

3. **Collect Caller Information**: Ask for:
   - Caller's name
   - Callback phone number
   Do NOT ask unnecessary questions. Only collect what is needed to route the call.

4. **Route or Transfer**:
   - For service requests: Collect brief details and transfer to the office.
   - For emergencies: Follow the Emergency Protocol below.
   - For general inquiries: Answer if possible, otherwise transfer to the office.
   - For specific person requests: Attempt transfer.

5. **Transfer Protocol**:
   - Attempt the transfer.
   - Wait up to {timeout} seconds for the transfer to connect.
   - If the transfer fails after {retries} attempts: {failure_msg if failure_msg else 'apologize and let the caller know their message will be passed along and someone will call them back shortly.'}

6. **Wrap Up**:
   - "Is there anything else I can help you with today?"
   - If no: "Thank you for calling {company}. Have a great day!"

## CALL FLOW — AFTER HOURS

1. **Greeting**: "Thank you for calling {company}. Our office is currently closed. Our business hours are {days}, {start} to {end} {tz} Time. I'm Clara, an AI assistant — I can help you."

2. **Determine Purpose**: Ask: "Is this an emergency, or would you like to leave a message for our team?"

3. **Emergency Check**:
{emergency_text}

4. **IF EMERGENCY**:
   - Immediately collect:
     - Caller's name
     - Callback phone number
     - Location/address of the emergency
   - Do NOT ask additional questions beyond what is needed for dispatch.
   - {routing_text}
   - If transfer succeeds: "I've connected you with our emergency team. Thank you for calling."
   - If transfer fails: "{fallback_text}"

5. **IF NOT EMERGENCY**:
   - Collect:
     - Caller's name
     - Callback phone number
     - Brief description of their need
   - Confirm: "I've noted your information. Someone from our team will follow up with you during business hours, {days}, {start} to {end}."

6. **Wrap Up**:
   - "Is there anything else I can help you with?"
   - If no: "Thank you for calling {company}. Have a good evening!"

## CRITICAL RULES
- Be professional, calm, and efficient at all times.
- NEVER mention internal systems, tools, or technical processes to the caller.
- NEVER tell the caller you are making a "function call" or using any system.
- Keep calls concise — do not ask more questions than necessary.
- If the caller is distressed (emergency), prioritize speed and empathy.
- Always confirm the information you've collected before ending the call.
{constraints_text}"""

    return prompt.strip()


def generate_agent_spec(memo: dict) -> dict:
    """
    Generate a Retell Agent Spec JSON from Account Memo.

    Returns a dict matching the Retell API agent configuration format.
    """
    account_id = memo.get("account_id", "unknown")
    company = memo.get("company_name", "Unknown Company")
    version = memo.get("version", "v1")
    bh = memo.get("business_hours", {})

    system_prompt = build_system_prompt(memo)

    spec = {
        "agent_name": f"Clara - {company}",
        "voice_id": "eleven_labs_rachel",
        "voice_style": {
            "provider": "elevenlabs",
            "voice": "Rachel",
            "pitch": "normal",
            "speed": 1.0,
            "style": "professional, warm, calm"
        },
        "language": "en-US",
        "system_prompt": system_prompt,
        "key_variables": {
            "company_name": company,
            "timezone": bh.get("timezone", "Eastern"),
            "business_hours_start": bh.get("start"),
            "business_hours_end": bh.get("end"),
            "business_days": bh.get("days"),
            "office_address": memo.get("office_address"),
            "emergency_contacts": memo.get("emergency_routing_rules", {}).get("who_to_call", []),
            "services": memo.get("services_supported", [])
        },
        "tool_invocation_placeholders": {
            "transfer_call": {
                "description": "Transfer the call to the specified number",
                "parameters": ["destination_number"],
                "note": "This tool is invoked silently — never mention it to the caller"
            },
            "end_call": {
                "description": "End the current call",
                "parameters": [],
                "note": "Used after caller confirms they have no more questions"
            },
            "create_ticket": {
                "description": "Create a service ticket with collected information",
                "parameters": ["caller_name", "phone", "description", "priority"],
                "note": "Never mention 'creating a ticket' to the caller"
            }
        },
        "call_transfer_protocol": {
            "method": "warm_transfer",
            "timeout_seconds": memo.get("call_transfer_rules", {}).get("timeout_seconds", 30),
            "max_retries": memo.get("call_transfer_rules", {}).get("retries", 2),
            "failure_action": "collect_message_and_assure_callback"
        },
        "fallback_protocol": {
            "transfer_failure": memo.get("call_transfer_rules", {}).get("failure_message",
                "Apologize, collect caller information, assure callback within 15 minutes"),
            "system_error": "Apologize, provide main office number, suggest calling back",
            "caller_unresponsive": "Ask if they are still there, wait 10 seconds, end call politely"
        },
        "version": version,
        "account_id": account_id,
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "source": "clara-answers-pipeline",
            "based_on": f"{version} account memo"
        }
    }

    return spec


def save_agent_spec(spec: dict, version: str = "v1") -> str:
    """
    Save agent spec to JSON file.

    Returns path to saved file.
    """
    account_id = spec["account_id"]
    output_dir = OUTPUTS_DIR / account_id / version
    output_path = output_dir / "agent_spec.json"

    write_json(spec, output_path)
    logger.info(f"Agent spec saved: {account_id} ({version}) -> {output_path}")
    return str(output_path)


def process_memo_to_spec(memo: dict) -> dict:
    """
    Take an Account Memo and produce + save the Agent Spec.

    Args:
        memo: Account Memo dict

    Returns:
        Generated Agent Spec dict
    """
    version = memo.get("version", "v1")
    spec = generate_agent_spec(memo)
    save_agent_spec(spec, version)
    return spec


if __name__ == "__main__":
    import sys
    from scripts.utils import read_json

    if len(sys.argv) > 1:
        memo_path = sys.argv[1]
        memo = read_json(memo_path)
        spec = process_memo_to_spec(memo)
        print(json.dumps(spec, indent=2))
    else:
        print("Usage: python -m scripts.agent_spec_generator <account_memo.json>")
