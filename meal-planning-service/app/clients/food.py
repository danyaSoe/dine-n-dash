import os
from datetime import time

from app.clients.errors import DependencyRequestError
from app.clients.http import request_model, service_url
from app.schemas import (
    MealMode,
    OSMRestaurantsResponse,
    RestaurantAvailabilityResponse,
    RestaurantsResponse,
)


def get_restaurants() -> RestaurantsResponse:
    base_url = service_url("FOOD_SERVICE_URL", "http://127.0.0.1:8002")
    return request_model(
        service_name="Food Service",
        url=f"{base_url}/restaurants",
        params=None,
        response_model=RestaurantsResponse,
    )


def get_restaurant_discoveries(
    latitude: float,
    longitude: float,
    radius_m: int = 2000,
) -> OSMRestaurantsResponse:
    base_url = service_url("FOOD_SERVICE_URL", "http://127.0.0.1:8002")
    try:
        timeout = float(os.getenv("FOOD_DISCOVERY_TIMEOUT_SECONDS", "35"))
    except ValueError as exc:
        raise DependencyRequestError(
            "Food Service",
            "FOOD_DISCOVERY_TIMEOUT_SECONDS must be a positive number.",
        ) from exc

    return request_model(
        service_name="Food Service",
        url=f"{base_url}/restaurants/discover",
        params={
            "lat": str(latitude),
            "lon": str(longitude),
            "radius_m": str(radius_m),
        },
        response_model=OSMRestaurantsResponse,
        timeout_seconds=timeout,
    )


def get_availability(
    restaurant_id: str,
    arrival_time: time,
    meal_mode: MealMode,
) -> RestaurantAvailabilityResponse:
    base_url = service_url("FOOD_SERVICE_URL", "http://127.0.0.1:8002")
    return request_model(
        service_name="Food Service",
        url=f"{base_url}/restaurants/{restaurant_id}/availability",
        params={
            "arrival_time": arrival_time.strftime("%H:%M"),
            "meal_mode": meal_mode,
        },
        response_model=RestaurantAvailabilityResponse,
    )
