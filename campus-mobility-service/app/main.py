import math
import os
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query

from app.clients.jamhijau_client import (
    JamHijauUnavailableError,
    get_environment_risk,
)
from app.clients.parkirin_client import (
    ParkirInUnavailableError,
    get_nearby_parking,
)
from app.clients.overpass_client import (
    OverpassUnavailableError,
    get_itb_buildings,
)
from app.data import LOCATION_NAMES, WALKING_TIMES_MINUTES
from app.schemas import (
    EnvironmentRiskResponse,
    LocationsResponse,
    ParkingAvailabilityResponse,
    RouteEstimateResponse,
)

app = FastAPI(root_path="/api/mobility", title="Campus Mobility Service")
WALKING_SPEED_KMH = 4.5
EARTH_RADIUS_KM = 6371.0088


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "campus-mobility-service"}


@app.get(
    "/locations",
    response_model=LocationsResponse,
    response_model_exclude_none=True,
)
async def list_locations() -> LocationsResponse:
    try:
        locations = await get_itb_buildings()
    except OverpassUnavailableError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return LocationsResponse(data_source="openstreetmap", locations=locations)


@app.get(
    "/external/environment-risk",
    response_model=EnvironmentRiskResponse,
)
async def get_external_environment_risk(
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
) -> EnvironmentRiskResponse:
    profile = os.getenv("JAMHIJAU_DEFAULT_PROFILE", "umum")
    try:
        data = await get_environment_risk(lat, lon, profile=profile)
    except JamHijauUnavailableError as exc:
        return EnvironmentRiskResponse(status="unavailable", error=str(exc))

    return EnvironmentRiskResponse(status="success", data=data)


@app.get(
    "/external/parking-availability",
    response_model=ParkingAvailabilityResponse,
)
async def get_external_parking_availability(
    lat: Annotated[float, Query(ge=-90, le=90)],
    lng: Annotated[float, Query(ge=-180, le=180)],
    radius_km: Annotated[float, Query(gt=0)] = 2,
) -> ParkingAvailabilityResponse:
    try:
        availability = await get_nearby_parking(lat, lng, radius_km)
    except ParkirInUnavailableError as exc:
        return ParkingAvailabilityResponse(status="unavailable", error=str(exc))

    return ParkingAvailabilityResponse(
        status="success",
        count=availability.count,
        data=[zone.model_dump() for zone in availability.data],
    )


@app.get(
    "/routes/estimate",
    response_model=RouteEstimateResponse,
    response_model_exclude_none=True,
)
def estimate_route(
    origin: Annotated[str, Query(min_length=1, max_length=100)],
    destination: Annotated[str, Query(min_length=1, max_length=100)],
    origin_lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    origin_lon: Annotated[float | None, Query(ge=-180, le=180)] = None,
    destination_lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    destination_lon: Annotated[float | None, Query(ge=-180, le=180)] = None,
) -> RouteEstimateResponse:
    origin = origin.strip()
    destination = destination.strip()

    if not origin or not destination:
        raise HTTPException(
            status_code=422,
            detail="Origin and destination must not be blank.",
        )

    coordinates = (origin_lat, origin_lon, destination_lat, destination_lon)
    if any(value is not None for value in coordinates):
        if any(value is None for value in coordinates) or not all(
            math.isfinite(value) for value in coordinates if value is not None
        ):
            raise HTTPException(
                status_code=422,
                detail="All four finite coordinates are required for an estimated route.",
            )

        assert origin_lat is not None
        assert origin_lon is not None
        assert destination_lat is not None
        assert destination_lon is not None
        latitude_delta = math.radians(destination_lat - origin_lat)
        longitude_delta = math.radians(destination_lon - origin_lon)
        haversine = (
            math.sin(latitude_delta / 2) ** 2
            + math.cos(math.radians(origin_lat))
            * math.cos(math.radians(destination_lat))
            * math.sin(longitude_delta / 2) ** 2
        )
        distance_km = 2 * EARTH_RADIUS_KM * math.asin(
            min(1.0, math.sqrt(haversine))
        )
        walking_minutes = math.ceil(distance_km / WALKING_SPEED_KMH * 60)
        return RouteEstimateResponse(
            data_source="coordinate_estimate",
            origin=origin,
            destination=destination,
            walking_minutes=walking_minutes,
            distance_km=distance_km,
            walking_speed_kmh=WALKING_SPEED_KMH,
        )

    unknown_locations = [
        name for name in (origin, destination) if name not in LOCATION_NAMES
    ]
    if unknown_locations:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown location(s): {', '.join(unknown_locations)}.",
        )

    if origin == destination:
        walking_minutes = 0
    else:
        route_key = tuple(sorted((origin, destination)))
        walking_minutes = WALKING_TIMES_MINUTES.get(route_key)
        if walking_minutes is None:
            raise HTTPException(
                status_code=404,
                detail=f"No sample walking route is available between "
                f"'{origin}' and '{destination}'.",
            )

    return RouteEstimateResponse(
        origin=origin,
        destination=destination,
        walking_minutes=walking_minutes,
    )
