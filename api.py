
from datetime import datetime, timezone

from flask import Blueprint, current_app, request, url_for
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from models import Service, Ticket, User, db
from queries import queue_position
from queue_operations import prepare_call_next


api = Blueprint("api", __name__, url_prefix="/api/v1")


def problem(status, title, errors=None):
    """Return a consistent JSON error response."""
    body = {
        "title": title,
        "status": status,
        "errors": errors or {},
    }
    return body, status


@api.errorhandler(HTTPException)
def http_error(e):
    return problem(e.code, e.name)


@api.app_errorhandler(404)
@api.app_errorhandler(405)
def routing_error(e):
    # Unknown API URLs and methods should return JSON.
    # Other application pages retain Flask's normal HTML errors.
    if request.path.startswith(api.url_prefix):
        return problem(e.code, e.name)
    return e


@api.errorhandler(Exception)
def server_error(e):
    db.session.rollback()
    current_app.logger.exception(e)
    return problem(500, "Something went wrong.")


def service_json(s):
    return {
        "id": s.id,
        "name": s.name,
        "avg_minutes": s.avg_minutes,
    }


def validate_ticket(data):
    """Validate a new ticket using LicenseQ's actual database fields."""
    errors = {}

    name = data.get("name")
    if (
        not isinstance(name, str)
        or not name.strip()
        or len(name.strip()) > 100
    ):
        errors["name"] = "Enter your name (1–100 characters)."

    contact_number = data.get("contact_number")
    if not (
        isinstance(contact_number, str)
        and len(contact_number) == 11
        and contact_number.isascii()
        and contact_number.isdigit()
        and contact_number.startswith("09")
    ):
        errors["contact_number"] = (
            "Enter an 11-digit mobile number starting with 09."
        )

    service_id = data.get("service_id")

    if not isinstance(service_id, int) or isinstance(service_id, bool):
        errors["service_id"] = "Required integer."
    else:
        service = db.session.get(Service, service_id)

        if service is None or not service.active:
            errors["service_id"] = "No such active service."

    return errors


def ticket_json(t):
    position, in_line = queue_position(t.id)

    return {
        "id": t.id,
        "status": t.status,
        "service_id": t.service_id,
        "service": t.service.name,
        "position": position,
        "in_line": in_line,
        "created_at": t.created_at.isoformat(),
        "called_at": (
            t.called_at.isoformat() if t.called_at else None
        ),
    }


def lock_queue_changes():
    """Serialize ticket status changes across services."""
    db.session.scalars(
        select(Service).order_by(Service.id).with_for_update()
    ).all()


def has_called(service_id):
    """Check whether a service already has a called ticket."""
    statement = (
        select(Ticket.id)
        .where(
            Ticket.service_id == service_id,
            Ticket.status == "called",
        )
        .limit(1)
    )
    return db.session.scalar(statement) is not None


def first_waiting(service_id):
    """Get the first waiting ticket in a service."""
    statement = (
        select(Ticket)
        .where(
            Ticket.service_id == service_id,
            Ticket.status == "waiting",
        )
        .order_by(Ticket.queued_at, Ticket.id)
        .limit(1)
    )
    return db.session.scalar(statement)


@api.get("/services")
def list_services():
    stmt = (
        db.select(Service)
        .filter_by(active=True)
        .order_by(Service.name)
    )
    return [service_json(s) for s in db.session.scalars(stmt)]


STATUSES = {"waiting", "called", "served", "no-show", "left"}


