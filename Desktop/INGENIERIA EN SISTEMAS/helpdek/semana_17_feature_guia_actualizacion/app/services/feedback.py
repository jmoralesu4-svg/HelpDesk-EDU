from app.models.entities import Ticket
from app.models.enums import TicketStatus
from app.models.ticket_feedback import TicketFeedback
from app.repositories.feedback import DuplicateFeedbackError, FeedbackRepository


class FeedbackError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class FeedbackService:
    def __init__(self, repo: FeedbackRepository):
        self.repo = repo

    def get_feedback(self, ticket_id: int) -> TicketFeedback | None:
        return self.repo.get_by_ticket_id(ticket_id)

    def submit_feedback(
        self,
        ticket: Ticket | None,
        actor_id: int,
        rating: int,
        comment: str | None = None,
    ) -> TicketFeedback:
        # 1. El ticket debe existir
        if ticket is None or ticket.id is None:
            raise FeedbackError("El ticket solicitado no existe.", status_code=404)

        # 2. Solo el solicitante propietario puede calificar
        if ticket.requester_id != actor_id:
            raise FeedbackError(
                "Solo el solicitante propietario puede calificar este ticket.",
                status_code=403,
            )

        # 3. Solo tickets cerrados admiten calificación
        if ticket.status != TicketStatus.CLOSED:
            raise FeedbackError(
                "Solo se puede calificar un ticket que esté cerrado.",
                status_code=400,
            )

        # 4. Rango válido de puntuación (1..5)
        if not isinstance(rating, int) or isinstance(rating, bool) or not (1 <= rating <= 5):
            raise FeedbackError(
                "La puntuación CSAT debe estar entre 1 y 5.",
                status_code=400,
            )

        # 5. Solo se permite una calificación por ticket
        if self.repo.get_by_ticket_id(ticket.id) is not None:
            raise FeedbackError(
                "Este ticket ya cuenta con una calificación registrada.",
                status_code=409,
            )

        clean_comment = comment.strip() if comment and comment.strip() else None
        feedback = TicketFeedback(
            ticket_id=ticket.id,
            author_id=actor_id,
            rating=rating,
            comment=clean_comment,
        )

        try:
            saved = self.repo.save(feedback)
        except DuplicateFeedbackError as exc:
            raise FeedbackError(str(exc), status_code=409) from exc

        ticket.feedback = saved
        return saved