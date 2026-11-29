from app.clients.overpass_client import OverpassUnavailableError
from fastapi.testclient import TestClient

from app.main import app
from app.schemas import Location

client = TestClient(app)


def test_list_locations_returns_overpass_buildings(
    monkeypatch,
) -> None:
    async def get_buildings() -> list[Location]:
        return [
            Location(
                id="way/119419735",
                name="Labtek V",
                latitude=-6.8905889,
                longitude=107.6097841,
                coordinate_source="OpenStreetMap",
            )
        ]

    monkeypatch.setattr("app.main.get_itb_buildings", get_buildings)
    response = client.get("/locations")

    assert response.status_code == 200
    body = response.json()
    assert body["data_source"] == "openstreetmap"
    assert body["attribution"] == "© OpenStreetMap contributors"
    assert body["locations"] == [{
        "id": "way/119419735",
        "name": "Labtek V",
        "latitude": -6.8905889,
        "longitude": 107.6097841,
        "coordinate_source": "OpenStreetMap",
    }]


def test_overpass_failure_is_reported_for_locations(monkeypatch) -> None:
    async def get_buildings() -> list[Location]:
        raise OverpassUnavailableError("Overpass request timed out.")

    monkeypatch.setattr("app.main.get_itb_buildings", get_buildings)

    response = client.get("/locations")

    assert response.status_code == 502
    assert response.json()["detail"] == "Overpass request timed out."


def test_estimate_known_route_returns_minutes() -> None:
    response = client.get(
        "/routes/estimate",
        params={"origin": "Labtek V", "destination": "Warung A"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "data_source": "sample",
        "origin": "Labtek V",
        "destination": "Warung A",
        "walking_minutes": 7,
    }


def test_estimate_route_is_available_in_both_directions() -> None:
    response = client.get(
        "/routes/estimate",
        params={"origin": "Warung A", "destination": "Labtek V"},
    )

    assert response.status_code == 200
    assert response.json()["walking_minutes"] == 7


def test_same_known_location_has_zero_walking_minutes() -> None:
    response = client.get(
        "/routes/estimate",
        params={"origin": "Labtek V", "destination": "Labtek V"},
    )

    assert response.status_code == 200
    assert response.json()["walking_minutes"] == 0


def test_coordinate_route_uses_straight_line_walking_estimate() -> None:
    response = client.get(
        "/routes/estimate",
        params={
            "origin": "Gedung A",
            "destination": "Gedung B",
            "origin_lat": -6.89,
            "origin_lon": 107.61,
            "destination_lat": -6.89,
            "destination_lon": 107.611,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["data_source"] == "coordinate_estimate"
    assert body["walking_speed_kmh"] == 4.5
    assert body["distance_km"] > 0
    assert body["walking_minutes"] >= 1


def test_coordinate_route_rejects_partial_coordinates() -> None:
    response = client.get(
        "/routes/estimate",
        params={
            "origin": "Gedung A",
            "destination": "Gedung B",
            "origin_lat": -6.89,
        },
    )

    assert response.status_code == 422


def test_unknown_location_returns_clear_not_found_error() -> None:
    response = client.get(
        "/routes/estimate",
        params={"origin": "Unknown Building", "destination": "Labtek V"},
    )

    assert response.status_code == 404
    assert "Unknown location(s): Unknown Building." in response.json()["detail"]


def test_known_locations_without_sample_route_return_clear_error() -> None:
    response = client.get(
        "/routes/estimate",
        params={"origin": "Warung A", "destination": "Warung B"},
    )

    assert response.status_code == 404
    assert "No sample walking route is available" in response.json()["detail"]


def test_blank_location_is_rejected() -> None:
    response = client.get(
        "/routes/estimate",
        params={"origin": "   ", "destination": "Labtek V"},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Origin and destination must not be blank."


def test_health_check_remains_available() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "campus-mobility-service",
    }
