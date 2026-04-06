# Atoma Booking Backend

Production-style FastAPI backend for a beautician home-service platform.

## Features

- JWT auth for customer, beautician, and admin roles.
- Beautician profile, services, and location APIs.
- Booking creation with nearest beautician assignment.
- Booking lifecycle: requested, accepted, in_progress, completed, cancelled.
- Admin booking listing and filtering APIs.
- Concurrency-safe slot reservation to prevent double booking.

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Test

```bash
pytest -q
```

## Streamlit UI

```bash
streamlit run streamlit_app.py
```

- Set backend base URL in sidebar (default `http://127.0.0.1:8000/api/v1`).
- Login in the Authentication tab; token is saved in session sidebar.
- Use Beautician, Bookings, and Admin tabs to exercise APIs quickly.
- Booking tab can load `/beauticians/services` catalog to avoid service-name mismatch.
- Booking tab includes `Check Availability` which calls `/bookings/availability` before creating a booking.

## Race condition check script

Use this script to simulate high-concurrency booking attempts for a single service/time window:

```bash
py scripts/race_check.py --base-url http://127.0.0.1:8000/api/v1 --concurrency 20 --service-name RaceService --hour-utc 13
```

Expected behavior for one beautician: one booking success (`200`) and the rest conflicts (`409` / `NO_SLOT_AT_COMMIT`).

## Notes

- Defaults to SQLite (`sqlite+aiosqlite:///./atoma.db`).
- Set `DATABASE_URL` for PostgreSQL in production.
- Configure `JWT_SECRET` before production deployment.
- Booking does not require pre-created beautician availability; active beauticians are considered available during working hours (`10:00-17:00`) by default.
