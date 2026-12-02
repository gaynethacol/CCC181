# LicenseQ — Week 6 Implementation and Testing Report

## 1. Project Overview

LicenseQ is a queue management system developed as an academic prototype for the LTO Tubod use case in Iligan City.

The Week 6 implementation focused on database query development and optimization, queue-position calculation, reporting, concurrency control, performance testing, and REST API development.

The system uses Flask, SQLAlchemy, Flask-Migrate, and PostgreSQL 17.

The project is intended to support the queue-management workflow demonstrated in the prototype. It is not a replacement for official LTO systems and does not implement official payments, examinations, biometrics, or license production.

## 2. Database Implementation

### 2.1 DB-01: Three-table JOIN

The staff dashboard was updated to retrieve ticket information by joining the `tickets`, `users`, and `services` tables.

The query retrieves related applicant and service information together with ticket details. The dashboard retains its service filter.

**Verification performed:**
- Confirmed that the staff dashboard loaded.
- Tested the All Queues filter.
- Tested the individual service filters.
- Captured implementation evidence in `docs/week6/evidence/DB-01-three-table-join.png`.

The work demonstrates the required three-table JOIN. A complete page-level database query-count benchmark was not performed.

### 2.2 DB-02: Queue Position Using a Window Function

Queue positions are calculated using a CTE and the SQL `ROW_NUMBER()` window function.

The calculation partitions tickets by service and orders waiting tickets by `queued_at` and ticket ID. This provides consistent ordering within each service.

The queue-position helper is also used by the API ticket serializer.

A counting issue was identified during testing: the original comparison included the current ticket in the count before adding one. The comparison was corrected to use a strict earlier-ticket condition.

**Verification performed:**
- Tested the ticket status JSON endpoint.
- Verified that the corrected queue-position calculation returned position 1 for the first waiting ticket in the test queue.
- Retained fallback behavior for tickets that are no longer waiting.

### 2.3 DB-03: Daily and Service-Level Reports

A `queries.py` module was created for reusable database queries.

The daily summary uses a CTE and conditional aggregation with `FILTER` to calculate ticket totals by status and the served percentage.

The service-level summary uses a `LEFT JOIN` so services without tickets for the current day remain included. It also calculates average elapsed time between calling and ticket creation for applicable records.

A scalar subquery was added to the staff dashboard to support the waiting-long indicator.

**Verification performed:**
- Confirmed that the reports page loaded.
- Added a Reports navigation link to the staff dashboard.
- Captured evidence in `docs/week6/evidence/DB-03-reports.png`.

### 2.4 DB-04: Transaction and Concurrency Handling

Queue operations were updated to use database row locks.

The shared `prepare_call_next()` helper in `queue_operations.py` is used by both the staff web route and the API Call Next endpoint.

For a service-specific Call Next operation, the helper locks the service row before checking whether a ticket is already called and selecting the first waiting ticket. This serializes competing Call Next operations for the same service.

Waiting-ticket selection uses `FOR UPDATE SKIP LOCKED`. The selected ticket is updated to `called` and receives a `called_at` timestamp. The caller is responsible for committing the transaction.

**Verification performed:**
- Confirmed that the generated SQL included `FOR UPDATE SKIP LOCKED`.
- Used two independent database transactions to verify that a transaction attempting to select a locked ticket skipped that row.
- Inserted a temporary waiting ticket to verify that the second transaction could select another eligible ticket.
- Tested the web Call Next operation using a temporary service and ticket.
- Verified that the temporary ticket changed to `called`.

The two-transaction test verifies the row-skipping behavior. It was not a simultaneous HTTP-request load test. The service-row lock also means that same-service Call Next requests are serialized before ticket selection.

### 2.5 DB-05: Query Performance and Indexing

A development performance test used 200,000 synthetic ticket records. The synthetic test records were removed after the benchmark.

The queue query was evaluated before and after adding the composite index:

`ix_tickets_service_status_queue`

The index covers:

- `service_id`
- `status`
- `queued_at`
- `id`

The index was added to the SQLAlchemy model and introduced through an Alembic migration.

**Observed query-plan comparison:**

| Measurement | Before index | After index |
|---|---:|---:|
| Execution time | 12.958 ms | 0.048 ms |
| Main plan operation | Bitmap Heap Scan and Sort | Index Scan |
| Shared buffers | 2044 hits | 1 hit, 3 reads |
| Separate sort operation | Present | Not present |

The observed execution-time reduction was approximately 99.63%, or about 270 times faster in this particular comparison.

These figures represent an observed development test, not a comprehensive benchmark. Query execution time can vary with cache state, hardware, database configuration, and data distribution. The test should not be interpreted as a guaranteed production performance improvement.

The migration was applied successfully, and the database revision was verified as:

`d4e5f6a7b8c9 (head)`

Evidence is stored in `docs/week6/evidence/DB-05-comparison.png`.

## 3. REST API Implementation

The REST API is organized under the `/api/v1` prefix using a Flask Blueprint.

The implementation is contained in `api.py`, with shared queue operations in `queue_operations.py` and queue-position logic in `queries.py`.

