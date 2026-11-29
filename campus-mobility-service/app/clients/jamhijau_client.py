import json
import math
import os
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, Field

DEFAULT_BASE_URL = "https://fah.stei.site/api"
DEFAULT_TIMEOUT_SECONDS = 10.0


class JamHijauUnavailableError(Exception):
    """Raised when the JamHijau API cannot provide a usable response."""


class _Coordinates(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


def _configuration() -> tuple[str, float]:
    base_url = os.getenv("JAMHIJAU_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    try:
        timeout = float(os.getenv("JAMHIJAU_TIMEOUT", str(DEFAULT_TIMEOUT_SECONDS)))
    except ValueError as exc:
        raise JamHijauUnavailableError(
            "JAMHIJAU_TIMEOUT must be a positive number."
        ) from exc

    if not base_url:
        raise JamHijauUnavailableError("JAMHIJAU_BASE_URL must not be empty.")
    if not math.isfinite(timeout) or timeout <= 0:
        raise JamHijauUnavailableError("JAMHIJAU_TIMEOUT must be a positive number.")

    return base_url, timeout


async def get_environment_risk(
    lat: float,
    lon: float,
    profile: str = "umum",
) -> Any:
    coordinates = _Coordinates(lat=lat, lon=lon)
    base_url, timeout = _configuration()

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(
                f"{base_url}/risk",
                params={
                    "lat": coordinates.lat,
                    "lon": coordinates.lon,
                    "profile": profile,
                },
            )
            response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise JamHijauUnavailableError("JamHijau request timed out.") from exc
    except httpx.HTTPStatusError as exc:
        raise JamHijauUnavailableError(
            f"JamHijau returned HTTP {exc.response.status_code}."
        ) from exc
    except httpx.InvalidURL as exc:
        raise JamHijauUnavailableError("JAMHIJAU_BASE_URL is not a valid URL.") from exc
    except httpx.RequestError as exc:
        raise JamHijauUnavailableError(
            f"JamHijau request failed ({type(exc).__name__})."
        ) from exc

    try:
        return response.json()
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise JamHijauUnavailableError("JamHijau returned invalid JSON.") from exc