@api.get("/tickets")
def list_tickets():
    status = request.args.get("status", "waiting")

    if status not in STATUSES:
        return problem(400, f"Unknown status '{status}'.")

    limit = min(max(request.args.get("limit", 20, type=int), 1), 100)
    offset = max(request.args.get("offset", 0, type=int), 0)

    base = db.select(Ticket).filter_by(status=status)

    service_id = request.args.get("service_id", type=int)
    if service_id is not None:
        base = base.filter_by(service_id=service_id)

    total = db.session.scalar(
        db.select(func.count()).select_from(base.subquery())
    )

    items = db.session.scalars(
        base.order_by(Ticket.created_at, Ticket.id)
        .limit(limit)
        .offset(offset)
    ).all()

    return {
        "items": [ticket_json(t) for t in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@api.get("/tickets/<int:ticket_id>")
def get_ticket(ticket_id):
    return ticket_json(db.get_or_404(Ticket, ticket_id))


@api.post("/tickets")
def create_ticket():
    """Create a queue ticket through the API."""
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")

    errors = validate_ticket(data)

    if errors:
        return problem(422, "Invalid ticket.", errors)

    name = data["name"].strip()
    contact_number = data["contact_number"].strip()
    service_id = data["service_id"]

    # Lock the service, following the existing web join process.
    service = db.session.scalar(
        db.select(Service)
        .where(Service.id == service_id)
        .with_for_update()
    )

    if service is None or not service.active:
        db.session.rollback()
        return problem(
            422,
            "Invalid ticket.",
            {"service_id": "No such active service."},
        )

    # Prevent duplicate active tickets for the same person and service.
    existing = db.session.scalar(
        db.select(Ticket)
        .join(Ticket.user)
        .where(
            Ticket.service_id == service_id,
            Ticket.status.in_(("waiting", "called")),
            func.lower(User.name) == func.lower(name),
            User.contact_number == contact_number,
        )
        .order_by(Ticket.id)
        .limit(1)
    )

    if existing is not None:
        existing_id = existing.id
        db.session.rollback()
        return problem(
            409,
            f"You already have an active ticket: #{existing_id}.",
        )

    user = User(
        name=name,
        contact_number=contact_number,
    )

    ticket = Ticket(
        user=user,
        service=service,
        status="waiting",
    )

    db.session.add(ticket)
    db.session.commit()

    return (
        ticket_json(ticket),
        201,
        {
            "Location": url_for(
                "api.get_ticket",
                ticket_id=ticket.id,
            )
        },
    )


# WEEK 6 — PART 8B: UPDATE TICKET STATUS
# Planned endpoint plus original backward-compatible endpoint.
@api.patch("/tickets/<int:ticket_id>/status")
@api.patch("/tickets/<int:ticket_id>")
def update_ticket(ticket_id):
    """Update a ticket status using the permitted queue transitions."""
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")

    new_status = data.get("status")

    if not isinstance(new_status, str) or new_status not in STATUSES:
        return problem(
            422,
            "Invalid ticket status.",
            {"status": "Provide a valid ticket status."},
        )

    # Match the web staff-action locking strategy.
    lock_queue_changes()

    current = db.get_or_404(Ticket, ticket_id)
    old_status = current.status

    # WAITING -> CALLED
    if old_status == "waiting" and new_status == "called":

        if has_called(current.service_id):
            db.session.rollback()
            return problem(
                409,
                "A ticket is already being served in this queue.",
            )

        first = first_waiting(current.service_id)

        if first is None or first.id != current.id:
            db.session.rollback()
            return problem(
                409,
                "Only the first waiting ticket can be called.",
            )

        current.status = "called"
        current.called_at = datetime.now(timezone.utc)

    # WAITING -> LEFT
    elif old_status == "waiting" and new_status == "left":
        current.status = "left"

    # CALLED -> SERVED
    elif old_status == "called" and new_status == "served":
        current.status = "served"
        current.served_at = datetime.now(timezone.utc)

    # CALLED -> NO-SHOW
    elif old_status == "called" and new_status == "no-show":
        current.status = "no-show"

    # CALLED -> WAITING (REQUEUE)
    elif old_status == "called" and new_status == "waiting":
        current.queued_at = datetime.now(timezone.utc)
        current.called_at = None
        current.served_at = None
        current.status = "waiting"

    # Reject every other transition.
    else:
        db.session.rollback()
        return problem(
            409,
            f"Cannot change ticket status from '{old_status}' "
            f"to '{new_status}'.",
        )

    db.session.commit()

    return ticket_json(current), 200


# WEEK 6 — PART 8C: DELETE TICKET
@api.delete("/tickets/<int:ticket_id>")
def delete_ticket(ticket_id):
    """Permanently delete a ticket through the API."""

    # Lock queue changes before deleting.
    lock_queue_changes()

    current = db.get_or_404(Ticket, ticket_id)

    db.session.delete(current)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return problem(409, "The ticket could not be deleted.")

    # HTTP 204 means deletion succeeded with no response body.
    return "", 204


# WEEK 6 — PART 8C: CALL NEXT
# Planned endpoint plus original backward-compatible endpoint.
@api.post("/queues/<int:service_id>/call-next")
@api.post("/services/<int:service_id>/call-next")
def api_call_next(service_id):
    """Call the first waiting ticket in a service queue."""

    # Reuse the same concurrency-safe operation as the staff dashboard.
    outcome, current = prepare_call_next(service_id)

    if outcome == "not_found":
        db.session.rollback()
        return problem(404, "Service not found.")

    if outcome == "already_called":
        db.session.rollback()
        return problem(
            409,
            "A ticket is already being served in this queue.",
        )

    if outcome == "empty":
        db.session.rollback()
        return problem(
            409,
            "There are no waiting tickets in this queue.",
        )

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return problem(409, "The ticket could not be called.")

    return ticket_json(current), 200
