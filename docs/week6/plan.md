# LicenseQ — Week 6 Implementation Plan

## 1. Project Overview

**Application:** LicenseQ  
**Setting:** Land Transportation Office (LTO), Tubod, Iligan City  
**Database:** PostgreSQL 17  
**Backend:** Flask and SQLAlchemy  
**Project goal:** Improve LicenseQ's database query efficiency, queue-position calculations, reporting, concurrency handling, and API support without replacing its existing web application.

LicenseQ manages two licensing queues:

1. Application and Testing
2. Printed-Card Collection

The system serves applicants who need to monitor their queue status and front-desk employees who manage applicants and queue transactions.

## 2. User Questions

### Applicant — Emoy

1. Can I join Application and Testing or Printed-Card Collection and receive a ticket?
2. Can I check my ticket number, current status, and exact position?
3. Does my position update when another applicant is called, served, or leaves?

### Front-desk employee — Alex

1. Can I see all active applicants, their names, ticket numbers, and assigned services in one dashboard?
2. Can I call the next waiting applicant without accidentally calling two applicants at once?
3. Can I mark a called applicant as served or no-show?
4. Can I move an absent applicant to the end of the queue?
5. Can I transfer an eligible applicant to Printed-Card Collection?

### Office reporting

1. How many tickets were created each day for each service?
2. How many applicants were served, left, or marked no-show?
3. Which services have no applicants for a particular day?
4. Which applicants have waited the longest?

## 3. Implementation Plan and Requirement Mapping

| ID | LicenseQ requirement / implementation | Planned work |
|---|---|---|
| DB-01 | Staff dashboard — FR-03 | Use a three-table JOIN between tickets, users, and services. Implement using SQLAlchemy `text()` and bound parameters. |
| DB-02 | My place — FR-02 | Use `ROW_NUMBER()` and window functions to calculate queue position and total waiting applicants. Preserve the existing service-specific queue logic and ordering by `queued_at`, followed by `id` as a tie-breaker. |
| DB-03 | Daily reports | Build daily summaries using GROUP BY, FILTER, CTEs, LEFT JOIN, and subqueries. Include ticket counts by service and status, including services with no applicants on the selected date. |
| DB-04 | Safe Call Next — FR-04 | Implement concurrency-safe ticket selection using transactions and `FOR UPDATE SKIP LOCKED`, while preserving the existing rule that only one applicant can have called status per service. Evaluate the current service-row locking implementation before modifying it. |
| DB-05 | Query performance — NFR-01 | Test with 200,000 development tickets, use `EXPLAIN ANALYZE`, add appropriate indexes, and compare execution plans. |
| API-01 | Read services | Implement `GET /api/v1/services`. |
| API-02 | Read tickets | Implement `GET /api/v1/tickets` with filtering and pagination. |
| API-03 | Ticket details | Implement `GET /api/v1/tickets/<ticket_id>`. |
| API-04 | Create ticket — FR-01 | Implement `POST /api/v1/tickets`. |
| API-05 | Update ticket status — FR-04 | Implement `PATCH /api/v1/tickets/<ticket_id>/status` with valid state transitions that follow the existing ticket lifecycle and application action rules. |
| API-06 | Delete incorrect ticket — FR-15 | Implement `DELETE /api/v1/tickets/<ticket_id>` while preserving the existing deletion rules. |
| API-07 | Call next — FR-04 | Implement `POST /api/v1/queues/<service_id>/call-next`. |
| API-08 | API errors | Return consistent JSON errors and appropriate HTTP status codes. |
| DOC-01 | API documentation | Document endpoints, request parameters, request bodies, and success/error responses. |
| TEST-01 | API testing | Create a Postman collection containing successful and unsuccessful test cases. |
| DEMO-01 | Demonstration | Prepare the seven-minute Week 6 presentation and report. |

## 4. Proposed API Endpoint Table

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/services` | List available licensing services. |
| GET | `/api/v1/tickets` | List tickets with filters and pagination. |
| GET | `/api/v1/tickets/<ticket_id>` | Retrieve one ticket and its details. |
| POST | `/api/v1/tickets` | Create a new applicant ticket. |
| PATCH | `/api/v1/tickets/<ticket_id>/status` | Update a ticket's status. |
| DELETE | `/api/v1/tickets/<ticket_id>` | Delete an incorrect ticket. |
| POST | `/api/v1/queues/<service_id>/call-next` | Call the next waiting applicant in a service queue. |

The API will use JSON responses and will be implemented separately from the existing HTML routes.

Status updates must follow the existing ticket lifecycle. The implementation must prevent invalid transitions and must not bypass existing application action rules. The allowed transitions will be finalized after reviewing the existing route logic.

## 5. Database Tables

The implementation will preserve the existing database structure unless a verified requirement makes a schema change necessary.

### users

- `id`
- `name`
- `contact_number`
- `created_at`

### services

- `id`
- `name`
- `avg_minutes`
- `active`

### tickets

- `id`
- `user_id`
- `service_id`
- `status`
- `created_at`
- `queued_at`
- `called_at`
- `served_at`

## 6. Development Rules

1. Preserve the existing applicant and staff interfaces.
2. Preserve existing routes and functionality unless a change is required and tested.
3. Use parameterized SQL queries.
4. Use database migrations for schema changes.
5. Do not use production or real applicant data for performance testing.
6. Do not commit `.env`, credentials, or generated test data.
7. Test each feature before moving to the next implementation task.
8. Commit completed work in small, understandable stages.
9. Preserve the existing queue rules and ticket lifecycle when implementing database queries and API endpoints.
10. Verify database query results and application behavior before considering an optimization complete.

## 7. Expected Deliverables

- `docs/week6/plan.md`
- `docs/week6/queries.md`
- Optimized staff dashboard query
- Window-function-based queue-position query
- Reports page and SQL queries
- Concurrency-safe Call Next implementation
- Index and performance evaluation
- REST API under `/api/v1/`
- `docs/api.md`
- Postman collection
- `docs/week6/demo-plan.md`
- `docs/week6/report.md`

## 8. Scope and Limitations

LicenseQ remains an academic prototype for LTO Tubod. It does not replace official LTO systems, payment processing, examination systems, biometric collection, or license printing.

Staff authentication remains outside this week's implementation scope, consistent with the existing project requirements.

The reporting work focuses on operational queue summaries. Supervisor audit-history functionality, including recording queue changes and reasons, is not claimed as part of the reporting implementation unless it is separately required and approved.

Performance testing will use development-only generated data. Generated test records must not be confused with actual applicant records.