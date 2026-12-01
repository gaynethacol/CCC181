# LicenseQ — Week 6 Demonstration Plan

**Project:** LicenseQ Queue Management System
**Course:** CCC181
**Demonstration duration:** Approximately 7 minutes
**Environment:** Flask, SQLAlchemy, PostgreSQL 17, and Postman

## 1. Demonstration Objectives

The demonstration presents the Week 6 database and API implementation of LicenseQ. It shows how the application retrieves and processes queue data, maintains queue consistency, handles concurrent operations, improves query performance, and exposes functionality through a versioned REST API.

## 2. Demonstration Sequence

| Time | Topic | Demonstration |
|---|---|---|
| 0:00–0:45 | Introduction | Explain LicenseQ, its intended LTO Tubod use case, and the Week 6 objectives. |
| 0:45–1:45 | DB-01: Three-table JOIN | Open the staff dashboard. Explain how ticket, user, and service information are retrieved together. Show the service filter. |
| 1:45–2:30 | DB-02: Queue position | Explain the `ROW_NUMBER()` window-function approach and how queue positions are determined within each service. |
| 2:30–3:15 | DB-03: Reports | Open the reports page. Explain the daily summary, service-level aggregation, and inclusion of services without tickets. |
| 3:15–4:00 | DB-04: Concurrency | Explain row locking, `FOR UPDATE SKIP LOCKED`, and the protection against calling multiple tickets in the same service simultaneously. |
| 4:00–4:45 | DB-05: Performance | Show the before-and-after `EXPLAIN ANALYZE` results for the composite queue index. |
| 4:45–6:15 | REST API | Open the Postman collection. Demonstrate representative successful and unsuccessful requests and explain the response codes. |
| 6:15–7:00 | Conclusion | Summarize completed requirements, test results, limitations, and possible improvements. |

## 3. Suggested Presentation Script

### Introduction — 0:00–0:45

"Good day. This is our Week 6 presentation for LicenseQ, a queue management system developed for the LTO Tubod use case.

For this stage, our focus was on improving the database operations and implementing a versioned REST API. We worked on query optimization, queue-position calculations, reporting, concurrency handling, performance evaluation, and API testing."

### DB-01: Three-table JOIN — 0:45–1:45

"First, we implemented a three-table JOIN for the staff dashboard.

The dashboard needs information from three related tables: tickets, users, and services. Instead of retrieving these details separately, we use a JOIN to retrieve the applicant's name, service name, ticket status, and other ticket information together.

We also retained the service filter so staff can view all queues or focus on a particular service."

**Show:** Staff dashboard and its service filter.

### DB-02: Queue Position — 1:45–2:30

"Next, we implemented queue-position calculation using a SQL window function.

The `ROW_NUMBER()` function assigns positions to waiting tickets within their respective services. Tickets are ordered by their queue timestamp and ticket ID to maintain a consistent ordering.

This allows the application to calculate how many applicants are ahead of a particular ticket without relying only on repeated application-level counting."

**Show:** The queue-position implementation and, if available, a ticket's status or position page.

### DB-03: Reports — 2:30–3:15

"For reporting, we created database queries that summarize daily ticket activity and service-level statistics.

The daily summary uses conditional aggregation to count ticket statuses and calculate the served percentage. The service summary uses a LEFT JOIN so that services with no tickets for the day can still appear in the report.

We also added a waiting-time indicator to the staff dashboard."

**Show:** Reports page and its displayed summaries.

### DB-04: Concurrency — 3:15–4:00

"For queue operations, we implemented transaction-based locking.

The application locks the relevant service row before processing Call Next. This helps serialize competing calls for the same service and prevents another request from calling a second ticket while one is already being served.

We also implemented `FOR UPDATE SKIP LOCKED` when selecting a waiting ticket. We verified this behavior using two independent database transactions: when one transaction held a lock on a ticket, the other transaction skipped that locked row and could select another eligible waiting ticket."

**Show:** The concurrency test evidence and the Call Next implementation.

### DB-05: Performance — 4:00–4:45

"We evaluated the queue query using a synthetic development dataset containing 200,000 tickets.

Before adding the composite index, the observed query execution time was 12.958 milliseconds. After adding the index on service ID, status, queue timestamp, and ticket ID, the observed execution time was 0.048 milliseconds.

This was a substantial improvement in our test run. However, these measurements are from a controlled development environment and should not be treated as guaranteed production performance."

**Show:** `docs/week6/evidence/DB-05-comparison.png` and explain the change from a bitmap scan and sort to an index scan.

### REST API — 4:45–6:15

"We also implemented a versioned REST API under `/api/v1`.

The API supports retrieving services and tickets, creating tickets, updating ticket statuses, deleting tickets, and calling the next ticket in a service queue.

We used Postman to test successful operations and error handling. For example, creating a valid ticket returns HTTP 201, an invalid ticket payload returns HTTP 422, a duplicate active ticket returns HTTP 409, and requesting a missing ticket returns HTTP 404.

We also verified that unsupported methods return HTTP 405 and that API errors use a consistent JSON response format.

In addition, we separately tested a successful API Call Next request using an isolated temporary service and ticket. It returned HTTP 200 and changed the ticket status to called."

**Show:** The Postman collection. Demonstrate a GET request, a successful POST using a fresh test payload, and one or two error responses. The successful API Call Next test may be explained using its recorded result. Do not call Call Next on a real applicant queue during the presentation.

### Conclusion — 6:15–7:00

"To conclude, Week 6 strengthened the database and backend capabilities of LicenseQ.

We implemented the required database queries, reporting, queue locking, and index optimization. We also developed and tested the REST API with successful and unsuccessful request scenarios.

The project remains an academic queue-management prototype. Further work can include broader load testing, additional concurrency testing, authentication, and deployment evaluation.

Thank you."

## 4. Presentation Preparation Checklist

- [ ] Start PostgreSQL using Docker Compose.
- [ ] Confirm the database is healthy.
- [ ] Start Flask using the project's virtual environment.
- [ ] Open the staff dashboard.
- [ ] Open the reports page.
- [ ] Prepare the DB-04 concurrency evidence.
- [ ] Open the DB-05 query-plan comparison.
- [ ] Open the Postman collection and confirm the local base URL.
- [ ] Use test records only; do not modify real applicant queue records during the presentation.
- [ ] Keep the presentation within approximately seven minutes.

## 5. Important Demonstration Notes

- The DB-05 timings are observed measurements from the development environment, not production guarantees.
- The `SKIP LOCKED` behavior was verified through two independent database transactions. This is distinct from demonstrating simultaneous HTTP requests.
- The successful API Call Next operation was separately verified using an isolated temporary service and ticket. The endpoint returned HTTP 200, changed the ticket status to `called`, and populated `called_at`. All temporary records were subsequently removed and verified absent from the database.
- The Postman requests were executed and checked individually. Do not describe them as a completed Collection Runner execution.