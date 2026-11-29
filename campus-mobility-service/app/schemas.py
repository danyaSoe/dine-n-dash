from typing import Any, Literal

from pydantic import BaseModel


class ParkingZone(BaseModel):
    zone_id: str
    name: str
    latitude: float
    longitude: float
    total_slots: int
    free_slots: int
    occupancy_rate: float
    tariff_per_hour: int
    currency: str
    updated_at: str | None = None
    distance_km: float


class EnvironmentRiskResponse(BaseModel):
    source: Literal["JamHijau"] = "JamHijau"
    status: Literal["success", "unavailable"]
    data: Any | None = None
    error: str | None = None


class ParkingAvailabilityResponse(BaseModel):
    source: Literal["ParkirIn"] = "ParkirIn"
    status: Literal["success", "unavailable"]
    count: int | None = None
    data: list[ParkingZone] | None = None
    error: str | None = None


class Location(BaseModel):
    id: str
    name: str
    latitude: float | None = None
    longitude: float | None = None
    coordinate_source: Literal["OpenStreetMap"] | None = None


class LocationsResponse(BaseModel):
    data_source: Literal["openstreetmap"] = "openstreetmap"
    attribution: str = "© OpenStreetMap contributors"
    locations: list[Location]


class RouteEstimateResponse(BaseModel):
    data_source: Literal["sample", "coordinate_estimate"] = "sample"
    origin: str
    destination: str
    walking_minutes: int
    distance_km: float | None = None
    walking_speed_kmh: float | None = None
