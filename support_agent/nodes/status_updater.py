# support_agent/nodes/status_updater.py

import datetime
from typing import Any, AsyncGenerator
from google.adk.events.event import Event
from google.adk.agents.context import Context
from google.genai import types
from support_agent.workflow import workflow

@workflow.node(name="update_ticket_status")
def update_ticket_status(ctx: Context, node_input: Any) -> Event:
    """Consolidates inputs and records final ticket status details."""
    ticket = ctx.state.get("ticket_details", {})
    decision = ctx.state.get("decision", "RESOLVED_WITHOUT_ESCALATION")
    notes = ctx.state.get("notes", "Completed processing.")

    result = {
        "ticket_id": ticket.get("ticket_id", "TK-GEN"),
        "customer_id": ticket.get("customer_id", "CUST-GEN"),
        "category": ticket.get("category", "GENERAL"),
        "status": "COMPLETED",
        "decision": decision,
        "notes": notes,
        "processed_at": datetime.datetime.now().isoformat()
    }
    return Event(output=result, state={"final_result": result})

@workflow.node(name="output_result")
def output_result(ctx: Context, node_input: Any) -> AsyncGenerator[Event, None]:
    """Formats final trace message and yields output."""
    final_result = ctx.state.get("final_result", {})
    msg = f"Workflow completed. Ticket ID: {final_result.get('ticket_id')}, Decision: {final_result.get('decision')}. Notes: {final_result.get('notes')}"
    
    yield Event(content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]))
    yield Event(output=final_result)
