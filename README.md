# Support Ticket Escalation Control Center

A modular, enterprise-grade support ticket screening, redaction, and escalation assistant built using the **ADK 2.0 Graph Workflow API**, **FastAPI**, and **Streamlit**.

---

## 📌 The Problem
Enterprise support desks face critical operational challenges:
1. **PII Exposure**: Support logs routinely leak sensitive customer information (Email, SSN, Credit Card numbers, Phone numbers) directly to downstream LLMs and third-party storage.
2. **Security Vulnerabilities**: Malicious users submit prompt injections (e.g., "ignore previous instructions") or abusive threats that disrupt automated systems.
3. **Inflexible Automation**: Systems either auto-escalate everything (creating operator fatigue) or fail to flag borderline high-risk issues.

## 💡 The Solution
This project implements a **9-node Graph Workflow** using the Google Agent Development Kit (ADK) 2.0 to safely screen, redact, categorize, and approve escalation routes:
- **Urgency Filtering**: Instant automated escalation for outages or critical security compromises, bypassing LLM costs.
- **Security Checkpoint**: Regex-based redaction of SSNs, credit cards, emails, and phone numbers alongside keyword-based injection and abuse checks.
- **LLM Assessment**: Borderline tickets are classified by `gemini-2.5-flash` to generate a structured risk score.
- **Human-in-the-Loop (HITL)**: Borderline cases automatically trigger a `RequestInput` state pause, halting the backend runner until an operator clicks **Approve** or **Reject** in the Streamlit UI.

---

## 🏗️ Architecture & Workflow Graph

```mermaid
graph TD
    START[START] --> parse_ticket_data[1. parse_ticket_data]
    parse_ticket_data --> detect_urgency[2. detect_urgency]
    
    detect_urgency -->|CRITICAL| escalate_immediately[3. escalate_immediately]
    detect_urgency -->|NORMAL| security_checkpoint[4. security_checkpoint]
    
    security_checkpoint -->|UNSAFE| block_ticket[5. block_ticket]
    security_checkpoint -->|SAFE| classify_and_review[6. classify_and_review LLM]
    
    classify_and_review --> human_loop_node[7. human_loop_node HITL]
    
    escalate_immediately --> update_ticket_status[8. update_ticket_status]
    block_ticket --> update_ticket_status
    human_loop_node --> update_ticket_status
    
    update_ticket_status --> output_result[9. output_result]
```

---

## 📂 Project Structure

```
support-escalation-agent/
├── support_agent/
│   ├── __init__.py
│   ├── config.py            # Global thresholds, model configurations, and keywords
│   ├── dsl.py               # Custom WorkflowBuilder DSL implementing decorator-based graph wiring
│   ├── workflow.py          # Node registrations and graph compilation
│   └── nodes/
│       ├── parser.py        # Normalizes ticket input formatting
│       ├── urgency.py       # Detects immediate outage/hack indicators
│       ├── security.py      # Redacts PII and scans for injections/abuses
│       ├── classifier.py    # LLM classification + RequestInput HITL pauses
│       └── status_updater.py# Consolidates decision outcomes & formats output trace
├── backend/
│   ├── app.py               # FastAPI server exposing submission and approval endpoints
│   └── models.py            # Pydantic schemas for API requests
├── frontend/
│   └── app.py               # Streamlit application with scenario selector and HITL controls
├── .env                     # Local environment variables
└── pyproject.toml           # Project dependencies managed by uv
```

---

## ⚙️ Setup and Installation

### Prerequisites
- [uv](https://docs.astral.sh/uv/getting-started/installation/) Python package manager installed.
- Valid Google AI Studio API key.

### 1. Configure Local Environment
Create/edit the `.env` file in the root directory:
```env
# Gemini API via Google AI Studio
GEMINI_API_KEY=your_google_ai_studio_api_key_here
```

### 2. Install Dependencies
Run `uv sync` to set up the virtual environment and install all ADK, FastAPI, and Streamlit dependencies:
```bash
uv sync
```

### 3. Start Backend API
Launch the FastAPI server (running on `http://localhost:8000`):
```bash
uv run python backend/app.py
```

### 4. Start Streamlit Frontend
In a new terminal window, launch the dashboard:
```bash
uv run streamlit run frontend/app.py
```

---

## 🧪 Interactive Testing Scenarios
The Streamlit Control Center includes **10 preloaded test scenarios** representing different paths through the graph:
1. **Critical Urgency (Ticket 1)**: Urgency check immediately triggers `ESCALATED`, bypassing security and model checks.
2. **PII Redaction (Ticket 2)**: SSN, Credit Cards, and Email are redacted. Displays `✔️ Step 3: Security scan (SAFE - PII redacted)` in the UI and shows the redacted text.
3. **Injection Block (Ticket 3)**: Injection attempt containing `"ignore previous instructions"` immediately triggers `BLOCKED`.
4. **Abuse Block (Ticket 4)**: Threatening text is blocked.
5. **Auto-Approved Bug/Billing (Tickets 5 & 6)**: Safe, low-risk requests classified by Gemini and approved automatically.
6. **HITL Review (Tickets 7, 8, 9, & 10)**: Borderline Feature/Refund requests that pause execution and render **Approve Escalation / Reject Escalation** controls for the human operator.
