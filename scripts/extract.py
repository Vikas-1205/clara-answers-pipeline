"""
Core extraction engine for Clara Answers Pipeline.
Rule-based transcript parser using regex patterns, keyword matching,
and context-aware heuristics. Zero-cost — no LLM API calls.
"""

import re
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# KEYWORD DICTIONARIES
# ═══════════════════════════════════════════════════════════════════════════════

SERVICE_KEYWORDS = {
    "fire protection": ["fire protection", "fire suppression", "fire system"],
    "sprinkler systems": ["sprinkler", "sprinklers", "sprinkler system", "wet system", "dry system"],
    "fire alarm": ["fire alarm", "alarm system", "alarm monitoring", "alarm panel"],
    "fire extinguisher": ["fire extinguisher", "extinguisher", "extinguisher service",
                          "extinguisher inspection"],
    "electrical": ["electrical", "electrician", "wiring", "panel", "circuit",
                   "generator", "lighting"],
    "HVAC": ["hvac", "heating", "ventilation", "air conditioning", "cooling",
             "furnace", "heat pump", "ductwork"],
    "plumbing": ["plumbing", "plumber", "pipe", "drain", "backflow",
                 "water heater", "sewer"],
    "security": ["security", "access control", "cctv", "surveillance",
                 "intrusion detection", "burglar alarm"],
    "inspection": ["inspection", "inspect", "annual inspection", "code compliance",
                   "fire inspection"],
    "maintenance": ["maintenance", "preventive maintenance", "pm", "service agreement",
                    "maintenance contract"],
    "monitoring": ["monitoring", "central station", "monitoring service"],
    "backflow testing": ["backflow", "backflow testing", "backflow prevention",
                         "backflow certification"],
    "hood cleaning": ["hood cleaning", "kitchen hood", "exhaust cleaning"],
    "emergency lighting": ["emergency lighting", "exit signs", "egress lighting"],
}

EMERGENCY_KEYWORDS = [
    "emergency", "urgent", "critical", "life safety", "fire",
    "leak", "flood", "gas leak", "smoke", "alarm going off",
    "no heat", "no power", "electrical fire", "sprinkler leak",
    "sprinkler head", "pipe burst", "main break", "water flowing",
    "fire alarm triggered", "carbon monoxide", "co alarm",
    "panel trouble", "system down", "24/7", "after hours emergency",
    "immediate", "right away", "asap"
]

INTEGRATION_KEYWORDS = {
    "ServiceTrade": ["servicetrade", "service trade"],
    "ServiceTitan": ["servicetitan", "service titan"],
    "Salesforce": ["salesforce"],
    "HubSpot": ["hubspot"],
    "QuickBooks": ["quickbooks"],
    "FieldEdge": ["fieldedge", "field edge"],
}

TIMEZONE_PATTERNS = {
    "Eastern": ["eastern", "est", "edt", "et", "eastern time", "new york time"],
    "Central": ["central", "cst", "cdt", "ct", "central time", "chicago time"],
    "Mountain": ["mountain", "mst", "mdt", "mt", "mountain time", "denver time"],
    "Pacific": ["pacific", "pst", "pdt", "pt", "pacific time", "la time"],
}

# ═══════════════════════════════════════════════════════════════════════════════
# EXTRACTION FUNCTIONS
# ═══════════════════════════════════════════════════════════════════════════════

