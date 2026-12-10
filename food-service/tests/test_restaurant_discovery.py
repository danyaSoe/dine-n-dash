from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

import app.main as food_main
from app.clients.overpass import OverpassUnavailableError
from app.schemas import OSMRestaurant

client = TestClient(food_main.app)


def _restaurant() -> OSMRestaurant:
    return OSMRestaurant(
        osm_id=123,
        osm_type="node",
        name="Warung OSM",
        lat=-6.8915,
        lon=107.6107,
        amenity="restaurant",
        cuisine="indonesian",
    )


def test_discovery_uses_selected_coordinates_and_returns_osm_attribution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_get_nearby_restaurants = AsyncMock(return_value=[_restaurant()])
    monkeypatch.setattr(
        food_main,
        "get_nearby_restaurants",
        fake_get_nearby_restaurants,
    )

    response = client.get(
        "/restaurants/discover",
        params={"lat": -6.8915, "lon": 107.6107, "radius_m": 1500},
    )

    assert response.status_code == 200
    body = response.json()
    fake_get_nearby_restaurants.assert_awaited_once_with(-6.8915, 107.6107, 1500)
    assert body["data_source"] == "openstreetmap"
    assert body["attribution"] == "© OpenStreetMap contributors"
    assert body["center"] == {"lat": -6.8915, "lon": 107.6107}
    assert body["radius_m"] == 1500
    assert body["restaurants"][0]["osm_id"] == 123
    assert body["restaurants"][0]["name"] == "Warung OSM"


def test_discovery_returns_empty_list_when_overpass_has_no_matches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_get_nearby_restaurants = AsyncMock(return_value=[])
    monkeypatch.setattr(
        food_main,
        "get_nearby_restaurants",
        fake_get_nearby_restaurants,
    )

    response = client.get(
        "/restaurants/discover",
        params={"lat": -6.8915, "lon": 107.6107},
    )

    assert response.status_code == 200
    fake_get_nearby_restaurants.assert_awaited_once_with(-6.8915, 107.6107, 1500)
    assert response.json()["restaurants"] == []
    assert response.json()["radius_m"] == 1500


def test_discovery_returns_bad_gateway_when_overpass_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fail_get_nearby_restaurants = AsyncMock(
        side_effect=OverpassUnavailableError("Overpass request timed out.")
    )
    monkeypatch.setattr(
        food_main,
        "get_nearby_restaurants",
        fail_get_nearby_restaurants,
    )

    response = client.get(
        "/restaurants/discover",
        params={"lat": -6.8915, "lon": 107.6107},
    )

    assert response.status_code == 502
    assert response.json()["detail"] == "Overpass request timed out."


@pytest.mark.parametrize(
    ("params", "status_code"),
    [
        ({"lat": 90.1, "lon": 0}, 422),
        ({"lat": 0, "lon": -180.1}, 422),
        ({"lat": 0, "lon": 0, "radius_m": 0}, 422),
        ({"lat": 0, "lon": 0, "radius_m": 10001}, 422),
        ({"lon": 0}, 422),
    ],
)
def test_discovery_rejects_invalid_search_parameters(
    params: dict[str, float | int],
    status_code: int,
) -> None:
    response = client.get("/restaurants/discover", params=params)

    assert response.status_code == status_code


def test_sample_restaurant_detail_still_works() -> None:
    response = client.get("/restaurants/R001")

    assert response.status_code == 200
    assert response.json()["restaurant"]["name"] == "Warung A"
