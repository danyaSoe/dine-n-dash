import asyncio
from collections.abc import Callable

import httpx
import pytest
from pydantic import ValidationError

from app.clients import overpass
from app.schemas import OSMRestaurant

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

    monkeypatch.setattr(overpass.httpx, "AsyncClient", create_client)
    monkeypatch.setenv("OVERPASS_BASE_URL", "https://overpass.example/api/interpreter")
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
    overpass._CACHE.clear()


def test_query_uses_radius_center_and_supported_amenity_tags() -> None:
    query = overpass.build_overpass_query(-6.8915, 107.6107)

    assert "[out:json][timeout:25];" in query
    assert '(around:2000,-6.8915,107.6107);' in query
    for element_type in ("node", "way", "relation"):
        assert f'{element_type}["amenity"~' in query
    assert "restaurant|cafe|fast_food|food_court" in query
    assert "out center tags;" in query


def test_parser_extracts_node_coordinates_and_optional_osm_tags() -> None:
    restaurants = overpass.parse_overpass_response(
        {
            "elements": [
                {
                    "type": "node",
                    "id": 123,
                    "lat": -6.8915,
                    "lon": 107.6107,
                    "tags": {
                        "amenity": "restaurant",
                        "name": "Warung OSM",
                        "cuisine": "indonesian",
                        "opening_hours": "Mo-Su 08:00-20:00",
                        "website": "https://example.test",
                        "phone": "+620000",
                        "addr:street": "Jl. Contoh",
                    },
                }
            ]
        }
    )

    assert restaurants == [
        OSMRestaurant(
            osm_id=123,
            osm_type="node",
            name="Warung OSM",
            lat=-6.8915,
            lon=107.6107,
            amenity="restaurant",
            cuisine="indonesian",
            opening_hours="Mo-Su 08:00-20:00",
            website="https://example.test",
            phone="+620000",
            street="Jl. Contoh",
        )
    ]


def test_parser_uses_center_for_way_and_relation() -> None:
    restaurants = overpass.parse_overpass_response(
        {
            "elements": [
                {
                    "type": "way",
                    "id": 456,
                    "center": {"lat": -6.89, "lon": 107.61},
                    "tags": {"amenity": "cafe", "name": "Kafe Way"},
                },
                {
                    "type": "relation",
                    "id": 789,
                    "center": {"lat": -6.88, "lon": 107.62},
                    "tags": {"amenity": "food_court", "name": "Food Court"},
                },
            ]
        }
    )

    assert [(item.osm_type, item.lat, item.lon) for item in restaurants] == [
        ("way", -6.89, 107.61),
        ("relation", -6.88, 107.62),
    ]


def test_parser_skips_duplicate_missing_coordinate_and_unnamed_objects() -> None:
    payload = {
        "elements": [
            {
                "type": "way",
                "id": 456,
                "center": {"lat": -6.89, "lon": 107.61},
                "tags": {"amenity": "cafe", "name": "Kafe Way"},
            },
            {
                "type": "way",
                "id": 456,
                "center": {"lat": -6.89, "lon": 107.61},
                "tags": {"amenity": "cafe", "name": "Duplicate"},
            },
            {
                "type": "relation",
                "id": 789,
                "tags": {"amenity": "restaurant", "name": "No center"},
            },
            {
                "type": "node",
                "id": 999,
                "lat": -6.89,
                "lon": 107.61,
                "tags": {"amenity": "restaurant"},
            },
        ]
    }

    restaurants = overpass.parse_overpass_response(payload)

    assert len(restaurants) == 1
    assert restaurants[0].name == "Kafe Way"


def test_request_posts_overpass_query_to_configured_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests = _mock_overpass(
        monkeypatch,
        lambda _: httpx.Response(200, json={"elements": []}),
    )

    result = asyncio.run(overpass.get_nearby_restaurants(-6.8915, 107.6107))

    assert result == []
    assert len(requests) == 1
    assert requests[0].method == "POST"
    assert str(requests[0].url) == (
        "https://overpass.example/api/interpreter"
    )
    assert "(around:2000,-6.8915,107.6107);" in requests[0].content.decode()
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
                        "type": "node",
                        "id": 123,
                        "lat": -6.8915,
                        "lon": 107.6107,
                        "tags": {
                            "amenity": "restaurant",
                            "name": "Warung OSM",
                        },
                    }
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    async_client = httpx.AsyncClient

    def create_client(*, timeout: float) -> httpx.AsyncClient:
        return async_client(transport=transport, timeout=timeout)

    monkeypatch.setattr(overpass.httpx, "AsyncClient", create_client)

    restaurants = asyncio.run(
        overpass.get_nearby_restaurants(-6.8915, 107.6107)
    )

    assert [restaurant.name for restaurant in restaurants] == ["Warung OSM"]
    assert len(requests) == 2
    assert "primary" in str(requests[0].url)
    assert "secondary" in str(requests[1].url)


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (
            lambda _: httpx.Response(503),
            "Overpass returned HTTP 503.",
        ),
        (
            lambda _: httpx.Response(
                200,
                content=b"not-json",
                headers={"Content-Type": "application/json"},
            ),
            "Overpass returned invalid JSON.",
        ),
        (
            lambda _: httpx.Response(200, json={"data": []}),
            "Overpass returned an invalid response.",
        ),
    ],
)
def test_request_surfaces_http_and_invalid_response_errors(
    monkeypatch: pytest.MonkeyPatch,
    response: RequestHandler,
    error: str,
) -> None:
    _mock_overpass(monkeypatch, response)

    with pytest.raises(overpass.OverpassUnavailableError, match=error):
        asyncio.run(
            overpass._request_overpass(
                "https://overpass.example/api/interpreter",
                30,
                "[out:json];",
            )
        )


def test_request_surfaces_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def timeout(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    _mock_overpass(monkeypatch, timeout)

    with pytest.raises(
        overpass.OverpassUnavailableError,
        match="Overpass request timed out.",
    ):
        asyncio.run(
            overpass._request_overpass(
                "https://overpass.example/api/interpreter",
                30,
                "[out:json];",
            )
        )


def test_repeated_search_uses_cache_and_returns_independent_models(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requests = _mock_overpass(
        monkeypatch,
        lambda _: httpx.Response(
            200,
            json={
                "elements": [
                    {
                        "type": "node",
                        "id": 123,
                        "lat": -6.8915,
                        "lon": 107.6107,
                        "tags": {"amenity": "restaurant", "name": "Warung OSM"},
                    }
                ]
            },
        ),
    )

    first = asyncio.run(overpass.get_nearby_restaurants(-6.8915, 107.6107))
    first[0].name = "Mutated by caller"
    second = asyncio.run(overpass.get_nearby_restaurants(-6.8915, 107.6107))

    assert len(requests) == 1
    assert second[0].name == "Warung OSM"


@pytest.mark.parametrize(
    ("lat", "lon", "radius_m"),
    [
        (90.1, 0, 2000),
        (0, 180.1, 2000),
        (float("nan"), 0, 2000),
        (0, 0, 0),
    ],
)
def test_search_rejects_invalid_coordinates_or_radius(
    lat: float,
    lon: float,
    radius_m: int,
) -> None:
    with pytest.raises(ValidationError):
        overpass.build_overpass_query(lat, lon, radius_m)
