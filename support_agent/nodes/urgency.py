# support_agent/nodes/urgency.py

from typing import Any
from google.adk.events.event import Event
from google.adk.agents.context import Context
from support_agent.workflow import workflow
from support_agent.config import URGENCY_KEYWORDS, CRITICAL_CATEGORIES

@workflow.node(name="detect_urgency")
def detect_urgency(ctx: Context, node_input: Any) -> Event:
    """Evaluates ticket details for immediate critical triggers."""
    ticket = ctx.state.get("ticket_details", {})
    text = ticket.get("ticket_text", "").lower()
    category = ticket.get("category", "").upper()

    # Rule 1: Scan for outage, hack, data loss keywords
    has_keyword = any(kw in text for kw in URGENCY_KEYWORDS)
    # Rule 2: Check if category falls under critical list
    is_critical_category = category in CRITICAL_CATEGORIES

    if has_keyword or is_critical_category:
        return Event(output="CRITICAL", route="CRITICAL", state={"urgency": "CRITICAL"})
    
    return Event(output="NORMAL", route="NORMAL", state={"urgency": "NORMAL"})

@workflow.node(name="escalate_immediately")
def escalate_immediately(ctx: Context, node_input: Any) -> Event:
    """Escalates ticket to Tier-2, bypassing all subsequent screening."""
    return Event(
        output="Escalated immediately (critical category or keyword).",
        state={
            "decision": "ESCALATED",
            "notes": "Escalated automatically at urgency detection stage."
        }
    )
