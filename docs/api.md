# LicenseQ REST API Documentation

## 1. Overview

The LicenseQ REST API provides JSON-based access to queue services and ticket operations.

**Base URL (local development):**

`http://127.0.0.1:5000/api/v1`

**API version:** v1

**Data format:** JSON

Requests containing a JSON body should use:

`Content-Type: application/json`

## 2. Available Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/services` | Retrieve active queue services |
| GET | `/tickets` | Retrieve tickets with filtering and pagination |
| GET | `/tickets/{ticket_id}` | Retrieve a specific ticket |
| POST | `/tickets` | Create a new queue ticket |
| PATCH | `/tickets/{ticket_id}/status` | Update a ticket's status |
| DELETE | `/tickets/{ticket_id}` | Delete a ticket |
| POST | `/queues/{service_id}/call-next` | Call the first waiting ticket in a service queue |

The following backward-compatible aliases are also supported:

| Method | Alias |
|---|---|
| PATCH | `/tickets/{ticket_id}` |
| POST | `/services/{service_id}/call-next` |

Both aliases perform the same operations as their corresponding planned endpoints.

## 3. Endpoint Details

### 3.1 Retrieve Active Services

**GET** `/services`

Returns all active queue services, ordered by service name.

Example request:

`GET /api/v1/services`

Example response:

```json
[
  {
    "id": 1,
    "name": "Application and Testing",
    "avg_minutes": 30
  },
  {
    "id": 2,
    "name": "Printed-Card Collection",
    "avg_minutes": 5
  }
]
```

The example values illustrate the response structure.

### 3.2 Retrieve Tickets

**GET** `/tickets`

Returns tickets matching the selected status and optional service filter.

**Query parameters:**

| Parameter | Description | Default |
|---|---|---|
| `status` | Ticket status filter | `waiting` |
| `service_id` | Filter by service ID | No filter |
| `limit` | Maximum number of results (1–100) | `20` |
| `offset` | Number of results to skip | `0` |

Supported statuses:

- `waiting`
- `called`
- `served`
- `no-show`
- `left`

Example request:

`GET /api/v1/tickets?status=waiting&service_id=1&limit=20&offset=0`

Example response:

