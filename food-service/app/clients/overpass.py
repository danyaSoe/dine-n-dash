import json
import math
import os
from time import monotonic
from typing import Final

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.schemas import OSMRestaurant

DEFAULT_BASE_URL = "https://overpass-api.de/api/interpreter"
DEFAULT_FALLBACK_BASE_URLS = (
    "https://overpass.openstreetmap.fr/api/interpreter",
)
DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_CACHE_TTL_SECONDS = 60.0

_AMENITIES: Final[frozenset[str]] = frozenset(
    {"restaurant", "cafe", "fast_food", "food_court"}
)
_ELEMENT_TYPES: Final[frozenset[str]] = frozenset({"node", "way", "relation"})


class OverpassUnavailableError(Exception):
    """Raised when Overpass cannot provide a usable restaurant response."""


class OverpassResponseError(ValueError):
    """Raised when the Overpass response does not contain an elements list."""


class _Search(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    radius_m: int = Field(default=2000, gt=0)


_CACHE: dict[
    tuple[str, float, float, int],
    tuple[float, list[OSMRestaurant]],
] = {}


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


def _format_coordinate(value: float) -> str:
    return f"{value:.8f}".rstrip("0").rstrip(".")


def build_overpass_query(lat: float, lon: float, radius_m: int = 2000) -> str:
    search = _Search(lat=lat, lon=lon, radius_m=radius_m)
    latitude = _format_coordinate(search.lat)
    longitude = _format_coordinate(search.lon)
    amenity_pattern = "^(restaurant|cafe|fast_food|food_court)$"
    selectors = "\n".join(
        f'  {element_type}["amenity"~"{amenity_pattern}"]'
        f"(around:{search.radius_m},{latitude},{longitude});"
        for element_type in ("node", "way", "relation")
    )
    return f"[out:json][timeout:25];\n(\n{selectors}\n);\nout center tags;"


def _tag_value(tags: dict[str, object], key: str) -> str | None:
    value = tags.get(key)
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value or None


def _coordinate(value: object, minimum: float, maximum: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    result = float(value)
    if not math.isfinite(result) or not minimum <= result <= maximum:
        return None
    return result


def parse_overpass_response(payload: object) -> list[OSMRestaurant]:
    if not isinstance(payload, dict) or not isinstance(payload.get("elements"), list):
        raise OverpassResponseError(
            "Overpass response must contain an elements array."
        )

    restaurants: list[OSMRestaurant] = []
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

        amenity = _tag_value(tags, "amenity")
        name = _tag_value(tags, "name")
        if amenity not in _AMENITIES or name is None:
            continue

        coordinate_source = (
            element if element_type == "node" else element.get("center")
        )
        if not isinstance(coordinate_source, dict):
            continue

        lat = _coordinate(coordinate_source.get("lat"), -90, 90)
        lon = _coordinate(coordinate_source.get("lon"), -180, 180)
        if lat is None or lon is None:
            continue

        key = (element_type, element_id)
        if key in seen:
            continue

        try:
            restaurant = OSMRestaurant(
                osm_id=element_id,
                osm_type=element_type,
                name=name,
                lat=lat,
                lon=lon,
                amenity=amenity,
                cuisine=_tag_value(tags, "cuisine"),
                opening_hours=_tag_value(tags, "opening_hours"),
                website=_tag_value(tags, "website"),
                phone=_tag_value(tags, "phone"),
                street=_tag_value(tags, "addr:street"),
            )
        except ValidationError:
            continue

        seen.add(key)
        restaurants.append(restaurant)

    return restaurants


async def _request_overpass(
    base_url: str,
    timeout: float,
    query: str,
) -> list[OSMRestaurant]:
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                base_url,
                content=query,
                headers={
                    "Content-Type": "text/plain; charset=utf-8",
                    "User-Agent": "Dine-N-Dash/1.0",
                },
            )
            response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise OverpassUnavailableError("Overpass request timed out.") from exc
    except httpx.HTTPStatusError as exc:
        raise OverpassUnavailableError(
            f"Overpass returned HTTP {exc.response.status_code}."
        ) from exc
    except httpx.InvalidURL as exc:
        raise OverpassUnavailableError(
            "OVERPASS_BASE_URL is not a valid URL."
        ) from exc
    except httpx.RequestError as exc:
        raise OverpassUnavailableError(
            f"Overpass request failed ({type(exc).__name__})."
        ) from exc

    try:
        payload = response.json()
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise OverpassUnavailableError("Overpass returned invalid JSON.") from exc

    try:
        return parse_overpass_response(payload)
    except OverpassResponseError as exc:
        raise OverpassUnavailableError(
            "Overpass returned an invalid response."
        ) from exc


async def get_nearby_restaurants(
    lat: float,
    lon: float,
    radius_m: int = 2000,
) -> list[OSMRestaurant]:
    search = _Search(lat=lat, lon=lon, radius_m=radius_m)
    base_urls, timeout, cache_ttl = _configuration()
    cache_key = (base_urls[0], search.lat, search.lon, search.radius_m)
    now = monotonic()

    cached = _CACHE.get(cache_key)
    if cached is not None:
        expires_at, restaurants = cached
        if now < expires_at:
            return [restaurant.model_copy(deep=True) for restaurant in restaurants]
        del _CACHE[cache_key]

    query = build_overpass_query(search.lat, search.lon, search.radius_m)
    last_error: OverpassUnavailableError | None = None
    for base_url in base_urls:
        try:
            restaurants = await _request_overpass(base_url, timeout, query)
            break
        except OverpassUnavailableError as exc:
            last_error = exc
    else:
        raise last_error or OverpassUnavailableError(
            "Overpass did not return a usable restaurant response."
        )
    _CACHE[cache_key] = (
        monotonic() + cache_ttl,
        [restaurant.model_copy(deep=True) for restaurant in restaurants],
    )
    return [restaurant.model_copy(deep=True) for restaurant in restaurants]
