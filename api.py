
from flask import Blueprint, current_app, request
from sqlalchemy import func
from werkzeug.exceptions import HTTPException

from models import Service, Ticket, db
from queries import queue_position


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
