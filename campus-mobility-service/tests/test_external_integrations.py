from fastapi.testclient import TestClient
import pytest

from app import main
from app.clients.jamhijau_client import JamHijauUnavailableError
from app.clients.parkirin_client import (
    ParkirInUnavailableError,
    _ParkirInResponse,
)

client = TestClient(main.app)


def _parkir_payload() -> _ParkirInResponse:
    return _ParkirInResponse.model_validate(
        {
            "version": "v1",
            "source": "ParkirIn",
            "count": 1,
            "data": [
                {
                    "zoneId": "Z-ITB",
                    "name": "Jl. Ganesha (ITB)",
                    "lat": -6.8932,
                    "lng": 107.6106,
                    "totalSlots": 8,
                    "freeSlots": 5,
                    "occupancyRate": 0.38,
                    "tariffPerHour": 2500,
                    "currency": "IDR",
                    "updatedAt": "2026-11-28T14:43:58.231Z",
                    "distanceKm": 0,
                }
            ],
        }
    )


def test_environment_risk_endpoint_passes_configured_profile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[float, float, str]] = []

    async def get_risk(
        lat: float,
        lon: float,
        profile: str = "umum",
    ) -> dict[str, object]:
        calls.append((lat, lon, profile))
        return {"unknownUpstreamField": True}

    monkeypatch.setenv("JAMHIJAU_DEFAULT_PROFILE", "asma")
    monkeypatch.setattr(main, "get_environment_risk", get_risk)

    response = client.get(
        "/external/environment-risk",
        params={"lat": -6.89, "lon": 107.61},
    )

    assert response.status_code == 200
    assert response.json() == {
        "source": "JamHijau",
        "status": "success",
        "data": {"unknownUpstreamField": True},
        "error": None,
    }
    assert calls == [(-6.89, 107.61, "asma")]


def test_environment_risk_failure_has_unavailable_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def get_risk(
        lat: float,
        lon: float,
        profile: str = "umum",
    ) -> dict[str, object]:
        del lat, lon, profile
        raise JamHijauUnavailableError("JamHijau request timed out.")

    monkeypatch.setattr(main, "get_environment_risk", get_risk)

    response = client.get(
        "/external/environment-risk",
        params={"lat": -6.89, "lon": 107.61},
    )

    assert response.status_code == 200
    assert response.json() == {
        "source": "JamHijau",
        "status": "unavailable",
        "data": None,
        "error": "JamHijau request timed out.",
    }


def test_parking_endpoint_maps_success_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[float, float, float]] = []

    async def get_parking(
        lat: float,
        lng: float,
        radius_km: float = 2,
    ) -> _ParkirInResponse:
        calls.append((lat, lng, radius_km))
        return _parkir_payload()

    monkeypatch.setattr(main, "get_nearby_parking", get_parking)

    response = client.get(
        "/external/parking-availability",
        params={"lat": -6.8932, "lng": 107.6106, "radius_km": 3},
    )

    assert response.status_code == 200
    assert response.json() == {
        "source": "ParkirIn",
        "status": "success",
        "count": 1,
        "data": [
            {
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
        ],
        "error": None,
    }
    assert calls == [(-6.8932, 107.6106, 3)]


def test_parking_failure_has_unavailable_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def get_parking(
        lat: float,
        lng: float,
        radius_km: float = 2,
    ) -> _ParkirInResponse:
        del lat, lng, radius_km
        raise ParkirInUnavailableError("ParkirIn request timed out.")

    monkeypatch.setattr(main, "get_nearby_parking", get_parking)

    response = client.get(
        "/external/parking-availability",
        params={"lat": -6.8932, "lng": 107.6106},
    )

    assert response.status_code == 200
    assert response.json() == {
        "source": "ParkirIn",
        "status": "unavailable",
        "count": None,
        "data": None,
        "error": "ParkirIn request timed out.",
    }


def test_external_endpoint_inputs_are_validated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    async def unexpected_risk_request(
        *args: object,
        **kwargs: object,
    ) -> dict[str, object]:
        del args, kwargs
        calls.append("risk")
        return {}

    async def unexpected_parking_request(
        *args: object,
        **kwargs: object,
    ) -> _ParkirInResponse:
        del args, kwargs
        calls.append("parking")
        return _parkir_payload()

    monkeypatch.setattr(main, "get_environment_risk", unexpected_risk_request)
    monkeypatch.setattr(main, "get_nearby_parking", unexpected_parking_request)

    bad_risk = client.get(
        "/external/environment-risk",
        params={"lat": 91, "lon": 107.61},
    )
    bad_parking = client.get(
        "/external/parking-availability",
        params={"lat": -6.89, "lng": 107.61, "radius_km": 0},
    )

    assert bad_risk.status_code == 422
    assert bad_parking.status_code == 422
    assert calls == []
