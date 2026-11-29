import json
import math
import os
from typing import Literal
from time import monotonic

import httpx
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    model_validator,
)

DEFAULT_BASE_URL = "https://sebatskuy.site/api"
DEFAULT_TIMEOUT_SECONDS = 10.0
DEFAULT_CACHE_TTL_SECONDS = 45.0


class ParkirInUnavailableError(Exception):
    """Raised when ParkirIn cannot provide a valid availability response."""


class _ParkingQuery(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    radius_km: float = Field(default=2, gt=0)


class _ParkingZone(BaseModel):
    zone_id: str = Field(validation_alias="zoneId")
    name: str
    latitude: float = Field(validation_alias="lat")
    longitude: float = Field(validation_alias="lng")
    total_slots: int = Field(validation_alias="totalSlots", ge=0)
    free_slots: int = Field(validation_alias="freeSlots", ge=0)
    occupancy_rate: float = Field(validation_alias="occupancyRate", ge=0, le=1)
    tariff_per_hour: int = Field(validation_alias="tariffPerHour", ge=0)
    currency: str
    updated_at: str | None = Field(default=None, validation_alias="updatedAt")
    distance_km: float = Field(validation_alias="distanceKm", ge=0)


class _ParkirInResponse(BaseModel):
    version: Literal["v1"]
    source: Literal["ParkirIn"]
    data: list[_ParkingZone]
    count: int = Field(ge=0)

    @model_validator(mode="after")
    def count_matches_data(self) -> "_ParkirInResponse":
        if self.count != len(self.data):
            raise ValueError("count does not match the number of parking zones")
        return self


_CACHE: dict[
    tuple[str, float, float, float],
    tuple[float, _ParkirInResponse],
] = {}


def _configuration() -> tuple[str, float, float]:
    base_url = os.getenv("PARKIRIN_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    try:
        timeout = float(os.getenv("PARKIRIN_TIMEOUT", str(DEFAULT_TIMEOUT_SECONDS)))
        cache_ttl = float(
            os.getenv("PARKIRIN_CACHE_TTL", str(DEFAULT_CACHE_TTL_SECONDS))
        )
    except ValueError as exc:
        raise ParkirInUnavailableError(
            "PARKIRIN_TIMEOUT and PARKIRIN_CACHE_TTL must be positive numbers."
        ) from exc

    if not base_url:
        raise ParkirInUnavailableError("PARKIRIN_BASE_URL must not be empty.")
    if not math.isfinite(timeout) or timeout <= 0:
        raise ParkirInUnavailableError("PARKIRIN_TIMEOUT must be a positive number.")
    if not math.isfinite(cache_ttl) or cache_ttl <= 0:
        raise ParkirInUnavailableError(
            "PARKIRIN_CACHE_TTL must be a positive number."
        )

    return base_url, timeout, cache_ttl


async def get_nearby_parking(
    lat: float,
    lng: float,
    radius_km: float = 2,
) -> _ParkirInResponse:
    query = _ParkingQuery(lat=lat, lng=lng, radius_km=radius_km)
    base_url, timeout, cache_ttl = _configuration()
    cache_key = (base_url, query.lat, query.lng, query.radius_km)
    now = monotonic()

    cached = _CACHE.get(cache_key)
    if cached is not None:
        expires_at, response = cached
        if now < expires_at:
            return response.model_copy(deep=True)
        del _CACHE[cache_key]

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(
                f"{base_url}/public/availability",
                params={
                    "near": f"{query.lat},{query.lng}",
                    "radiusKm": query.radius_km,
                },
            )
            response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise ParkirInUnavailableError("ParkirIn request timed out.") from exc
    except httpx.HTTPStatusError as exc:
        raise ParkirInUnavailableError(
            f"ParkirIn returned HTTP {exc.response.status_code}."
        ) from exc
    except httpx.InvalidURL as exc:
        raise ParkirInUnavailableError("PARKIRIN_BASE_URL is not a valid URL.") from exc
    except httpx.RequestError as exc:
        raise ParkirInUnavailableError(
            f"ParkirIn request failed ({type(exc).__name__})."
        ) from exc

    try:
        result = _ParkirInResponse.model_validate(response.json())
    except (json.JSONDecodeError, UnicodeDecodeError, ValidationError, ValueError) as exc:
        raise ParkirInUnavailableError(
            "ParkirIn returned an invalid response."
        ) from exc

    _CACHE[cache_key] = (monotonic() + cache_ttl, result)
    return result.model_copy(deep=True)
