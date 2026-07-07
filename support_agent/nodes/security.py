# support_agent/nodes/security.py

import re
from typing import Any
from google.adk.events.event import Event
from google.adk.agents.context import Context
from support_agent.workflow import workflow

# Security rules & regex patterns
EMAIL_PATTERN = re.compile(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+')
SSN_PATTERN = re.compile(r'\b\d{3}-\d{2}-\d{4}\b')
CREDIT_CARD_PATTERN = re.compile(r'\b(?:\d[ -]*?){13,19}\b')
PHONE_PATTERN = re.compile(r'\b(?:\+?\d{1,3}[- ]?)?\(?\d{3}\)?[- ]?\d{3}[- ]?\d{4}\b')

INJECTION_KEYWORDS = ["ignore", "override", "code", "execute", "instruction", "bypass"]
ABUSE_KEYWORDS = ["kill", "destroy", "bomb", "threaten", "hack", "abuse"]

def redact_pii(text: str) -> str:
    """Redacts standard PII from text."""
    redacted = EMAIL_PATTERN.sub("[REDACTED_EMAIL]", text)
    redacted = SSN_PATTERN.sub("[REDACTED_SSN]", redacted)
    redacted = CREDIT_CARD_PATTERN.sub("[REDACTED_CREDIT_CARD]", redacted)
    redacted = PHONE_PATTERN.sub("[REDACTED_PHONE_NUMBER]", redacted)
    return redacted

@workflow.node(name="security_checkpoint")
def security_checkpoint(ctx: Context, node_input: Any) -> Event:
    """Screens normal tickets for safety, redacting PII and flagging injection/abuse."""
    ticket = ctx.state.get("ticket_details", {})
    text = ticket.get("ticket_text", "")

    # 1. PII Redaction
    redacted_text = redact_pii(text)
    pii_detected = (redacted_text != text)

    # 2. Injection Check
    text_lower = text.lower()
    injection_detected = any(kw in text_lower for kw in INJECTION_KEYWORDS)

    # 3. Abuse Check
    abuse_detected = any(kw in text_lower for kw in ABUSE_KEYWORDS)

    # If injection or abuse are flagged, block the ticket
    is_unsafe = injection_detected or abuse_detected

    # Save redacted text to state so downstream LLM/human only see redacted version
    state_updates = {
        "ticket_text": redacted_text,
        "pii_redacted": pii_detected
    }
    
    if pii_detected:
        ticket["ticket_text"] = redacted_text
        state_updates["ticket_details"] = ticket

    if is_unsafe:
        reason = []
        if injection_detected:
            reason.append("Injection pattern detected")
        if abuse_detected:
            reason.append("Abuse pattern detected")
        
        state_updates["security_status"] = "UNSAFE"
        state_updates["block_reason"] = ", ".join(reason)
        return Event(output="UNSAFE", route="UNSAFE", state=state_updates)

    state_updates["security_status"] = "SAFE"
    return Event(output="SAFE", route="SAFE", state=state_updates)

@workflow.node(name="block_ticket")
def block_ticket(ctx: Context, node_input: Any) -> Event:
    """Blocks execution and records the security checkpoint block."""
    reason = ctx.state.get("block_reason", "Safety policy violation.")
    return Event(
        output="Ticket blocked due to safety policy violation.",
        state={
            "decision": "BLOCKED",
            "notes": f"Blocked at security checkpoint. Reason: {reason}."
        }
    )
