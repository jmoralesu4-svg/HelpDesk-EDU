import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.api.feedback import (
    get_active_user,
    get_feedback_service,
    get_ticket_or_404,
    router as feedback_router,
)
from app.models.entities import Ticket, User
from app.models.enums import Role, TicketStatus
from app.repositories.feedback import FeedbackRepository
from app.services.feedback import FeedbackError, FeedbackService


@pytest.fixture()
def isolated_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    yield engine
    engine.dispose()


def _make_ticket(
    ticket_id: int = 10,
    requester_id: int = 1,
    status: TicketStatus = TicketStatus.CLOSED,
) -> Ticket:
    return Ticket(
        id=ticket_id,
        title="Falla de red en laboratorio",
        description="Sin salida a internet",
        category="Redes",
        priority="high",
        requester_id=requester_id,
        status=status,
    )


def test_submit_feedback_persists_across_instances(isolated_engine):
    repo1 = FeedbackRepository(isolated_engine)
    service1 = FeedbackService(repo1)
    ticket = _make_ticket(ticket_id=10, requester_id=1, status=TicketStatus.CLOSED)

    created = service1.submit_feedback(
        ticket=ticket,
        actor_id=1,
        rating=5,
        comment="Excelente atención y solución rápida.",
    )
    assert created.id is not None
    assert created.rating == 5

    repo2 = FeedbackRepository(isolated_engine)
    service2 = FeedbackService(repo2)
    persisted = service2.get_feedback(ticket_id=10)

    assert persisted is not None
    assert persisted.id == created.id
    assert persisted.rating == 5
    assert persisted.comment == "Excelente atención y solución rápida."


def test_reject_duplicate_feedback_preserving_first_rating(isolated_engine):
    repo = FeedbackRepository(isolated_engine)
    service = FeedbackService(repo)
    ticket = _make_ticket(ticket_id=20, requester_id=1, status=TicketStatus.CLOSED)

    service.submit_feedback(
        ticket=ticket,
        actor_id=1,
        rating=4,
        comment="Buen soporte",
    )

    with pytest.raises(FeedbackError) as exc_info:
        service.submit_feedback(
            ticket=ticket,
            actor_id=1,
            rating=1,
            comment="Segundo intento no permitido",
        )

    assert exc_info.value.status_code == 409

    saved = service.get_feedback(ticket_id=20)
    assert saved is not None
    assert saved.rating == 4
    assert saved.comment == "Buen soporte"


def test_business_rules_owner_closed_status_and_rating_range(isolated_engine):
    repo = FeedbackRepository(isolated_engine)
    service = FeedbackService(repo)

    closed_ticket = _make_ticket(ticket_id=30, requester_id=1, status=TicketStatus.CLOSED)
    with pytest.raises(FeedbackError) as exc_other_user:
        service.submit_feedback(ticket=closed_ticket, actor_id=99, rating=5)
    assert exc_other_user.value.status_code == 403

    open_ticket = _make_ticket(ticket_id=31, requester_id=1, status=TicketStatus.OPEN)
    with pytest.raises(FeedbackError) as exc_open:
        service.submit_feedback(ticket=open_ticket, actor_id=1, rating=5)
    assert exc_open.value.status_code == 400

    with pytest.raises(FeedbackError) as exc_range:
        service.submit_feedback(ticket=closed_ticket, actor_id=1, rating=6)
    assert exc_range.value.status_code == 400


def test_api_post_and_get_ticket_feedback(isolated_engine):
    app = FastAPI()
    app.include_router(feedback_router)

    repo = FeedbackRepository(isolated_engine)
    service = FeedbackService(repo)
    ticket = _make_ticket(ticket_id=40, requester_id=1, status=TicketStatus.CLOSED)
    requester = User(
        id=1,
        name="Solicitante Demo",
        email="solicitante@umg.edu.gt",
        role=Role.REQUESTER,
    )

    app.state.database = isolated_engine
    app.dependency_overrides[get_feedback_service] = lambda: service
    app.dependency_overrides[get_ticket_or_404] = lambda: ticket
    app.dependency_overrides[get_active_user] = lambda: requester

    client = TestClient(app)

    res_post = client.post(
        "/api/tickets/40/feedback",
        json={"rating": 5, "comment": "Todo resuelto"},
    )
    assert res_post.status_code == 201
    assert res_post.json()["rating"] == 5

    res_dup = client.post(
        "/api/tickets/40/feedback",
        json={"rating": 2, "comment": "Intento duplicado"},
    )
    assert res_dup.status_code == 409

    res_get = client.get("/api/tickets/40/feedback")
    assert res_get.status_code == 200
    assert res_get.json()["rating"] == 5
    assert res_get.json()["comment"] == "Todo resuelto"