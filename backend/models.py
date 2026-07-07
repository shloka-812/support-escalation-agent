# backend/models.py

from pydantic import BaseModel, Field

class TicketPayload(BaseModel):
    ticket_id: str = Field(default="TK-999", description="The ID of the support ticket.")
    customer_id: str = Field(default="CUST-456", description="The ID of the customer.")
    ticket_text: str = Field(..., description="The message content of the support ticket.")
    category: str = Field(default="GENERAL", description="The category classification of the ticket.")

class SubmitRequest(BaseModel):
    data: TicketPayload

class ApproveRequest(BaseModel):
    decision: str = Field(..., description="Approval decision: 'APPROVE' or 'REJECT'")
    notes: str = Field(default="Reviewed by human operator", description="Optional review notes")
