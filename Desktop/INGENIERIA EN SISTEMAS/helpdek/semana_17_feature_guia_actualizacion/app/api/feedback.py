from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.models.entities import Ticket, User
from app.repositories.feedback import FeedbackRepository
from app.schemas.ticket_feedback import TicketFeedbackCreate, TicketFeedbackResponse
from app.services.feedback import FeedbackError, FeedbackService

router = APIRouter(prefix="/api/tickets", tags=["feedback"])


def get_feedback_service(request: Request) -> FeedbackService:
    repo = FeedbackRepository(request.app.state.database)
    return FeedbackService(repo)


def get_ticket_or_404(ticket_id: int, request: Request) -> Ticket:
    ticket_service = getattr(request.app.state, "ticket_service", None)
    if ticket_service is not None:
        ticket = ticket_service.get_ticket(ticket_id)
        if ticket is None:
            raise HTTPException(status_code=404, detail="Ticket no encontrado.")
        return ticket
    raise HTTPException(status_code=404, detail="Servicio de tickets no disponible.")


def get_active_user(request: Request) -> User:
    user = getattr(request.state, "user", None)
    if user is None:
        raise HTTPException(status_code=401, detail="Usuario no autenticado.")
    return user


@router.post(
    "/{ticket_id}/feedback",
    response_model=TicketFeedbackResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_ticket_feedback(
    ticket_id: int,
    payload: TicketFeedbackCreate,
    service: FeedbackService = Depends(get_feedback_service),
    ticket: Ticket = Depends(get_ticket_or_404),
    current_user: User = Depends(get_active_user),
):
    try:
        return service.submit_feedback(
            ticket=ticket,
            actor_id=current_user.id,
            rating=payload.rating,
            comment=payload.comment,
        )
    except FeedbackError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@router.get(
    "/{ticket_id}/feedback",
    response_model=TicketFeedbackResponse | None,
)
def read_ticket_feedback(
    ticket_id: int,
    service: FeedbackService = Depends(get_feedback_service),
    current_user: User = Depends(get_active_user),
):
    return service.get_feedback(ticket_id)