from datetime import datetime
from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    MetaData,
    Table,
    Text,
    insert,
    select,
)
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from app.models.ticket_feedback import TicketFeedback

metadata = MetaData()

ticket_feedbacks_table = Table(
    "ticket_feedbacks",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("ticket_id", Integer, unique=True, nullable=False, index=True),
    Column("author_id", Integer, nullable=False),
    Column("rating", Integer, nullable=False),
    Column("comment", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
)


class DuplicateFeedbackError(Exception):
    """Se lanza cuando el ticket ya tiene una calificación registrada."""


class FeedbackRepository:
    def __init__(self, db_or_engine: Engine | object):
        self.engine: Engine = getattr(db_or_engine, "engine", db_or_engine)
        metadata.create_all(self.engine)

    @staticmethod
    def _row_to_entity(row) -> TicketFeedback:
        created_at = row.created_at
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at)
        return TicketFeedback(
            id=row.id,
            ticket_id=row.ticket_id,
            author_id=row.author_id,
            rating=row.rating,
            comment=row.comment,
            created_at=created_at,
        )

    def get_by_ticket_id(self, ticket_id: int) -> TicketFeedback | None:
        stmt = select(ticket_feedbacks_table).where(
            ticket_feedbacks_table.c.ticket_id == ticket_id
        )
        with self.engine.connect() as conn:
            row = conn.execute(stmt).first()
            return self._row_to_entity(row) if row else None

    def save(self, feedback: TicketFeedback) -> TicketFeedback:
        stmt = (
            insert(ticket_feedbacks_table)
            .values(
                ticket_id=feedback.ticket_id,
                author_id=feedback.author_id,
                rating=feedback.rating,
                comment=feedback.comment,
                created_at=feedback.created_at,
            )
            .returning(ticket_feedbacks_table.c.id)
        )
        try:
            with self.engine.begin() as conn:
                inserted_id = conn.execute(stmt).scalar_one()
                feedback.id = inserted_id
                return feedback
        except IntegrityError as exc:
            raise DuplicateFeedbackError(
                "Este ticket ya tiene una calificación registrada."
            ) from exc