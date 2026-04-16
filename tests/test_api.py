from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

# Ensure mock GPIO before app import creates devices
os.environ.setdefault("USE_MOCK_GPIO", "1")

from power_alerter.app import app  # noqa: E402


@pytest.fixture()
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True}


def test_status_shape(client: TestClient) -> None:
    r = client.get("/status")
    assert r.status_code == 200
    data = r.json()
    for key in ("a_ok", "b_ok", "state", "raw_a", "raw_b", "last_transition", "last_alert", "uptime_s"):
        assert key in data


def test_root_plain_text(client: TestClient) -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "state=" in r.text