```json
{
  "items": [
    {
      "id": 200010,
      "status": "waiting",
      "service_id": 1,
      "service": "Application and Testing",
      "position": 1,
      "in_line": true,
      "created_at": "2026-12-01T15:17:45.700206+00:00",
      "called_at": null
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

The example ticket ID and timestamp are illustrative.

### 3.3 Retrieve a Specific Ticket

**GET** `/tickets/{ticket_id}`

Returns the details and current queue position of a specific ticket.

Example request:

`GET /api/v1/tickets/200010`

Example response:

```json
{
  "id": 200010,
  "status": "waiting",
  "service_id": 1,
  "service": "Application and Testing",
  "position": 1,
  "in_line": true,
  "created_at": "2026-12-01T15:17:45.700206+00:00",
  "called_at": null
}
```

The `position` field represents the ticket's position among waiting tickets. The `in_line` field indicates whether the ticket is still waiting in the queue.

### 3.4 Create a Ticket

**POST** `/tickets`

Creates a new ticket for an active service.

**Request body:**

```json
{
  "name": "Juan Dela Cruz",
  "contact_number": "09123456789",
  "service_id": 1
}
```

**Validation requirements:**

- `name` is required and must contain 1–100 characters after trimming whitespace.
- `contact_number` must contain exactly 11 ASCII digits and start with `09`.
- `service_id` must be an integer referring to an existing active service.
- A person cannot have another active ticket for the same service using the same name and contact number.

**Successful response:** `201 Created`

The response contains the created ticket's JSON representation. A `Location` header provides the URL of the new ticket resource.

Possible errors:

- `400 Bad Request` – Request body is not a valid JSON object.
- `409 Conflict` – The person already has an active ticket for that service.
- `422 Unprocessable Entity` – One or more fields failed validation.

### 3.5 Update Ticket Status

**PATCH** `/tickets/{ticket_id}/status`

Updates a ticket according to the permitted queue transitions.

**Request body example:**

```json
{
  "status": "called"
}
```

**Permitted transitions:**

| Current status | New status | Result |
|---|---|---|
| waiting | called | Calls the first waiting ticket if no other ticket is currently called |
| waiting | left | Marks the ticket as left |
| called | served | Marks the ticket as served |
| called | no-show | Marks the ticket as a no-show |
| called | waiting | Returns the ticket to the waiting queue |

When a ticket is requeued, its queue timestamp is updated and its previous `called_at` and `served_at` values are cleared.

The API prevents calling a ticket if another ticket is already called in the same service or if the selected ticket is not first in line.

**Successful response:** `200 OK`

Returns the updated ticket.

Possible errors:

- `400 Bad Request` – Request body is not a JSON object.
- `404 Not Found` – Ticket does not exist.
- `409 Conflict` – Requested status transition is not permitted or queue conditions prevent the operation.
- `422 Unprocessable Entity` – Invalid or missing ticket status.

The backward-compatible endpoint `/tickets/{ticket_id}` also supports this operation.

### 3.6 Delete a Ticket

**DELETE** `/tickets/{ticket_id}`

Permanently deletes the specified ticket.

Example request:

`DELETE /api/v1/tickets/200010`

Successful response:

`204 No Content`

The response contains no body.

Possible errors:

- `404 Not Found` – Ticket does not exist.
- `409 Conflict` – The ticket could not be deleted because of a database constraint.

### 3.7 Call Next Ticket

**POST** `/queues/{service_id}/call-next`

Calls the first waiting ticket in the specified service queue.

Example request:

`POST /api/v1/queues/1/call-next`

No request body is required.

**Successful response:** `200 OK`

Returns the ticket that was called.

Possible errors:

- `404 Not Found` – Service does not exist.
- `409 Conflict` – A ticket is already called or no waiting tickets are available.

The operation uses the same concurrency-safe queue operation as the staff dashboard.

The backward-compatible endpoint `/services/{service_id}/call-next` also supports this operation.

## 4. Error Response Format

API errors use a consistent JSON structure.

Example:

```json
{
  "title": "Invalid ticket.",
  "status": 422,
  "errors": {
    "contact_number": "Enter an 11-digit mobile number starting with 09."
  }
}
```

| HTTP status | Meaning |
|---|---|
| 400 | Bad Request |
| 404 | Resource or API route not found |
| 405 | HTTP method not allowed |
| 409 | Conflict |
| 422 | Validation error |
| 500 | Internal server error |

The `errors` object contains field-specific validation details when applicable. It may be empty for other errors.

Non-API application pages retain their normal HTML error responses.

## 5. Ticket Status and Queue Behavior

LicenseQ uses five ticket statuses:

| Status | Meaning |
|---|---|
| waiting | Ticket is waiting for service |
| called | Ticket has been called by staff |
| served | Applicant has been served |
| no-show | Applicant did not respond when called |
| left | Applicant left the queue |

Queue positions are calculated using waiting tickets within the same service. Tickets that are no longer waiting are not considered in line.

## 6. API Testing

The API can be tested using Postman or PowerShell.

For local development, use:

`http://127.0.0.1:5000/api/v1`

Recommended tests include:

1. Retrieve active services.
2. Retrieve tickets using status and service filters.
3. Retrieve an existing ticket.
4. Create a ticket using valid data.
5. Attempt to create a duplicate active ticket.
6. Submit invalid ticket data.
7. Update a ticket using permitted status transitions.
8. Attempt an invalid status transition.
9. Delete an existing ticket.
10. Attempt to delete a nonexistent ticket.
11. Call the next waiting ticket.
12. Attempt to call next when the service does not exist or has no waiting tickets.
13. Test unknown API routes and unsupported HTTP methods.

Tests should use development records rather than real applicant information.

## 7. Scope and Limitations

The LicenseQ API is an academic prototype developed for the LTO Tubod queue-management project.

It supports queue-service retrieval, ticket creation, ticket lookup, ticket status updates, deletion, and calling the next waiting ticket.

It does not replace official LTO systems and does not implement official licensing decisions, payments, examinations, biometrics, or license-card printing.
