import json
import math
import os
from time import monotonic
from typing import Final

import httpx

from app.schemas import Location

DEFAULT_BASE_URL = "https://overpass-api.de/api/interpreter"
DEFAULT_FALLBACK_BASE_URLS = (
    "https://overpass.openstreetmap.fr/api/interpreter",
)
DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_CACHE_TTL_SECONDS = 60.0

_ELEMENT_TYPES: Final[frozenset[str]] = frozenset({"node", "way", "relation"})
_CAMPUS_QUERY = """[out:json][timeout:25];
area["name"="Institut Teknologi Bandung"]["amenity"="university"]->.campus;
(
  node["building"]["name"](area.campus);
  way["building"]["name"](area.campus);
  relation["building"]["name"](area.campus);
);
out center tags;"""


class OverpassUnavailableError(Exception):
    """Raised when Overpass cannot provide a usable campus response."""


_CACHE: dict[tuple[str, str], tuple[float, list[Location]]] = {}


def build_campus_query() -> str:
    return _CAMPUS_QUERY


def _configuration() -> tuple[list[str], float, float]:
    base_urls = [
        os.getenv("OVERPASS_BASE_URL", DEFAULT_BASE_URL).rstrip("/"),
        *(
            url.strip().rstrip("/")
            for url in os.getenv("OVERPASS_BASE_URLS", "").split(",")
            if url.strip()
        ),
    ]
    if not os.getenv("OVERPASS_BASE_URLS"):
        base_urls.extend(DEFAULT_FALLBACK_BASE_URLS)

    base_urls = list(dict.fromkeys(url for url in base_urls if url))
    try:
        timeout = float(
            os.getenv("OVERPASS_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS))
        )
        cache_ttl = float(
            os.getenv(
                "OVERPASS_CACHE_TTL_SECONDS",
                str(DEFAULT_CACHE_TTL_SECONDS),
            )
        )
    except ValueError as exc:
        raise OverpassUnavailableError(
            "OVERPASS_TIMEOUT_SECONDS and OVERPASS_CACHE_TTL_SECONDS "
            "must be positive numbers."
        ) from exc

    if not base_urls:
        raise OverpassUnavailableError("OVERPASS_BASE_URL must not be empty.")
    if not math.isfinite(timeout) or timeout <= 0:
        raise OverpassUnavailableError(
            "OVERPASS_TIMEOUT_SECONDS must be a positive number."
        )
    if not math.isfinite(cache_ttl) or cache_ttl <= 0:
        raise OverpassUnavailableError(
            "OVERPASS_CACHE_TTL_SECONDS must be a positive number."
        )
    return base_urls, timeout, cache_ttl


def _coordinate(value: object, minimum: float, maximum: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    result = float(value)
    if not math.isfinite(result) or not minimum <= result <= maximum:
        return None
    return result


def parse_campus_response(payload: object) -> list[Location]:
    if not isinstance(payload, dict) or not isinstance(payload.get("elements"), list):
        raise OverpassUnavailableError(
            "Overpass response must contain an elements array."
        )

    locations: list[Location] = []
    seen: set[tuple[str, int]] = set()
    for element in payload["elements"]:
        if not isinstance(element, dict):
            continue

        element_type = element.get("type")
        element_id = element.get("id")
        tags = element.get("tags")
        if (
            not isinstance(element_type, str)
            or element_type not in _ELEMENT_TYPES
            or isinstance(element_id, bool)
            or not isinstance(element_id, int)
            or element_id <= 0
            or not isinstance(tags, dict)
        ):
            continue

        name = tags.get("name")
        building = tags.get("building")
        if (
            not isinstance(name, str)
            or not name.strip()
            or not isinstance(building, str)
            or not building.strip()
            or building.strip().casefold() == "no"
        ):
            continue

        coordinate_source = (
            element if element_type == "node" else element.get("center")
        )
        if not isinstance(coordinate_source, dict):
            continue
        latitude = _coordinate(coordinate_source.get("lat"), -90, 90)
        longitude = _coordinate(coordinate_source.get("lon"), -180, 180)
        if latitude is None or longitude is None:
            continue

        key = (element_type, element_id)
        if key in seen:
            continue

        locations.append(
            Location(
                id=f"{element_type}/{element_id}",
                name=name.strip(),
                latitude=latitude,
                longitude=longitude,
                coordinate_source="OpenStreetMap",
            )
        )
        seen.add(key)

    return sorted(locations, key=lambda location: (location.name.casefold(), location.id))


async def get_itb_buildings() -> list[Location]:
    base_urls, timeout, cache_ttl = _configuration()
    cache_key = (base_urls[0], "ITB Ganesha")
    now = monotonic()
    cached = _CACHE.get(cache_key)
    if cached is not None:
        expires_at, locations = cached
        if now < expires_at:
            return [location.model_copy(deep=True) for location in locations]
        del _CACHE[cache_key]

    last_error: OverpassUnavailableError | None = None
    for base_url in base_urls:
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(
                    base_url,
                    content=build_campus_query(),
                    headers={
                        "Content-Type": "text/plain; charset=utf-8",
                        "User-Agent": "Dine-N-Dash/1.0",
                    },
                )
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            last_error = OverpassUnavailableError("Overpass request timed out.")
            continue
        except httpx.HTTPStatusError as exc:
            last_error = OverpassUnavailableError(
                f"Overpass returned HTTP {exc.response.status_code}."
            )
            continue
        except httpx.InvalidURL as exc:
            last_error = OverpassUnavailableError(
                "OVERPASS_BASE_URL is not a valid URL."
            )
            continue
        except httpx.RequestError as exc:
            last_error = OverpassUnavailableError(
                f"Overpass request failed ({type(exc).__name__})."
            )
            continue

        try:
            locations = parse_campus_response(response.json())
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            last_error = OverpassUnavailableError(
                "Overpass returned invalid JSON."
            )
            continue
        except OverpassUnavailableError as exc:
            last_error = OverpassUnavailableError(
                "Overpass returned an invalid campus response."
            )
            continue
        break
    else:
        raise last_error or OverpassUnavailableError(
            "Overpass did not return a usable campus response."
        )

    _CACHE[cache_key] = (
        monotonic() + cache_ttl,
        [location.model_copy(deep=True) for location in locations],
    )
    return [location.model_copy(deep=True) for location in locations]