### 3.1 Implemented Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/services` | Retrieve services |
| GET | `/api/v1/tickets` | Retrieve tickets with filters and pagination |
| GET | `/api/v1/tickets/<ticket_id>` | Retrieve one ticket |
| POST | `/api/v1/tickets` | Create a ticket |
| PATCH | `/api/v1/tickets/<ticket_id>/status` | Update a ticket's status |
| DELETE | `/api/v1/tickets/<ticket_id>` | Delete a ticket |
| POST | `/api/v1/queues/<service_id>/call-next` | Call the next waiting ticket |

Backward-compatible aliases are retained for the earlier PATCH and Call Next URL patterns.

### 3.2 Ticket Validation and Creation

The ticket creation endpoint validates the applicant name, contact number, and service ID.

The name must contain 1–100 characters after trimming whitespace. The contact number must contain 11 ASCII digits and begin with `09`. The service must exist and be active.

The endpoint also checks for an existing active ticket for the same service, case-insensitive name, and contact number.

A successful request creates the ticket and returns HTTP 201 with a `Location` header. Invalid fields return HTTP 422, malformed or unsuitable JSON input returns HTTP 400, and a duplicate active ticket returns HTTP 409.

### 3.3 Ticket Status Updates

The API supports the ticket lifecycle transitions implemented by the application:

- `waiting` to `called`
- `waiting` to `left`
- `called` to `served`
- `called` to `no-show`
- `called` to `waiting` for requeueing

Invalid transitions are rejected with HTTP 409. Invalid status values or request fields are rejected with HTTP 422.

The implementation locks queue-related service rows before processing status changes to coordinate these operations with Call Next.

### 3.4 Deletion and Call Next

The DELETE endpoint removes a ticket and returns HTTP 204 when successful. A repeated request for a ticket that no longer exists returns HTTP 404.

The API Call Next endpoint uses the shared `prepare_call_next()` queue-operation helper. Missing services return HTTP 404, while an already-called ticket or an empty queue returns HTTP 409.

**Successful API Call Next verification:**

A separate test was conducted using an isolated temporary service and waiting ticket to avoid affecting actual applicant queues.

A POST request was sent to:

`/api/v1/queues/4/call-next`

The endpoint returned HTTP 200. The response confirmed that ticket `200016` had changed from `waiting` to `called`, had a populated `called_at` timestamp, and returned `in_line: false`.

The temporary ticket, user, and service were subsequently deleted. Follow-up database queries confirmed that all three temporary records were absent.

### 3.5 Error Responses

API errors use a consistent JSON structure containing:

- `title`
- `status`
- `errors`

The implementation handles API-specific 400, 404, 405, 409, and 422 responses while retaining HTML error handling for ordinary non-API pages.

## 4. API Testing

A Postman collection was created at:

`docs/week6/LicenseQ-Week6-API.postman_collection.json`

API documentation is provided in:

`docs/api.md`

The collection contains 14 requests covering successful requests, validation failures, invalid transitions, missing resources, and routing errors.

The collection was executed using Newman 6.2.3 against the local Flask development server. All 14 requests completed successfully, with 27 assertions passed and zero failures.

The successful API Call Next test was conducted separately using PowerShell's `Invoke-WebRequest` with an isolated temporary service and ticket. It was not part of the 14-request Newman collection run.

### 4.1 Observed Test Results

| Test | Expected result | Observed result |
|---|---|---|
| Retrieve services | 200 OK | Passed |
| Retrieve filtered/paginated tickets | 200 OK | Passed |
| Create a valid ticket | 201 Created | Passed |
| Retrieve created ticket | 200 OK | Passed |
| Create duplicate active ticket | 409 Conflict | Passed |
| Attempt invalid status transition | 409 Conflict | Passed |
| Change waiting ticket to left | 200 OK | Passed |
| Delete created ticket | 204 No Content | Passed |
| Retrieve deleted ticket | 404 Not Found | Passed |
| Submit invalid ticket fields | 422 Unprocessable Content | Passed |
| Retrieve tickets with unknown status | 400 Bad Request | Passed |
| Call Next for nonexistent service | 404 Not Found | Passed |
| Request unknown API route | 404 Not Found | Passed |
| Use unsupported API method | 405 Method Not Allowed | Passed |
| Call Next with an eligible waiting ticket in an isolated test service | 200 OK | Passed (separate PowerShell test) |

The automated Newman run verified the expected response codes and relevant response content for all 14 collection requests. The ticket deletion test also confirmed that a second deletion request returned 404.

### 4.2 Test Data Cleanup

Temporary records created for the performance and API tests were checked and cleaned up where applicable.

The 200,000 synthetic DB-05 tickets and their dedicated test user were removed after benchmarking. The Postman-created test ticket and its associated test user were also removed after testing.

The separate successful API Call Next test used temporary service ID `4`, user ID `15`, and ticket ID `200016`. All three records were removed, and follow-up database queries confirmed that they no longer existed.

