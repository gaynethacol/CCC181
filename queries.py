
"""SQL queries for LicenseQ Week 6 reports."""

from sqlalchemy import text

from models import db


# DB-03: Daily ticket summary for the last seven recorded days.
DAILY_SUMMARY = text("""
    WITH daily AS (
        SELECT
            (created_at AT TIME ZONE 'Asia/Manila')::date AS day,
            COUNT(*) AS joined,
            COUNT(*) FILTER (WHERE status = 'served') AS served,
            COUNT(*) FILTER (WHERE status = 'no-show') AS no_show,
            COUNT(*) FILTER (WHERE status = 'left') AS left_queue
        FROM tickets
        GROUP BY 1
    )
    SELECT
        day,
        joined,
        served,
        no_show,
        left_queue,
        ROUND(100.0 * served / joined, 1) AS served_pct
    FROM daily
    ORDER BY day DESC
    LIMIT 7
""")


def daily_summary():
    """Return daily ticket totals and served percentages."""
    return db.session.execute(DAILY_SUMMARY).mappings().all()


# DB-03: Today's ticket totals and average waiting time per service.
SERVICES_TODAY = text("""
    SELECT
        s.name,
        COUNT(t.id) AS tickets,
        AVG(t.called_at - t.created_at) AS avg_wait
    FROM services AS s
    LEFT JOIN tickets AS t
        ON t.service_id = s.id
        AND (t.created_at AT TIME ZONE 'Asia/Manila')::date
            = (now() AT TIME ZONE 'Asia/Manila')::date
    GROUP BY s.id, s.name
    ORDER BY tickets DESC, s.name
""")


def services_today():
    """Return today's ticket totals, including services with zero tickets."""
    return db.session.execute(SERVICES_TODAY).mappings().all()

def queue_position(ticket_id):
    """Return a ticket's position and whether it is still in line."""
    result = db.session.execute(
        text("""
            SELECT
                t.status,
                CASE
                    WHEN t.status = 'waiting' THEN (
                        SELECT COUNT(*) + 1
                        FROM tickets AS earlier
                        WHERE earlier.service_id = t.service_id
                          AND earlier.status = 'waiting'
                          AND (
                              earlier.queued_at < t.queued_at
                              OR (
                                  earlier.queued_at = t.queued_at
                                  AND earlier.id <= t.id
                              )
                          )
                    )
                    ELSE NULL
                END AS position
            FROM tickets AS t
            WHERE t.id = :ticket_id
        """),
        {"ticket_id": ticket_id},
    ).mappings().first()

    if result is None:
        return None, False

    return result["position"], result["status"] in ("waiting", "called")
