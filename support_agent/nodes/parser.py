# support_agent/nodes/parser.py

import json
import datetime
from typing import Any
from google.adk.events.event import Event
from support_agent.workflow import workflow

@workflow.node(name="parse_ticket_data")
def parse_ticket_data(node_input: Any) -> Event:
    """Parses incoming ticket event and loads data into workflow state."""
    ticket_data = {}
    
    if isinstance(node_input, dict):
        ticket_data = node_input.get("data", {})
    elif isinstance(node_input, str):
        try:
            ticket_data = json.loads(node_input).get("data", {})
        except Exception:
            ticket_data = {"ticket_text": node_input}
    else:
        text_content = ""
        if hasattr(node_input, "parts"):
            text_content = "".join(p.text for p in node_input.parts if p.text)
        else:
            text_content = str(node_input)
        try:
            ticket_data = json.loads(text_content).get("data", {})
        except Exception:
            ticket_data = {"ticket_text": text_content}

    # Set default values if keys are missing
    ticket_data.setdefault("ticket_id", "TK-GEN")
    ticket_data.setdefault("customer_id", "CUST-GEN")
    ticket_data.setdefault("ticket_text", "No message provided.")
    ticket_data.setdefault("category", "GENERAL")
    ticket_data.setdefault("timestamp", datetime.datetime.now().isoformat())

    return Event(
        output=ticket_data,
        state={
            "ticket_details": ticket_data,
            "ticket_text": ticket_data["ticket_text"],
            "ticket_category": ticket_data["category"]
        }
    )
