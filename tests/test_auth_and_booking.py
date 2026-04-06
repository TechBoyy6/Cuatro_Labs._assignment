import asyncio
from datetime import datetime, timedelta, timezone

import pytest


async def _signup_and_login(client, email: str, password: str, role: str) -> str:
    signup_res = await client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": password, "role": role},
    )
    assert signup_res.status_code == 200

    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200
    return login_res.json()["access_token"]


@pytest.mark.asyncio
async def test_auth_and_booking_lifecycle(client):
    beautician_token = await _signup_and_login(
        client, "beautician@atoma.com", "Password123", "beautician"
    )
    customer_token = await _signup_and_login(
        client, "customer@atoma.com", "Password123", "customer"
    )

    profile_res = await client.put(
        "/api/v1/beauticians/me/profile",
        headers={"Authorization": f"Bearer {beautician_token}"},
        json={
            "full_name": "Sam Expert",
            "bio": "Senior beautician",
            "latitude": 12.91,
            "longitude": 77.60,
        },
    )
    assert profile_res.status_code == 200

    service_res = await client.post(
        "/api/v1/beauticians/me/services",
        headers={"Authorization": f"Bearer {beautician_token}"},
        json={"name": "Facial", "price": 499.0},
    )
    assert service_res.status_code == 200

    removed_availability_res = await client.get(
        "/api/v1/beauticians/me/availability",
        headers={"Authorization": f"Bearer {beautician_token}"},
    )
    assert removed_availability_res.status_code == 404

    catalog_res = await client.get("/api/v1/beauticians/services")
    assert catalog_res.status_code == 200
    assert any(item["name"] == "Facial" for item in catalog_res.json())

    now = datetime.now(timezone.utc)
    start = now.replace(hour=11, minute=0, second=0, microsecond=0)
    if start <= now:
        start = start + timedelta(days=1)
    end = start + timedelta(hours=1)

    precheck_res = await client.get(
        "/api/v1/bookings/availability",
        headers={"Authorization": f"Bearer {customer_token}"},
        params={
            "service_name": "Facial",
            "desired_start": start.isoformat(),
            "desired_end": end.isoformat(),
        },
    )
    assert precheck_res.status_code == 200
    assert precheck_res.json()["available"] is True

    booking_res = await client.post(
        "/api/v1/bookings",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={
            "service_name": "Facial",
            "address": "123 Main St",
            "desired_start": start.isoformat(),
            "desired_end": end.isoformat(),
            "latitude": 12.90,
            "longitude": 77.59,
        },
    )
    assert booking_res.status_code == 200
    booking_id = booking_res.json()["id"]

    availability_res = await client.get(
        "/api/v1/bookings/availability",
        headers={"Authorization": f"Bearer {customer_token}"},
        params={
            "service_name": "Facial",
            "desired_start": start.isoformat(),
            "desired_end": end.isoformat(),
        },
    )
    assert availability_res.status_code == 200
    assert availability_res.json()["available"] is False

    accept_res = await client.patch(
        f"/api/v1/bookings/{booking_id}/status",
        headers={"Authorization": f"Bearer {beautician_token}"},
        json={"status": "accepted", "reason": None},
    )
    assert accept_res.status_code == 200

    progress_res = await client.patch(
        f"/api/v1/bookings/{booking_id}/status",
        headers={"Authorization": f"Bearer {beautician_token}"},
        json={"status": "in_progress", "reason": None},
    )
    assert progress_res.status_code == 200

    complete_res = await client.patch(
        f"/api/v1/bookings/{booking_id}/status",
        headers={"Authorization": f"Bearer {beautician_token}"},
        json={"status": "completed", "reason": None},
    )
    assert complete_res.status_code == 200
    assert complete_res.json()["status"] == "completed"


