import asyncio
from collections.abc import Callable

import httpx
import pytest
from pydantic import ValidationError

from app.clients import parkirin_client

RequestHandler = Callable[[httpx.Request], httpx.Response]


def _mock_parkirin(
    monkeypatch: pytest.MonkeyPatch,
    handler: RequestHandler,
) -> None:
    parkirin_client._CACHE.clear()
    async_client = httpx.AsyncClient
    transport = httpx.MockTransport(handler)

    def create_client(*, timeout: float) -> httpx.AsyncClient:
        return async_client(transport=transport, timeout=timeout)

    monkeypatch.setattr(parkirin_client.httpx, "AsyncClient", create_client)
    monkeypatch.setenv("PARKIRIN_BASE_URL", "https://parkirin.example/api")
    monkeypatch.delenv("PARKIRIN_TIMEOUT", raising=False)
    monkeypatch.delenv("PARKIRIN_CACHE_TTL", raising=False)


def _zone(
    *,
    zone_id: str = "Z-ITB",
    free_slots: int = 5,
) -> dict[str, object]:
    return {
        "zoneId": zone_id,
        "name": "Jl. Ganesha (ITB)",
        "lat": -6.8932,
        "lng": 107.6106,
        "totalSlots": 8,
        "freeSlots": free_slots,
        "occupancyRate": 0.38,
        "tariffPerHour": 2500,
        "currency": "IDR",
        "updatedAt": "2026-11-28T14:43:58.231Z",
        "distanceKm": 0,
    }


def _payload(data: list[dict[str, object]]) -> dict[str, object]:
    return {
        "version": "v1",
        "source": "ParkirIn",
        "data": data,
        "count": len(data),
    }


def test_request_parameters_and_field_mapping(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[httpx.Request] = []
    zone = _zone()

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=_payload([zone]))

    _mock_parkirin(monkeypatch, respond)

    result = asyncio.run(
        parkirin_client.get_nearby_parking(-6.8932, 107.6106, radius_km=2)
    )

    assert len(requests) == 1
    request = requests[0]
    assert request.url.host == "parkirin.example"
    assert request.url.path == "/api/public/availability"
    assert dict(request.url.params) == {
        "near": "-6.8932,107.6106",
        "radiusKm": "2.0",
    }
    assert request.extensions["timeout"]["read"] == 10.0
    assert result.count == 1
    assert result.data[0].model_dump() == {
        "zone_id": "Z-ITB",
        "name": "Jl. Ganesha (ITB)",
        "latitude": -6.8932,
        "longitude": 107.6106,
        "total_slots": 8,
        "free_slots": 5,
        "occupancy_rate": 0.38,
        "tariff_per_hour": 2500,
        "currency": "IDR",
        "updated_at": "2026-11-28T14:43:58.231Z",
        "distance_km": 0,
    }


def test_empty_data_is_a_successful_empty_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_parkirin(
        monkeypatch,
        lambda request: httpx.Response(200, json=_payload([])),
    )

    result = asyncio.run(parkirin_client.get_nearby_parking(-6.89, 107.61))

    assert result.count == 0
    assert result.data == []


@pytest.mark.parametrize(
    ("lat", "lng", "radius_km"),
    [
        (90.1, 0, 2),
        (-90.1, 0, 2),
        (0, 180.1, 2),
        (0, -180.1, 2),
        (float("nan"), 0, 2),
        (0, 0, 0),
        (0, 0, -1),
    ],
)
def test_invalid_coordinates_or_radius_are_rejected(
    monkeypatch: pytest.MonkeyPatch,
    lat: float,
    lng: float,
    radius_km: float,
) -> None:
    requests: list[httpx.Request] = []
    _mock_parkirin(
        monkeypatch,
        lambda request: requests.append(request) or httpx.Response(200, json={}),
    )

    with pytest.raises(ValidationError):
        asyncio.run(parkirin_client.get_nearby_parking(lat, lng, radius_km))

    assert requests == []


def test_timeout_is_reported_as_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def time_out(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("request timed out", request=request)

    _mock_parkirin(monkeypatch, time_out)

    with pytest.raises(
        parkirin_client.ParkirInUnavailableError,
        match="request timed out",
    ):
        asyncio.run(parkirin_client.get_nearby_parking(-6.89, 107.61))


def test_http_error_is_reported_as_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_parkirin(
        monkeypatch,
        lambda request: httpx.Response(503, json={"error": "unavailable"}),
    )

    with pytest.raises(
        parkirin_client.ParkirInUnavailableError,
        match="HTTP 503",
    ):
        asyncio.run(parkirin_client.get_nearby_parking(-6.89, 107.61))


def test_non_json_response_is_reported_as_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_parkirin(
        monkeypatch,
        lambda request: httpx.Response(
            200,
            content=b"not-json",
            headers={"content-type": "application/json"},
        ),
    )

    with pytest.raises(
        parkirin_client.ParkirInUnavailableError,
        match="invalid response",
    ):
        asyncio.run(parkirin_client.get_nearby_parking(-6.89, 107.61))


def test_cache_returns_result_without_repeating_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=_payload([_zone()]))

    _mock_parkirin(monkeypatch, respond)

    first = asyncio.run(parkirin_client.get_nearby_parking(-6.89, 107.61))
    second = asyncio.run(parkirin_client.get_nearby_parking(-6.89, 107.61))

    assert len(requests) == 1
    assert second == first


def test_expired_cache_entry_triggers_a_new_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests: list[httpx.Request] = []
    clock = [100.0]
    monkeypatch.setattr(parkirin_client, "monotonic", lambda: clock[0])

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=_payload([_zone()]))

    _mock_parkirin(monkeypatch, respond)

    asyncio.run(parkirin_client.get_nearby_parking(-6.89, 107.61))
    clock[0] = 144.0
    asyncio.run(parkirin_client.get_nearby_parking(-6.89, 107.61))
    assert len(requests) == 1

    clock[0] = 146.0
    asyncio.run(parkirin_client.get_nearby_parking(-6.89, 107.61))
    assert len(requests) == 2
