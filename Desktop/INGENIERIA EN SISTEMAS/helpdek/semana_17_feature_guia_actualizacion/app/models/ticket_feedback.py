from dataclasses import dataclass, field
from datetime import datetime

from app.domain.clock import now


@dataclass
class TicketFeedback:
    # None hasta que el repositorio guarda el objeto: la base asigna la llave.
    id: int | None = field(default=None, kw_only=True)
    ticket_id: int
    author_id: int
    rating: int
    comment: str | None = None
    created_at: datetime = field(default_factory=now)