@pytest.mark.asyncio
async def test_concurrent_booking_prevents_double_booking(client):
    beautician_token = await _signup_and_login(
        client, "b2@atoma.com", "Password123", "beautician"
    )
    customer1_token = await _signup_and_login(
        client, "c1@atoma.com", "Password123", "customer"
    )
    customer2_token = await _signup_and_login(
        client, "c2@atoma.com", "Password123", "customer"
    )

    await client.put(
        "/api/v1/beauticians/me/profile",
        headers={"Authorization": f"Bearer {beautician_token}"},
        json={
            "full_name": "A Pro",
            "bio": "Skilled",
            "latitude": 12.9716,
            "longitude": 77.5946,
        },
    )
    await client.post(
        "/api/v1/beauticians/me/services",
        headers={"Authorization": f"Bearer {beautician_token}"},
        json={"name": "Makeup", "price": 799.0},
    )

    now = datetime.now(timezone.utc)
    start = now.replace(hour=12, minute=0, second=0, microsecond=0)
    if start <= now:
        start = start + timedelta(days=1)
    end = start + timedelta(hours=1)

    payload = {
        "service_name": "Makeup",
        "address": "City Center",
        "desired_start": start.isoformat(),
        "desired_end": end.isoformat(),
        "latitude": 12.97,
        "longitude": 77.59,
    }

    async def create_booking(token: str):
        return await client.post(
            "/api/v1/bookings",
            headers={"Authorization": f"Bearer {token}"},
            json=payload,
        )

    res1, res2 = await asyncio.gather(
        create_booking(customer1_token),
        create_booking(customer2_token),
    )

    status_codes = [res1.status_code, res2.status_code]
    assert status_codes.count(200) == 1
    assert status_codes.count(409) == 1


@pytest.mark.asyncio
async def test_race_condition_no_slot_returns_conflict(client):
    beautician_token = await _signup_and_login(
        client, "race_b@atoma.com", "Password123", "beautician"
    )

    await client.put(
        "/api/v1/beauticians/me/profile",
        headers={"Authorization": f"Bearer {beautician_token}"},
        json={
            "full_name": "Race Beautician",
            "bio": "Only one worker",
            "latitude": 12.9716,
            "longitude": 77.5946,
        },
    )
    await client.post(
        "/api/v1/beauticians/me/services",
        headers={"Authorization": f"Bearer {beautician_token}"},
        json={"name": "Threading", "price": 1000.0},
    )

    customer_tokens = []
    for i in range(8):
        token = await _signup_and_login(
            client, f"race_c{i}@atoma.com", "Password123", "customer"
        )
        customer_tokens.append(token)

    now = datetime.now(timezone.utc)
    start = now.replace(hour=13, minute=0, second=0, microsecond=0)
    if start <= now:
        start = start + timedelta(days=1)
    end = start + timedelta(hours=1)

    prechecks = await asyncio.gather(
        *[
            client.get(
                "/api/v1/bookings/availability",
                headers={"Authorization": f"Bearer {token}"},
                params={
                    "service_name": "Threading",
                    "desired_start": start.isoformat(),
                    "desired_end": end.isoformat(),
                },
            )
            for token in customer_tokens
        ]
    )
    assert all(item.status_code == 200 for item in prechecks)
    assert all(item.json()["available"] is True for item in prechecks)

    payload = {
        "service_name": "Threading",
        "address": "Race Street",
        "desired_start": start.isoformat(),
        "desired_end": end.isoformat(),
        "latitude": 12.97,
        "longitude": 77.59,
    }

    responses = await asyncio.gather(
        *[
            client.post(
                "/api/v1/bookings",
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
            )
            for token in customer_tokens
        ]
    )

    status_codes = [res.status_code for res in responses]
    assert status_codes.count(200) == 1
    assert status_codes.count(409) == len(customer_tokens) - 1

    conflict_payloads = [res.json() for res in responses if res.status_code == 409]
    assert all(item["code"] == "NO_SLOT_AT_COMMIT" for item in conflict_payloads)
