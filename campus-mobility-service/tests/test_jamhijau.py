import asyncio
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from app.clients import jamhijau_client

RequestHandler = Callable[[httpx.Request], httpx.Response]


def _mock_jamhijau(
    monkeypatch: pytest.MonkeyPatch,
    handler: RequestHandler,
) -> None:
    async_client = httpx.AsyncClient
    transport = httpx.MockTransport(handler)

    def create_client(*, timeout: float) -> httpx.AsyncClient:
        return async_client(transport=transport, timeout=timeout)

    monkeypatch.setattr(jamhijau_client.httpx, "AsyncClient", create_client)
    monkeypatch.setenv("JAMHIJAU_BASE_URL", "https://jamhijau.example/api")
    monkeypatch.delenv("JAMHIJAU_TIMEOUT", raising=False)


def test_request_uses_coordinates_default_profile_and_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[httpx.Request] = []
    payload = {"hours": [{"level": "HIJAU"}]}

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=payload)

    _mock_jamhijau(monkeypatch, respond)

    result = asyncio.run(jamhijau_client.get_environment_risk(-6.8915, 107.6107))

    assert result == payload
    assert len(requests) == 1
    request = requests[0]
    assert request.url.host == "jamhijau.example"
    assert request.url.path == "/api/risk"
    assert dict(request.url.params) == {
        "lat": "-6.8915",
        "lon": "107.6107",
        "profile": "umum",
    }
    assert request.extensions["timeout"]["read"] == 10.0


@pytest.mark.parametrize(
    ("lat", "lon"),
    [(90.1, 0), (-90.1, 0), (0, 180.1), (0, -180.1), (float("nan"), 0)],
)
def test_invalid_coordinates_are_rejected(
    monkeypatch: pytest.MonkeyPatch,
    lat: float,
    lon: float,
) -> None:
    _mock_jamhijau(
        monkeypatch,
        lambda request: httpx.Response(200, json={}),
    )

    with pytest.raises(ValidationError):
        asyncio.run(jamhijau_client.get_environment_risk(lat, lon))


def test_timeout_is_reported_as_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def time_out(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("request timed out", request=request)

    _mock_jamhijau(monkeypatch, time_out)

    with pytest.raises(
        jamhijau_client.JamHijauUnavailableError,
        match="request timed out",
    ):
        asyncio.run(jamhijau_client.get_environment_risk(-6.89, 107.61))


def test_http_error_is_reported_as_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_jamhijau(
        monkeypatch,
        lambda request: httpx.Response(503, json={"error": "unavailable"}),
    )

    with pytest.raises(
        jamhijau_client.JamHijauUnavailableError,
        match="HTTP 503",
    ):
        asyncio.run(jamhijau_client.get_environment_risk(-6.89, 107.61))


def test_invalid_json_is_reported_as_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_jamhijau(
        monkeypatch,
        lambda request: httpx.Response(
            200,
            content=b"not-json",
            headers={"content-type": "application/json"},
        ),
    )

    with pytest.raises(
        jamhijau_client.JamHijauUnavailableError,
        match="invalid JSON",
    ):
        asyncio.run(jamhijau_client.get_environment_risk(-6.89, 107.61))


def test_unknown_response_shape_is_passed_through(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload: dict[str, Any] = {"futureField": {"unrecognized": True}}
    _mock_jamhijau(
        monkeypatch,
        lambda request: httpx.Response(200, json=payload),
    )

    result = asyncio.run(jamhijau_client.get_environment_risk(-6.89, 107.61))

    assert result == payload


def test_custom_profile_is_forwarded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={})

    _mock_jamhijau(monkeypatch, respond)

    asyncio.run(jamhijau_client.get_environment_risk(-6.89, 107.61, profile="asma"))

    assert requests[0].url.params["profile"] == "asma"
