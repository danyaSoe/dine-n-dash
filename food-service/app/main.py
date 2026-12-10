from datetime import time
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query

from app.clients.overpass import (
    OverpassUnavailableError,
    get_nearby_restaurants,
)
from app.data import (
    RESTAURANTS,
    RESTAURANTS_BY_ID,
)
from app.schemas import (
    MealMode,
    OSMRestaurantsResponse,
    RestaurantAvailabilityResponse,
    RestaurantResponse,
    RestaurantsResponse,
)
from app.services import (
    get_waiting_minutes,
    is_open,
    supports_meal_mode,
)

app = FastAPI(root_path="/api/food", title="Food Service")


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "food-service"}


@app.get("/restaurants", response_model=RestaurantsResponse)
def list_restaurants() -> RestaurantsResponse:
    return RestaurantsResponse(restaurants=RESTAURANTS)


@app.get("/restaurants/discover", response_model=OSMRestaurantsResponse)
async def discover_restaurants(
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
    radius_m: Annotated[
        int,
        Query(
            gt=0,
            le=10000,
            description="Search radius in meters; maximum 10,000 m.",
        ),
    ] = 1500,
) -> OSMRestaurantsResponse:
    try:
        restaurants = await get_nearby_restaurants(lat, lon, radius_m)
    except OverpassUnavailableError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return OSMRestaurantsResponse(
        center={"lat": lat, "lon": lon},
        radius_m=radius_m,
        restaurants=tuple(restaurants),
    )


@app.get("/restaurants/{restaurant_id}", response_model=RestaurantResponse)
def get_restaurant(restaurant_id: str) -> RestaurantResponse:
    restaurant = RESTAURANTS_BY_ID.get(restaurant_id)
    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail=f"Restaurant '{restaurant_id}' was not found.",
        )
    return RestaurantResponse(restaurant=restaurant)


@app.get(
    "/restaurants/{restaurant_id}/availability",
    response_model=RestaurantAvailabilityResponse,
)
def check_availability(
    restaurant_id: str,
    arrival_time: Annotated[time, Query()],
    meal_mode: Annotated[MealMode, Query()],
) -> RestaurantAvailabilityResponse:
    if arrival_time.tzinfo is not None:
        raise HTTPException(
            status_code=422,
            detail="arrival_time must be a local time without a timezone.",
        )

    restaurant = RESTAURANTS_BY_ID.get(restaurant_id)
    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail=f"Restaurant '{restaurant_id}' was not found.",
        )

    restaurant_is_open = is_open(restaurant, arrival_time)
    waiting_minutes = (
        get_waiting_minutes(restaurant, arrival_time) if restaurant_is_open else None
    )
    if restaurant_is_open and waiting_minutes is None:
        raise HTTPException(
            status_code=500,
            detail=f"No sample waiting-time estimate is configured for "
            f"restaurant '{restaurant_id}' at {arrival_time.strftime('%H:%M')}.",
        )

    return RestaurantAvailabilityResponse(
        restaurant_id=restaurant.id,
        arrival_time=arrival_time,
        is_open=restaurant_is_open,
        meal_mode=meal_mode,
        supports_meal_mode=supports_meal_mode(restaurant, meal_mode),
        waiting_minutes=waiting_minutes,
    )
