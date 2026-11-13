from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class TicketFeedbackCreate(BaseModel):
    rating: int = Field(..., ge=1, le=5, description="Calificación CSAT de 1 a 5")
    comment: str | None = Field(default=None, max_length=1000)


class TicketFeedbackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    author_id: int
    rating: int
    comment: str | None
    created_at: datetime