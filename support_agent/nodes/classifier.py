# support_agent/nodes/classifier.py

from typing import Any, AsyncGenerator
from pydantic import BaseModel, Field
from google.adk.events.event import Event
from google.adk.agents.context import Context
from support_agent.workflow import workflow
from support_agent.config import LLM_MODEL, RISK_THRESHOLD

# Pydantic schema for structured output from LLM review
class ClassificationOutput(BaseModel):
    risk_score: float = Field(..., description="Customer frustration and ticket severity risk score from 0.0 to 1.0.")
    reason: str = Field(..., description="Short explanation of why this risk score was assigned.")
    should_escalate: bool = Field(..., description="True if LLM strongly recommends immediate escalation.")

# Create the LlmAgent node using the DSL helper
classify_and_review = workflow.llm_node(
    name="classify_and_review",
    model=LLM_MODEL,
    instruction="""Analyze the customer support ticket details.
    Ticket details:
    Text (PII Redacted): {ticket_text}
    Category: {ticket_category}
    
    Assign a risk score from 0.0 (low/no risk) to 1.0 (extremely high risk).
    If risk score >= 0.7 or you detect severe frustration or account compromise, mark should_escalate as True.
    Provide a concise explanation of your decision in the reason field.""",
    output_schema=ClassificationOutput,
    output_key="classification"
)

# Human Loop function node
@workflow.node(name="human_loop_node")
async def human_loop_node(ctx: Context, node_input: Any) -> AsyncGenerator[Any, None]:
    """Evaluates risk score and triggers human approval if borderline."""
    classification = ctx.state.get("classification")
    if not classification:
        classification = {"risk_score": 0.5, "reason": "No LLM classification output available.", "should_escalate": False}

    risk_score = classification.get("risk_score", 0.5)
    should_escalate = classification.get("should_escalate", False)

    # 1. Automatic decision if risk score >= RISK_THRESHOLD (0.7)
    if risk_score >= RISK_THRESHOLD or should_escalate:
        notes = f"Auto-escalated via LLM review (risk score: {risk_score}, reason: {classification.get('reason')})."
        yield Event(
            output={"decision": "ESCALATED", "notes": notes},
            state={"decision": "ESCALATED", "notes": notes}
        )
        return

    # 2. Borderline ticket: Trigger RequestInput to pause for human approval
    interrupt_id = "human_approval"
    if not ctx.resume_inputs or interrupt_id not in ctx.resume_inputs:
        msg = f"Ticket review required. Category: {ctx.state.get('ticket_category')}. LLM Risk Score: {risk_score}. Reason: {classification.get('reason')}. Approve escalation? (yes/no)"
        # Yield RequestInput using the DSL helper
        yield workflow.input(
            interrupt_id=interrupt_id,
            message=msg,
            response_schema=str
        )
        return

    # 3. Resume execution with human decision
    human_response = ctx.resume_inputs[interrupt_id]
    if isinstance(human_response, dict):
        response_val = human_response.get("result", "").strip().lower()
    else:
        response_val = str(human_response).strip().lower()

    approved = response_val in ("yes", "y", "true", "approve", "escalate")
    decision = "ESCALATED" if approved else "RESOLVED_WITHOUT_ESCALATION"
    notes = f"Human reviewer decision: {decision.replace('_', ' ')}."

    yield Event(
        output={"decision": decision, "notes": notes},
        state={"decision": decision, "notes": notes}
    )