The manual Postman test ticket `200021` and its associated test user were also deleted after the test. Follow-up database queries confirmed zero remaining records for both IDs.

Test data was not intended to represent real LTO applicants.

### 4.3 Automated API Testing Using Newman

The LicenseQ Week 6 Postman collection was executed using Newman 6.2.3 against the local Flask development server.

The automated run completed all 14 requests and executed 27 assertions. All assertions passed, with zero failed requests and zero failed test scripts.

**Observed Newman results:**

| Measurement | Result |
|---|---:|
| Iterations | 1 |
| Requests executed | 14 |
| Failed requests | 0 |
| Test scripts | 14 |
| Failed test scripts | 0 |
| Assertions passed | 27 |
| Failed assertions | 0 |
| Total execution time | 1,357 ms |
| Average response time | 13 ms |

The run verified the expected HTTP response codes and response content for ticket retrieval, creation, duplicate prevention, status transitions, deletion, validation, and error handling.

The successful automated run confirms that all 14 requests in the collection passed under the local development environment. It does not establish production readiness or simultaneous multi-user concurrency performance.

The complete Newman test output is preserved in `docs/week6/evidence/API-NEWMAN-01.txt`.

## 5. Documentation and Evidence

The Week 6 implementation includes the following documentation and evidence:

| File | Purpose |
|---|---|
| `docs/week6/plan.md` | Week 6 implementation plan |
| `docs/week6/queries.md` | Database query documentation |
| `docs/api.md` | REST API documentation |
| `docs/week6/LicenseQ-Week6-API.postman_collection.json` | Postman API test collection |
| `docs/week6/evidence/DB-01-three-table-join.png` | JOIN evidence |
| `docs/week6/evidence/DB-03-reports.png` | Reports evidence |
| `docs/week6/evidence/DB-04-concurrency.1.png` | Concurrency test evidence |
| `docs/week6/evidence/DB-04-concurrency.2.png` | Concurrency test evidence |
| `docs/week6/evidence/DB-04-call-next.png` | Call Next evidence |
| `docs/week6/evidence/DB-05-comparison.png` | Query-plan comparison |
| `docs/week6/evidence/API-NEWMAN-01.txt` | Newman automated API test results |
| `docs/week6/demo-plan.md` | Seven-minute demonstration plan |

## 6. Limitations and Recommended Follow-up

The Week 6 implementation was tested in a local development environment. The following items remain outside the scope of the completed verification:

1. A simultaneous HTTP-request concurrency test for competing Call Next requests.
2. Broader repeated performance benchmarks under different cache and workload conditions.
3. Production deployment, authentication, and authorization evaluation.

The successful API Call Next path was verified separately using an isolated temporary service and ticket. However, it was not part of the 14-request Newman collection run.

These limitations should be considered when interpreting the test results. They do not change the successful individual and automated tests documented above.

## 7. Conclusion

Week 6 expanded LicenseQ's database and backend functionality through relational queries, window functions, reporting, transaction-based queue handling, indexing, and REST API development.

The implementation was tested incrementally using the Flask application, PostgreSQL transactions, query plans, automated Newman API testing, and a separate successful API Call Next test.

The Newman collection run completed all 14 requests with 27 assertions passed and zero failures. The observed performance test also showed a substantial improvement after adding the composite queue index.

The resulting system provides a stronger foundation for the academic prototype while leaving broader concurrency, deployment, and security evaluation as future work.
## 8. Declaration of Sources and AI Assistance

### 8.1 Technical References

The following official documentation resources were used as technical references for the technologies and tools involved in the LicenseQ Week 6 implementation:

1. PostgreSQL Global Development Group. *PostgreSQL Documentation.* https://www.postgresql.org/docs/
2. Pallets Projects. *Flask Documentation.* https://flask.palletsprojects.com/en/stable/
3. Pallets Projects. *Flask-SQLAlchemy Documentation.* https://flask-sqlalchemy.readthedocs.io/en/stable/
4. SQLAlchemy Authors. *SQLAlchemy Documentation.* https://docs.sqlalchemy.org/en/20/
5. Postman. *Install and Run Newman.* https://learning.postman.com/docs/collections/using-newman-cli/installing-running-newman

### 8.2 AI Tools Used

**ChatGPT (OpenAI), powered by GPT-6**, was used as an AI-assisted learning and development tool during the Week 6 implementation.

Its assistance included:
- Explaining database queries, JOIN operations, window functions, CTEs, indexing, and transaction handling.
- Providing guidance when troubleshooting Flask, SQLAlchemy, and PostgreSQL implementation issues.
- Assisting with REST API validation, HTTP response handling, and endpoint testing.
- Helping prepare and troubleshoot the Postman collection and Newman automated test execution.
- Assisting with the organization, editing, and proofreading of the Week 6 technical report and documentation.
- Providing guidance for Git commands, commit preparation, and GitHub tagging.

AI-generated suggestions were reviewed and adapted to the existing LicenseQ project. Implementation and test results were checked through the application's development environment, database queries, Postman, Newman, and Git.

The student remains responsible for understanding, explaining, and demonstrating the submitted code and implementation.