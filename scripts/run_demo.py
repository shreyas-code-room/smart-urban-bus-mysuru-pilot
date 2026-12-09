"""Run all 5 Conference Demo scenarios sequentially against a running backend."""
from __future__ import annotations

import os
import time
import httpx

API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")


def main() -> None:
    with httpx.Client(timeout=15.0) as client:
        login = client.post(
            f"{API_BASE}/api/auth/login",
            json={"email": "admin@mysurusmartbus.in", "password": "Admin@123"},
        )
        login.raise_for_status()
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        scenarios = [
            "SCENARIO_1_NORMAL",
            "SCENARIO_2_CONGESTION",
            "SCENARIO_3_BLOCKAGE",
            "SCENARIO_4_RECOVERY",
            "SCENARIO_5_GPS_STALE",
        ]
        for sc in scenarios:
            print(f"Triggering {sc}...")
            res = client.post(
                f"{API_BASE}/api/admin/simulations/scenario",
                headers=headers,
                json={"scenario_id": sc, "bus_code": "MY-102"},
            )
            res.raise_for_status()
            print(" ->", res.json())
            time.sleep(2)


if __name__ == "__main__":
    main()
