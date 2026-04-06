# Plan: Atoma Beautician Booking Backend

> Source PRD: Atoma backend PRD (conversation draft, 2026-04-06)

## Architectural decisions

Durable decisions that apply across all phases:

- **Architecture style**: Clean architecture with API, application/use-case, domain, and infrastructure layers.
- **Routes**: Versioned REST under `/api/v1` with route groups for `auth`, `beauticians`, `bookings`, and `admin`.
- **Auth and access**: JWT access tokens; role-based authorization for `customer`, `beautician`, and `admin`.
- **Schema shape**: Core tables for users, beautician profiles, service catalog, availability slots, bookings, and booking events.
- **Booking model**: Lifecycle states are `REQUESTED`, `ACCEPTED`, `IN_PROGRESS`, `COMPLETED`, `CANCELLED` with explicit transition rules.
- **Assignment model**: Nearest-available beautician assignment based on location + availability + active booking conflict checks.
- **Concurrency model**: Transactional booking assignment with DB locking/constraints to prevent double booking.
- **Storage**: SQLAlchemy ORM with PostgreSQL as production target; SQLite support for local development.
- **Cross-cutting concerns**: Async-first APIs, structured logging, centralized error handling, and migration-managed schema evolution.

---

## Phase 1: Identity and access baseline

**User stories**: 1, 2, 3, 4, 26

### What to build

Deliver a complete authentication slice: user and beautician signup/login, JWT token issuance, and protected endpoints that enforce role-specific access checks.

### Acceptance criteria

- [ ] Customer and beautician signup endpoints create accounts with hashed passwords.
- [ ] Login endpoints return valid JWT tokens and reject invalid credentials.
- [ ] Protected routes deny missing/invalid tokens and unauthorized roles.
- [ ] Error responses for auth failures follow a consistent API error shape.

---

## Phase 2: Beautician profile and availability setup

**User stories**: 5, 6, 7

### What to build

Enable beauticians to fully onboard for matching: manage profile, define offered services and pricing, publish availability slots, and update service location.

### Acceptance criteria

- [ ] Beautician can create and update professional profile data.
- [ ] Beautician can add/edit service offerings with price metadata.
- [ ] Beautician can create/update availability slots with validation against invalid windows.
- [ ] Beautician can update location used by assignment logic.

---

## Phase 3: Booking request and auto-assignment

**User stories**: 8, 9, 10, 20

### What to build

Provide an end-to-end booking request flow where customers submit service/time/address and receive a booking in `REQUESTED` state with deterministic nearest-available beautician assignment.

### Acceptance criteria

- [ ] Customer can create a booking request with required service and schedule details.
- [ ] System assigns the nearest eligible beautician or returns a clear no-availability response.
- [ ] New bookings are persisted with `REQUESTED` status and linked assignment metadata.
- [ ] Customer can fetch booking details and current status.

---

## Phase 4: Booking lifecycle execution rules

**User stories**: 11, 12, 13, 14, 15

### What to build

Implement complete booking state progression and cancellation behavior with actor-based permission checks and strict transition validation.

### Acceptance criteria

- [ ] Beautician can accept/reject as allowed by policy.
- [ ] Beautician can move accepted bookings to `IN_PROGRESS` and then `COMPLETED`.
- [ ] Customer and beautician cancellations are allowed only under defined policy rules.
- [ ] Invalid transitions are blocked with standardized domain errors.

---

## Phase 5: Admin booking operations and filtering

**User stories**: 16, 17, 18

### What to build

Ship admin-facing booking read APIs with robust filtering and lifecycle visibility to support operations and audit use cases.

### Acceptance criteria

- [ ] Admin can list bookings with pagination.
- [ ] Admin can filter by status, date range, customer, beautician, and location facets.
- [ ] Admin can inspect booking state history/events for auditability.
- [ ] Non-admin roles are denied access to admin booking endpoints.

---

## Phase 6: Concurrency safety and traffic resilience

**User stories**: 19, 23, 27

### What to build

Harden booking assignment against race conditions under high concurrency through transactional locking/constraints and validate correctness using parallel request simulation.

### Acceptance criteria

- [ ] Concurrent overlapping booking requests do not double-book a beautician.
- [ ] Assignment and booking persistence happen atomically within a transaction boundary.
- [ ] Lock/constraint contention failures are handled predictably (retry or clear conflict response).
- [ ] Concurrency tests demonstrate correctness under burst traffic.

---

## Phase 7: Platform hardening (errors, logs, operations)

**User stories**: 21, 22, 24, 25, 28

### What to build

Finalize production readiness with standardized exception mapping, structured observability, environment-driven configuration, and deployment-health capabilities.

### Acceptance criteria

- [ ] Global exception handling returns consistent machine-readable error payloads.
- [ ] Structured logs include request correlation and key actor/booking identifiers.
- [ ] Config is environment-based for DB, JWT, and runtime settings.
- [ ] Health/readiness endpoints and migration workflow are available for operations.