def extract_company_name(text: str) -> Optional[str]:
    """Extract company name from transcript."""
    # Pattern 1: "company is X" / "company name is X" / "we are X"
    patterns = [
        r"(?:company|business|organization)\s+(?:is|name is|called)\s+([A-Z][A-Za-z\s&'.,]+?)(?:\.|,|\n|and we)",
        r"(?:we(?:'re| are))\s+([A-Z][A-Za-z\s&'.,]+?)(?:\.|,|\n|and we| here)",
        r"(?:this is|I'm (?:with|from|at))\s+([A-Z][A-Za-z\s&'.,]+?)(?:\.|,|\n| and| here)",
        r"(?:welcome to|thank you for (?:calling|choosing))\s+([A-Z][A-Za-z\s&'.,]+?)(?:\.|,|\n)",
        r"(?:at|for|with)\s+([A-Z][A-Za-z\s&']+?(?:Electric(?:al)?|Protection|HVAC|Plumbing|Services?|Solutions?|Alarm|Fire|Security|Mechanical))",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = match.group(1).strip().rstrip(".,")
            # Clean up trailing common words
            name = re.sub(r'\s+(and|or|but|here|today|we)\s*$', '', name, flags=re.IGNORECASE)
            if len(name) > 2 and len(name) < 100:
                return name
    return None


def extract_business_hours(text: str) -> dict:
    """Extract business hours from transcript text."""
    result = {"days": None, "start": None, "end": None, "timezone": None}

    # Time range patterns: "8 AM to 5 PM", "8:00am-5:00pm", etc.
    time_patterns = [
        r'(\d{1,2}(?::\d{2})?\s*(?:AM|PM|am|pm|a\.m\.|p\.m\.))\s*(?:to|through|until|-|–)\s*(\d{1,2}(?::\d{2})?\s*(?:AM|PM|am|pm|a\.m\.|p\.m\.))',
        r'(?:from|between)\s+(\d{1,2}(?::\d{2})?\s*(?:AM|PM|am|pm)?)\s*(?:to|through|until|-|–)\s*(\d{1,2}(?::\d{2})?\s*(?:AM|PM|am|pm))',
        r'(?:open|hours|office)\s+.*?(\d{1,2}(?::\d{2})?\s*(?:AM|PM|am|pm))\s*(?:to|-|–|through)\s*(\d{1,2}(?::\d{2})?\s*(?:AM|PM|am|pm))',
    ]

    for pattern in time_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            result["start"] = normalize_time(match.group(1))
            result["end"] = normalize_time(match.group(2))
            break

    # Day patterns
    day_patterns = [
        r'(Monday\s*(?:through|to|-)?\s*Friday)',
        r'(Mon(?:day)?\s*(?:through|to|-)?\s*Fri(?:day)?)',
        r'(Monday\s*(?:through|to|-)?\s*Saturday)',
        r'(seven days|7 days)',
        r'(weekdays)',
    ]
    for pattern in day_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            day_text = match.group(1).strip()
            if re.search(r'seven|7 days', day_text, re.IGNORECASE):
                result["days"] = "Monday - Sunday"
            elif re.search(r'weekdays', day_text, re.IGNORECASE):
                result["days"] = "Monday - Friday"
            else:
                result["days"] = day_text
            break

    # Timezone
    text_lower = text.lower()
    for tz_name, tz_keywords in TIMEZONE_PATTERNS.items():
        for kw in tz_keywords:
            if kw in text_lower:
                result["timezone"] = tz_name
                break
        if result["timezone"]:
            break

    return result


def normalize_time(time_str: str) -> str:
    """Normalize time string to consistent format like '8:00 AM'."""
    time_str = time_str.strip()
    # Remove periods from a.m./p.m.
    time_str = time_str.replace("a.m.", "AM").replace("p.m.", "PM")
    time_str = time_str.replace("am", "AM").replace("pm", "PM")

    # Add :00 if no minutes
    match = re.match(r'(\d{1,2})\s*(AM|PM)', time_str)
    if match:
        return f"{match.group(1)}:00 {match.group(2)}"

    match = re.match(r'(\d{1,2}):(\d{2})\s*(AM|PM)', time_str)
    if match:
        return f"{match.group(1)}:{match.group(2)} {match.group(3)}"

    return time_str


def extract_address(text: str) -> Optional[str]:
    """Extract office address from transcript."""
    # Common address patterns — broad set of street types
    street_types = (
        r"(?:Street|St|Avenue|Ave|Boulevard|Blvd|Road|Rd|Drive|Dr|Lane|Ln|Way|"
        r"Court|Ct|Place|Pl|Circle|Cir|Pike|Highway|Hwy|Parkway|Pkwy|"
        r"Trail|Tr|Terrace|Crossing|Commons|Path|Walk)"
    )
    patterns = [
        # "at 1247 Industrial Parkway, Columbus, OH 43228"
        rf'(?:address|located|office)\s+(?:is\s+)?(?:at\s+)?(\d+\s+[A-Za-z\s]+{street_types}[.,]?\s*(?:(?:Suite|Ste|Unit|#)\s*\d+[.,]?\s*)?(?:[A-Za-z\s]+,\s*[A-Z]{{2}}\s+\d{{5}}))',
        # "1247 Industrial Parkway, Columbus, OH 43228"
        rf'(\d+\s+[A-Za-z\s]+{street_types}[.,]?\s*(?:(?:Suite|Ste|Unit|#)\s*\d+[.,]?\s*)?[A-Za-z\s]+,\s*[A-Z]{{2}}\s+\d{{5}})',
        # Without zip: "1247 Industrial Parkway, Suite 200, Columbus"
        rf'(\d+\s+[A-Za-z\s]+{street_types}[.,]?\s*(?:(?:Suite|Ste|Unit|#)\s*\d+)?)',
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            addr = match.group(1).strip().rstrip(".,")
            if len(addr) > 10:
                return addr
    return None


def extract_phone_numbers(text: str) -> list:
    """Extract phone numbers from transcript."""
    patterns = [
        r'(\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4})',
        r'(\d{3}[-.\s]\d{3}[-.\s]\d{4})',
    ]
    phones = set()
    for pattern in patterns:
        for match in re.finditer(pattern, text):
            phone = match.group(1).strip()
            phones.add(phone)
    return list(phones)


def extract_services(text: str) -> list:
    """Extract services supported from transcript using keyword matching."""
    text_lower = text.lower()
    found_services = []
    for service_name, keywords in SERVICE_KEYWORDS.items():
        for keyword in keywords:
            if keyword in text_lower:
                found_services.append(service_name)
                break
    return list(set(found_services))


def extract_emergency_definitions(text: str) -> list:
    """Extract what constitutes an emergency for this company.
    Returns ONLY clean, short labels — never full transcript sentences."""
    text_lower = text.lower()
    emergencies = []

    # Scan entire text for specific emergency type patterns
    specific_patterns = [
        (r'sprinkler\s+(?:leak|burst|broken|head|flowing)', "Sprinkler leak/burst"),
        (r'fire\s+alarm\s+(?:triggered|going off|activation|won\'?t reset)', "Fire alarm triggered"),
        (r'fire\s+alarm\s+(?:system\s+)?(?:failure|offline|down)', "Fire alarm system failure"),
        (r'gas\s+(?:leak|smell|line\s+damage)', "Gas leak/gas smell"),
        (r'no\s+heat', "No heat"),
        (r'no\s+power|power\s+(?:out|outage|failure)', "Power outage"),
        (r'water\s+(?:flowing|leak|flood|main|heater\s+(?:fail|leak|flood))', "Water leak/flooding"),
        (r'pipe\s+(?:burst|frozen)', "Pipe burst/frozen pipes"),
        (r'electrical\s+fire', "Electrical fire"),
        (r'(?:sparking|sparks?\s+from)\s+(?:outlet|panel|wire)', "Sparking outlet/panel"),
        (r'carbon\s+monoxide|co\s+alarm', "Carbon monoxide alarm"),
        (r'smoke\s+(?:smell|detected|from)', "Smoke detected"),
        (r'burning\s+smell', "Burning smell from equipment"),
        (r'panel\s+(?:trouble|down|offline|fault)', "Panel trouble/offline"),
        (r'system\s+(?:down|failure|offline)', "System down/failure"),
        (r'generator\s+fail', "Generator failure"),
        (r'sewer\s+(?:backup|overflow)', "Sewer backup/overflow"),
        (r'ev\s+charger\s+(?:malfunction|overheat)', "EV charger malfunction/overheating"),
        (r'exposed\s+(?:or\s+damaged\s+)?(?:live\s+)?wir(?:ing|e)', "Exposed/damaged wiring"),
        (r'intrusion\s+alarm', "Intrusion alarm"),
        (r'suppression\s+(?:system\s+)?discharge', "Suppression system discharge"),
        (r'monitoring\s+signal\s+loss', "Monitoring signal loss"),
        (r'(?:building\s+)?evacuation', "Building evacuation required"),
        (r'boiler\s+fail', "Boiler failure"),
        (r'furnace\s+fail', "Furnace failure"),
        (r'(?:ac|a\/c)\s+fail', "AC failure"),
        (r'tamper\s+alarm', "Tamper alarm"),
        (r'post[- ]fire\s+inspection', "Post-fire inspection"),
    ]

    for pattern, label in specific_patterns:
        if re.search(pattern, text_lower):
            emergencies.append(label)

    return sorted(set(emergencies)) if emergencies else []


def extract_routing_rules(text: str) -> dict:
    """Extract emergency and non-emergency routing rules."""
    emergency_routing = {
        "who_to_call": [],
        "order": [],
        "fallback": None
    }
    non_emergency_routing = {
        "during_hours": None,
        "after_hours": None
    }

    sentences = re.split(r'[.!?]', text)
    text_lower = text.lower()

    for sentence in sentences:
        s_lower = sentence.lower().strip()

        # Emergency routing
        if "emergency" in s_lower and any(w in s_lower for w in ["call", "transfer", "route", "dispatch", "notify", "phone tree", "on-call"]):
            clean = sentence.strip()
            if len(clean) > 10:
                # Try to extract who to call
                call_patterns = [
                    r'(?:call|transfer to|route to|contact|notify)\s+(?:the\s+)?([A-Za-z\s]+?)(?:\s+at|\s+on|\s*,|\s*$)',
                    r'(?:on[- ]call)\s+(?:technician|tech|person|manager|supervisor)',
                    r'phone\s+tree',
                    r'dispatch',
                ]
                for pattern in call_patterns:
                    match = re.search(pattern, s_lower)
                    if match:
                        if match.groups():
                            emergency_routing["who_to_call"].append(match.group(1).strip())
                        else:
                            emergency_routing["who_to_call"].append(match.group(0).strip())

        # Transfer failure / fallback
        if any(w in s_lower for w in ["fail", "doesn't answer", "can't reach", "no answer", "voicemail", "fallback"]):
            clean = sentence.strip()
            if len(clean) > 10:
                emergency_routing["fallback"] = clean[:300]

        # Non-emergency routing
        if "non-emergency" in s_lower or "non emergency" in s_lower or ("not" in s_lower and "emergency" in s_lower):
            if any(w in s_lower for w in ["after hours", "after-hours"]):
                non_emergency_routing["after_hours"] = sentence.strip()[:300]
            else:
                non_emergency_routing["during_hours"] = sentence.strip()[:300]

    # Look for phone tree mentions
    if "phone tree" in text_lower:
        if "phone tree" not in str(emergency_routing["who_to_call"]):
            emergency_routing["who_to_call"].append("phone tree")

    # Look for on-call mentions
    if "on-call" in text_lower or "on call" in text_lower:
        if "on-call" not in str(emergency_routing["who_to_call"]):
            emergency_routing["who_to_call"].append("on-call technician")

    return {
        "emergency": emergency_routing,
        "non_emergency": non_emergency_routing
    }


def extract_call_transfer_rules(text: str) -> dict:
    """Extract call transfer timeout, retry, and failure rules."""
    rules = {
        "timeout_seconds": None,
        "retries": None,
        "failure_message": None
    }

    text_lower = text.lower()

    # Timeout patterns
    timeout_patterns = [
        r'(\d+)\s*(?:second|sec)s?\s*(?:timeout|ring|wait)',
        r'(?:timeout|ring|wait)\s*(?:for|of|is)?\s*(\d+)\s*(?:second|sec)s?',
        r'(?:try|attempt)\s*(?:for)?\s*(\d+)\s*(?:second|sec)',
        r'(\d+)\s*(?:second|sec)s?\s*(?:before|then)',
    ]
    for pattern in timeout_patterns:
        match = re.search(pattern, text_lower)
        if match:
            rules["timeout_seconds"] = int(match.group(1))
            break

    # Retry patterns
    retry_patterns = [
        r'(?:try|attempt|retry)\s*(?:up to|max|maximum)?\s*(\d+)\s*(?:time|attempt)',
        r'(\d+)\s*(?:retries|attempts|tries)',
    ]
    for pattern in retry_patterns:
        match = re.search(pattern, text_lower)
        if match:
            rules["retries"] = int(match.group(1))
            break

    # Failure message
    fail_patterns = [
        r'(?:if\s+(?:transfer|call)\s+fails?|(?:can\'t|cannot)\s+(?:reach|transfer|connect))[,:]?\s*(.{20,200}?)(?:\.|$)',
        r'(?:unable to (?:reach|transfer|connect))[,:]?\s*(.{20,200}?)(?:\.|$)',
    ]
    for pattern in fail_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            rules["failure_message"] = match.group(1).strip()
            break

    return rules


def extract_integration_constraints(text: str) -> list:
    """Extract integration constraints (e.g., 'never create sprinkler jobs in ServiceTrade')."""
    constraints = []
    text_lower = text.lower()
    sentences = re.split(r'[.!?]', text)

    for sentence in sentences:
        s_lower = sentence.lower().strip()
        # Check for integration platform mentions
        for platform, keywords in INTEGRATION_KEYWORDS.items():
            for kw in keywords:
                if kw in s_lower:
                    # Check for constraint language
                    if any(w in s_lower for w in ["never", "don't", "do not", "shouldn't",
                                                   "avoid", "make sure", "always", "must",
                                                   "constraint", "rule", "important"]):
                        constraints.append(sentence.strip())
                        break

    # Also look for general "never do X" patterns
    never_patterns = [
        r'never\s+(.{10,200}?)(?:\.|$)',
        r'(?:do not|don\'t)\s+(.{10,200}?)(?:\.|$)',
    ]
    for pattern in never_patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            constraint = match.group(0).strip()
            if any(kw in constraint.lower() for kw in ["job", "ticket", "create", "system", "integration"]):
                if constraint not in constraints:
                    constraints.append(constraint)

    return constraints


def extract_flow_summary(text: str, flow_type: str = "office_hours") -> Optional[str]:
    """Extract a summary of call flow for office hours or after hours."""
    text_lower = text.lower()
    sentences = re.split(r'[.!?]', text)
    relevant_sentences = []

    if flow_type == "after_hours":
        context_keywords = ["after hours", "after-hours", "evening", "weekend",
                           "night", "outside business hours", "closed"]
    else:
        context_keywords = ["business hours", "office hours", "during hours",
                           "during the day", "when we're open", "normal hours"]

    # Find sections that discuss the relevant flow
    in_context = False
    for sentence in sentences:
        s_lower = sentence.lower().strip()
        if any(kw in s_lower for kw in context_keywords):
            in_context = True
        if in_context and len(sentence.strip()) > 10:
            relevant_sentences.append(sentence.strip())
            if len(relevant_sentences) >= 5:
                break
        if in_context and len(relevant_sentences) > 0 and not any(kw in s_lower for kw in
            context_keywords + ["call", "transfer", "route", "emergency", "collect",
                               "greeting", "message", "voicemail", "dispatch"]):
            in_context = False

    if relevant_sentences:
        return ". ".join(relevant_sentences[:5]) + "."
    return None


def identify_unknowns(memo: dict) -> list:
    """Identify fields that are missing or incomplete."""
    unknowns = []

    if not memo.get("business_hours", {}).get("days"):
        unknowns.append("Business hours - days of operation not specified")
    if not memo.get("business_hours", {}).get("start"):
        unknowns.append("Business hours - start time not specified")
    if not memo.get("business_hours", {}).get("end"):
        unknowns.append("Business hours - end time not specified")
    if not memo.get("business_hours", {}).get("timezone"):
        unknowns.append("Business hours - timezone not specified")
    if not memo.get("office_address"):
        unknowns.append("Office address not provided")
    if not memo.get("services_supported"):
        unknowns.append("Services list not identified")
    if not memo.get("emergency_definition"):
        unknowns.append("Emergency definition not clearly stated")
    if not memo.get("emergency_routing_rules", {}).get("who_to_call"):
        unknowns.append("Emergency routing contacts not specified")
    if not memo.get("call_transfer_rules", {}).get("timeout_seconds"):
        unknowns.append("Call transfer timeout not specified")
    if not memo.get("after_hours_flow_summary"):
        unknowns.append("After-hours call flow not described")
    if not memo.get("office_hours_flow_summary"):
        unknowns.append("Office hours call flow not described")

    return unknowns


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN EXTRACTION FUNCTION
# ═══════════════════════════════════════════════════════════════════════════════

def extract_from_transcript(text: str, transcript_type: str = "demo") -> dict:
    """
    Main extraction function. Extracts all structured data from a transcript.

    Args:
        text: Transcript text content
        transcript_type: "demo" or "onboarding"

    Returns:
        dict with all extracted fields
    """
    company_name = extract_company_name(text)
    business_hours = extract_business_hours(text)
    address = extract_address(text)
    phones = extract_phone_numbers(text)
    services = extract_services(text)
    emergencies = extract_emergency_definitions(text)
    routing = extract_routing_rules(text)
    transfer_rules = extract_call_transfer_rules(text)
    integration_constraints = extract_integration_constraints(text)
    office_flow = extract_flow_summary(text, "office_hours")
    after_hours_flow = extract_flow_summary(text, "after_hours")

    extracted = {
        "company_name": company_name,
        "business_hours": business_hours,
        "office_address": address,
        "phone_numbers": phones,
        "services_supported": services,
        "emergency_definition": emergencies,
        "emergency_routing_rules": routing["emergency"],
        "non_emergency_routing_rules": routing["non_emergency"],
        "call_transfer_rules": transfer_rules,
        "integration_constraints": integration_constraints,
        "after_hours_flow_summary": after_hours_flow,
        "office_hours_flow_summary": office_flow,
        "transcript_type": transcript_type,
    }

    return extracted


if __name__ == "__main__":
    # Quick test
    sample = """
    Hi, I'm Ben from Ben's Electric Solutions. We're an electrical contractor
    based in Columbus, Ohio. Our office is at 450 Main Street, Columbus, OH 43215.
    We operate Monday through Friday, 7 AM to 5 PM Eastern time.

    We handle residential and commercial electrical work. Our services include
    electrical panel upgrades, generator installation, lighting, and wiring.

    For emergencies like electrical fires or no power situations, we have an
    on-call technician available 24/7. If it's an emergency after hours, we want
    the call transferred to our on-call tech.

    If the transfer fails after 30 seconds, apologize and let them know we'll
    call back within 15 minutes.
    """
    result = extract_from_transcript(sample, "demo")
    import json
    print(json.dumps(result, indent=2))
