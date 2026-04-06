import argparse
import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import httpx


@dataclass
class Config:
    base_url: str
    concurrency: int
    service_name: str
    hour_utc: int


async def request_json(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    token: str | None = None,
    **kwargs,
):
    headers = kwargs.pop("headers", {})
    if token:
        headers["Authorization"] = f"Bearer {token}"
    response = await client.request(method, path, headers=headers, **kwargs)
    payload = None
    if response.text:
        try:
            payload = response.json()
        except Exception:
            payload = response.text
    return response.status_code, payload


async def signup_or_login(
    client: httpx.AsyncClient, email: str, password: str, role: str
) -> str:
    signup_status, _ = await request_json(
        client,
        "POST",
        "/auth/signup",
        json={"email": email, "password": password, "role": role},
    )
    if signup_status not in (200, 409):
        raise RuntimeError(f"Signup failed for {email}: {signup_status}")

    login_status, login_payload = await request_json(
        client,
        "POST",
        "/auth/login",
        json={"email": email, "password": password},
    )
    if login_status != 200 or not isinstance(login_payload, dict):
        raise RuntimeError(f"Login failed for {email}: {login_status} {login_payload}")
    token = login_payload.get("access_token")
    if not token:
        raise RuntimeError(f"No token returned for {email}")
    return token


def booking_window(hour_utc: int) -> tuple[datetime, datetime]:
    now = datetime.now(timezone.utc)
    start = now.replace(hour=hour_utc, minute=0, second=0, microsecond=0)
    if start <= now:
        start = start + timedelta(days=1)
    end = start + timedelta(hours=1)
    return start, end


async def main(cfg: Config) -> None:
    async with httpx.AsyncClient(base_url=cfg.base_url, timeout=30.0) as client:
        beautician_email = "race_script_beautician@atoma.com"
        beautician_token = await signup_or_login(
            client, beautician_email, "Password123", "beautician"
        )

        status, payload = await request_json(
            client,
            "PUT",
            "/beauticians/me/profile",
            token=beautician_token,
            json={
                "full_name": "Race Script Beautician",
                "bio": "Race testing profile",
                "latitude": 12.9716,
                "longitude": 77.5946,
            },
        )
        if status != 200:
            raise RuntimeError(f"Profile setup failed: {status} {payload}")

        status, payload = await request_json(
            client,
            "POST",
            "/beauticians/me/services",
            token=beautician_token,
            json={"name": cfg.service_name, "price": 999.0},
        )
        if status not in (200, 409):
            raise RuntimeError(f"Service setup failed: {status} {payload}")

        customer_tokens: list[str] = []
        for i in range(cfg.concurrency):
            email = f"race_script_customer_{i}@atoma.com"
            token = await signup_or_login(client, email, "Password123", "customer")
            customer_tokens.append(token)

        start, end = booking_window(cfg.hour_utc)
        params = {
            "service_name": cfg.service_name,
            "desired_start": start.isoformat(),
            "desired_end": end.isoformat(),
        }
        payload = {
            "service_name": cfg.service_name,
            "address": "Race Script Address",
            "desired_start": start.isoformat(),
            "desired_end": end.isoformat(),
            "latitude": 12.9700,
            "longitude": 77.5900,
        }

        prechecks = await asyncio.gather(
            *[
                request_json(
                    client,
                    "GET",
                    "/bookings/availability",
                    token=token,
                    params=params,
                )
                for token in customer_tokens
            ]
        )
        precheck_available = sum(
            1
            for status, data in prechecks
            if status == 200
            and isinstance(data, dict)
            and data.get("available") is True
        )

        responses = await asyncio.gather(
            *[
                request_json(
                    client,
                    "POST",
                    "/bookings",
                    token=token,
                    json=payload,
                )
                for token in customer_tokens
            ]
        )

        success = [item for item in responses if item[0] == 200]
        conflicts = [item for item in responses if item[0] == 409]
        others = [item for item in responses if item[0] not in (200, 409)]

        print("=== Race Check Summary ===")
        print(f"Base URL: {cfg.base_url}")
        print(f"Service: {cfg.service_name}")
        print(f"Window: {start.isoformat()} -> {end.isoformat()}")
        print(f"Concurrency: {cfg.concurrency}")
        print(f"Precheck available count: {precheck_available}/{cfg.concurrency}")
        print(f"Booking success count: {len(success)}")
        print(f"Booking conflict count: {len(conflicts)}")
        print(f"Other status count: {len(others)}")

        if success:
            print("\nSuccessful booking payload:")
            print(success[0][1])

        if conflicts:
            first_conflict = conflicts[0][1]
            print("\nSample conflict payload:")
            print(first_conflict)

        if others:
            print("\nUnexpected responses:")
            for item in others[:5]:
                print(item)


def parse_args() -> Config:
    parser = argparse.ArgumentParser(
        description="Race-condition checker for Atoma booking endpoint"
    )
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8000/api/v1",
        help="Base API URL",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=20,
        help="Number of concurrent customer booking requests",
    )
    parser.add_argument(
        "--service-name",
        default="RaceService",
        help="Service name used for race test",
    )
    parser.add_argument(
        "--hour-utc",
        type=int,
        default=13,
        help="UTC hour to target booking slot (10-16 recommended)",
    )
    args = parser.parse_args()
    return Config(
        base_url=args.base_url.rstrip("/"),
        concurrency=args.concurrency,
        service_name=args.service_name,
        hour_utc=args.hour_utc,
    )


if __name__ == "__main__":
    asyncio.run(main(parse_args()))
