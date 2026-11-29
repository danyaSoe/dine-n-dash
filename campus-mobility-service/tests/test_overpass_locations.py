import asyncio
from collections.abc import Callable

import httpx
import pytest

from app.clients import overpass_client

RequestHandler = Callable[[httpx.Request], httpx.Response]


def _mock_overpass(
    monkeypatch: pytest.MonkeyPatch,
    handler: RequestHandler,
) -> list[httpx.Request]:
    requests: list[httpx.Request] = []
    async_client = httpx.AsyncClient
    transport = httpx.MockTransport(
        lambda request: _record_and_respond(request, requests, handler)
    )

    def create_client(*, timeout: float) -> httpx.AsyncClient:
        return async_client(transport=transport, timeout=timeout)

    monkeypatch.setattr(overpass_client.httpx, "AsyncClient", create_client)
    monkeypatch.setenv(
        "OVERPASS_BASE_URL",
        "https://overpass.example/api/interpreter",
    )
    monkeypatch.setenv("OVERPASS_TIMEOUT_SECONDS", "30")
    monkeypatch.setenv("OVERPASS_CACHE_TTL_SECONDS", "60")
    return requests


def _record_and_respond(
    request: httpx.Request,
    requests: list[httpx.Request],
    handler: RequestHandler,
) -> httpx.Response:
    requests.append(request)
    return handler(request)


def setup_function() -> None:
    overpass_client._CACHE.clear()


def test_query_scopes_named_buildings_to_itb_university_area() -> None:
    query = overpass_client.build_campus_query()

    assert 'area["name"="Institut Teknologi Bandung"]' in query
    assert '["amenity"="university"]' in query
    for element_type in ("node", "way", "relation"):
        assert f'{element_type}["building"]["name"]' in query
    assert "out center tags;" in query


def test_parser_extracts_named_buildings_from_nodes_and_centers() -> None:
    locations = overpass_client.parse_campus_response(
        {
            "elements": [
                {
                    "type": "way",
                    "id": 2,
                    "center": {"lat": -6.89, "lon": 107.61},
                    "tags": {"building": "university", "name": "Gedung B"},
                },
                {
                    "type": "node",
                    "id": 1,
                    "lat": -6.891,
                    "lon": 107.611,
                    "tags": {"building": "yes", "name": "Gedung A"},
                },
                {
                    "type": "relation",
                    "id": 3,
                    "center": {"lat": -6.892, "lon": 107.612},
                    "tags": {"building": "university", "name": "Gedung C"},
                },
            ]
        }
    )

    assert [(location.id, location.name) for location in locations] == [
        ("node/1", "Gedung A"),
        ("way/2", "Gedung B"),
        ("relation/3", "Gedung C"),
    ]
    assert locations[1].latitude == -6.89
    assert locations[1].longitude == 107.61
    assert locations[1].coordinate_source == "OpenStreetMap"


def test_parser_skips_unnamed_invalid_and_duplicate_buildings() -> None:
    locations = overpass_client.parse_campus_response(
        {
            "elements": [
                {
                    "type": "node",
                    "id": 1,
                    "lat": -6.89,
                    "lon": 107.61,
                    "tags": {"building": "yes"},
                },
                {
                    "type": "node",
                    "id": 2,
                    "lat": float("nan"),
                    "lon": 107.61,
                    "tags": {"building": "yes", "name": "Invalid"},
                },
                {
                    "type": "way",
                    "id": 3,
                    "center": {"lat": -6.89, "lon": 107.61},
                    "tags": {"building": "no", "name": "Not a building"},
                },
                {
                    "type": "way",
                    "id": 4,
                    "center": {"lat": -6.89, "lon": 107.61},
                    "tags": {"building": "yes", "name": "First"},
                },
                {
                    "type": "way",
                    "id": 4,
                    "center": {"lat": -6.89, "lon": 107.61},
                    "tags": {"building": "yes", "name": "Duplicate"},
                },
            ]
        }
    )

    assert [(location.id, location.name) for location in locations] == [
        ("way/4", "First")
    ]


def test_request_posts_query_and_caches_building_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "elements": [
            {
                "type": "node",
                "id": 1,
                "lat": -6.89,
                "lon": 107.61,
                "tags": {"building": "yes", "name": "Gedung A"},
            }
        ]
    }
    requests = _mock_overpass(
        monkeypatch,
        lambda _: httpx.Response(200, json=payload),
    )

    first = asyncio.run(overpass_client.get_itb_buildings())
    second = asyncio.run(overpass_client.get_itb_buildings())

    assert first == second
    assert len(requests) == 1
    assert requests[0].method == "POST"
    assert str(requests[0].url) == (
        "https://overpass.example/api/interpreter"
    )
    assert 'area["name"="Institut Teknologi Bandung"]' in (
        requests[0].content.decode()
    )
    assert requests[0].headers["user-agent"] == "Dine-N-Dash/1.0"


def test_request_falls_back_to_secondary_overpass_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "OVERPASS_BASE_URL",
        "https://overpass.primary.example/api/interpreter",
    )
    monkeypatch.setenv(
        "OVERPASS_BASE_URLS",
        "https://overpass.secondary.example/api/interpreter",
    )
    monkeypatch.setenv("OVERPASS_TIMEOUT_SECONDS", "30")
    monkeypatch.setenv("OVERPASS_CACHE_TTL_SECONDS", "60")

    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if "primary" in str(request.url):
            return httpx.Response(502)
        return httpx.Response(
            200,
            json={
                "elements": [
                    {
                        "type": "way",
                        "id": 42,
                        "center": {"lat": -6.891, "lon": 107.611},
                        "tags": {"building": "university", "name": "Labtek V"},
                    }
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    async_client = httpx.AsyncClient

    def create_client(*, timeout: float) -> httpx.AsyncClient:
        return async_client(transport=transport, timeout=timeout)

    monkeypatch.setattr(overpass_client.httpx, "AsyncClient", create_client)

    locations = asyncio.run(overpass_client.get_itb_buildings())

    assert [location.name for location in locations] == ["Labtek V"]
    assert len(requests) == 2
    assert "primary" in str(requests[0].url)
    assert "secondary" in str(requests[1].url)


def test_invalid_overpass_payload_is_reported() -> None:
    with pytest.raises(
        overpass_client.OverpassUnavailableError,
        match="elements array",
    ):
        overpass_client.parse_campus_response({"data": []})
