
# Week 6 — Database Queries

## DB-01: Three-Table JOIN — Staff Dashboard

**Purpose:** Retrieve active queue tickets together with applicant and service information.

**Tables used:**
- `tickets`
- `users`
- `services`

**SQL implementation:**

```sql
SELECT
    t.id,
    t.user_id,
    t.service_id,
    t.status,
    t.created_at,
    t.queued_at,
    u.name AS user_name,
    s.name AS service_name
FROM tickets AS t
INNER JOIN users AS u ON u.id = t.user_id
INNER JOIN services AS s ON s.id = t.service_id
WHERE t.status IN ('waiting', 'called')
ORDER BY t.queued_at, t.id;
```

**Verification:** The staff dashboard loaded successfully. Queue filtering worked for all queues and individual services. SQL logging confirmed the three-table JOIN and parameterized service filter.

Evidence: `evidence/DB-01-three-table-join.png`

---

## DB-02: Queue Position — CTE and Window Function

**Purpose:** Calculate the number of waiting tickets ahead of an applicant within the same service.

**SQL implementation:**

```sql
WITH queue_positions AS (
    SELECT
        id,
        service_id,
        ROW_NUMBER() OVER (
            PARTITION BY service_id
            ORDER BY queued_at, id
        ) AS queue_position
    FROM tickets
    WHERE status = 'waiting'
)
SELECT
    COALESCE(
        (
            SELECT queue_position - 1
            FROM queue_positions
            WHERE id = :ticket_id
        ),
        (
            SELECT COUNT(*)
            FROM tickets
            WHERE service_id = :service_id
              AND status = 'waiting'
              AND (
                  queued_at < :queued_at
                  OR (
                      queued_at = :queued_at
                      AND id < :ticket_id
                  )
              )
        )
    ) AS people_ahead;
```

**Verification:** The queue-position function executed through the Flask application. The existing JSON status endpoint returned:

```json
{
  "ahead": 0,
  "service": "Printed-Card Collection",
  "status": "waiting"
}
```

This confirmed the endpoint returned the expected fields and a queue-ahead count.

---

## DB-03: Reports and Analytical Queries

### A. Daily Summary — CTE and FILTER

**Purpose:** Summarize daily ticket outcomes using Philippine dates.

```sql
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
LIMIT 7;
```

### B. Today's Summary by Service — LEFT JOIN

**Purpose:** Display today's ticket totals and average waiting time per service, including services without tickets today.

```sql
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
ORDER BY tickets DESC, s.name;
```

### C. Waiting Long — Scalar Subquery

**Purpose:** Identify waiting tickets whose age exceeds the average time between ticket creation and being called.

```sql
CASE
    WHEN t.status = 'waiting'
     AND t.created_at < now() - (
         SELECT AVG(called_at - created_at)
         FROM tickets
         WHERE called_at IS NOT NULL
     )
    THEN TRUE
    ELSE FALSE
END AS waiting_long
```

### Verification Results

The report functions were tested using the Flask shell.

**Daily summary returned:**

| Date | Joined | Served | No-show | Left | Served % |
|---|---:|---:|---:|---:|---:|
| Dec 1, 2026 | 1 | 0 | 0 | 0 | 0.0 |
| Nov 2, 2026 | 3 | 1 | 0 | 2 | 33.3 |

**Today's service summary returned:**

| Service | Tickets | Average Wait |
|---|---:|---|
| Printed-Card Collection | 1 | NULL |
| Application and Testing | 0 | NULL |

The `NULL` average waiting times are expected because no ticket had been called today.

**Page verification:**
- `/staff/reports` loaded successfully.
- Daily summary and today's service summary were rendered.
- The staff dashboard includes a Reports navigation link.
- Waiting Long is displayed conditionally when the SQL expression evaluates to true.

**Evidence:** Add the Reports page screenshot to `evidence/DB-03-reports.png`.

## DB-04: Concurrency-Safe Call Next

### Objective

Prevent concurrent staff requests from selecting the same waiting ticket.

### Implementation

The Call Next operation uses PostgreSQL row-level locking through SQLAlchemy's `with_for_update(skip_locked=True)`.

The implementation:
1. Locks the selected service row to serialize Call Next operations within that service.
2. Checks whether a ticket is already called.
3. Selects the earliest waiting ticket using `queued_at` and `id`.
4. Uses `FOR UPDATE SKIP LOCKED` to skip tickets locked by another transaction.
5. Changes the selected ticket status to `called` and records its call timestamp.

### Concurrency Test

Two independent PostgreSQL transactions were used.

| Test | Result |
|---|---|
| Transaction A locks ticket #7 | Passed |
| Transaction B skips locked ticket #7 | Passed |
| Temporary ticket #8 created | Passed |
| Transaction B selects ticket #8 | Passed |
| Both transactions rolled back | Passed |
| Temporary ticket #8 deleted | Passed |

### Application Test

A temporary service (#3) and ticket (#9) were created to test the actual Flask Call Next route.

| Check | Result |
|---|---|
| Initial ticket status | waiting |
| Call Next route | Successful |
| Final ticket status | called |
| Called timestamp recorded | Yes |
| Temporary ticket and service removed | Yes |

### Evidence

- `docs/week6/evidence/DB-04-concurrency.1.png`
- `docs/week6/evidence/DB-04-concurrency.2.png`
- `docs/week6/evidence/DB-04-call-next.png`

### Result

The PostgreSQL locking behavior and the Flask Call Next operation were successfully tested. Temporary test records were removed after verification.
