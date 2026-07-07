# backend/app.py

import os
import json
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

# Load env variables (contains GEMINI_API_KEY)
load_dotenv()

from google.adk.apps import App
from google.adk.runners import InMemoryRunner
from google.genai import types
from google.adk.workflow.utils._workflow_hitl_utils import (
    REQUEST_INPUT_FUNCTION_CALL_NAME,
    get_request_input_interrupt_ids,
)

from support_agent.workflow import root_agent
from backend.models import SubmitRequest, ApproveRequest

# Initialize ADK App and Runner
adk_app = App(name="support_escalation_workflow", root_agent=root_agent)
runner = InMemoryRunner(app=adk_app)

# Initialize FastAPI
app = FastAPI(
    title="Support Ticket Escalation Backend API",
    description="Exposes routes to submit tickets, poll workflow state, and submit human decisions.",
    version="2.0.0"
)

# Enable CORS for Streamlit frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory database to store workflow runtime state for polling
# Keys: session_id, Values: dict containing status, steps, interrupt, final_output
WORKFLOW_DB: Dict[str, Dict[str, Any]] = {}

def process_workflow_events(session_id: str, events: List[Any], session_state: Dict[str, Any]) -> Dict[str, Any]:
    """Helper to parse a list of events and extract status, trace steps, and interrupts."""
    steps = []
    interrupt = None
    final_output = None

    for ev in events:
        # 1. Parse trace steps for UI display
        if ev.content and ev.content.parts:
            for part in ev.content.parts:
                if part.text:
                    steps.append(part.text)

        # 2. Check if the event contains a human approval RequestInput
        interrupt_ids = get_request_input_interrupt_ids(ev)
        if interrupt_ids:
            args = ev.content.parts[0].function_call.args or {}
            interrupt = {
                "interrupt_id": interrupt_ids[0],
                "message": args.get("message", "Human approval required.")
            }

        # 3. Extract final result output
        if ev.output is not None:
            final_output = ev.output

    # Update global WORKFLOW_DB
    existing = WORKFLOW_DB.get(session_id, {"steps": []})
    combined_steps = existing["steps"] + [s for s in steps if s not in existing["steps"]]

    redacted_text = session_state.get("ticket_text")
    pii_redacted = session_state.get("pii_redacted", False)

    state = {
        "session_id": session_id,
        "status": "PENDING" if interrupt else "COMPLETED",
        "human_input_needed": interrupt is not None,
        "interrupt": interrupt,
        "final_output": final_output,
        "steps": combined_steps,
        "redacted_text": redacted_text,
        "pii_redacted": pii_redacted
    }
    WORKFLOW_DB[session_id] = state
    return state

@app.post("/process-ticket")
async def process_ticket(req: SubmitRequest):
    """Starts the support ticket analysis workflow."""
    ticket_dict = {
        "data": {
            "ticket_id": req.data.ticket_id,
            "customer_id": req.data.customer_id,
            "ticket_text": req.data.ticket_text,
            "category": req.data.category,
        }
    }

    try:
        # Create a new session for this ticket run
        session = await runner.session_service.create_session(
            app_name="support_escalation_workflow", user_id="web_user"
        )
        session_id = session.id

        # Wrap ticket JSON as initial user message
        new_message = types.Content(
            role="user", parts=[types.Part.from_text(text=json.dumps(ticket_dict))]
        )

        events = []
        # Execute workflow run
        async for event in runner.run_async(
            user_id="web_user", session_id=session_id, new_message=new_message
        ):
            events.append(event)

        session_obj = await runner.session_service.get_session(
            app_name="support_escalation_workflow", session_id=session_id, user_id="web_user"
        )
        session_state = session_obj.state or {}

        state = process_workflow_events(session_id, events, session_state)
        return state

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Workflow submission failed: {str(e)}")

@app.get("/workflow/{id}")
async def get_workflow_status(id: str):
    """Returns the current execution status and trace steps for a workflow session."""
    if id not in WORKFLOW_DB:
        raise HTTPException(status_code=404, detail="Workflow session ID not found.")
    return WORKFLOW_DB[id]

@app.post("/workflow/{id}/approve")
async def approve_workflow(id: str, req: ApproveRequest):
    """Resumes a pending workflow with the human approval/rejection decision."""
    if id not in WORKFLOW_DB:
        raise HTTPException(status_code=404, detail="Workflow session ID not found.")
    
    state = WORKFLOW_DB[id]
    if not state.get("human_input_needed") or not state.get("interrupt"):
        raise HTTPException(status_code=400, detail="Workflow is not currently waiting for human approval.")

    # Convert decision "APPROVE" | "REJECT" into "yes" | "no" string for the node to parse
    response_text = "yes" if req.decision == "APPROVE" else "no"
    interrupt_id = state["interrupt"]["interrupt_id"]

    # Construct the function response part to resume the RequestInput interrupt
    part = types.Part(
        function_response=types.FunctionResponse(
            id=interrupt_id,
            name=REQUEST_INPUT_FUNCTION_CALL_NAME,
            response={"result": response_text},
        )
    )
    new_message = types.Content(role="user", parts=[part])

    try:
        events = []
        # Resume workflow execution
        async for event in runner.run_async(
            user_id="web_user", session_id=id, new_message=new_message
        ):
            events.append(event)

        session_obj = await runner.session_service.get_session(
            app_name="support_escalation_workflow", session_id=id, user_id="web_user"
        )
        session_state = session_obj.state or {}

        updated_state = process_workflow_events(id, events, session_state)
        return updated_state

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Workflow approval failed: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
