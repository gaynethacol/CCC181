
from datetime import datetime, timezone

from sqlalchemy import select

from models import Service, Ticket, db


def prepare_call_next(service_id=None):
    """
    Lock the queue, select the first waiting ticket, and mark it called.

    Returns:
        ("not_found", None)
        ("already_called", None)
        ("empty", None)
        ("called", ticket)
    """

    # Lock the selected service, or all services when no filter is used.
    if service_id is not None:
        service = db.session.scalar(
            select(Service)
            .where(Service.id == service_id)
            .with_for_update()
        )

        if service is None:
            return "not_found", None
    else:
        db.session.scalars(
            select(Service)
            .order_by(Service.id)
            .with_for_update()
        ).all()

    # Enforce one currently called ticket per service.
    called_query = select(Ticket.id).where(
        Ticket.status == "called"
    )

    if service_id is not None:
        called_query = called_query.where(
            Ticket.service_id == service_id
        )

    if db.session.scalar(called_query.limit(1)) is not None:
        return "already_called", None

    # Select the earliest waiting ticket, skipping rows locked elsewhere.
    waiting_query = select(Ticket).where(
        Ticket.status == "waiting"
    )

    if service_id is not None:
        waiting_query = waiting_query.where(
            Ticket.service_id == service_id
        )

    current = db.session.scalar(
        waiting_query
        .order_by(Ticket.queued_at, Ticket.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )

    if current is None:
        return "empty", None

    current.status = "called"
    current.called_at = datetime.now(timezone.utc)

    return "called", current
