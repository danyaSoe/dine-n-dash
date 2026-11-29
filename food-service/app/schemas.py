from datetime import time
from typing import Literal

from pydantic import BaseModel, Field

MealMode = Literal["dine_in", "takeaway"]


class OpeningHours(BaseModel):
    opens_at: time
    closes_at: time


class WaitingTimeEstimate(BaseModel):
    start_time: time
    end_time: time
    minutes: int


class Restaurant(BaseModel):
    id: str
    name: str
    opening_hours: OpeningHours
    supported_meal_modes: tuple[MealMode, ...]
    waiting_time_estimates: tuple[WaitingTimeEstimate, ...]


class RestaurantsResponse(BaseModel):
    data_source: Literal["sample"] = "sample"
    restaurants: tuple[Restaurant, ...]


class RestaurantResponse(BaseModel):
    data_source: Literal["sample"] = "sample"
    restaurant: Restaurant


class RestaurantAvailabilityResponse(BaseModel):
    data_source: Literal["sample"] = "sample"
    restaurant_id: str
    arrival_time: time
    is_open: bool
    meal_mode: MealMode
    supports_meal_mode: bool
    waiting_minutes: int | None


class OSMRestaurant(BaseModel):
    osm_id: int = Field(gt=0)
    osm_type: Literal["node", "way", "relation"]
    name: str = Field(min_length=1)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    amenity: Literal["restaurant", "cafe", "fast_food", "food_court"]
    cuisine: str | None = None
    opening_hours: str | None = None
    website: str | None = None
    phone: str | None = None
    street: str | None = None


class OSMSearchCenter(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class OSMRestaurantsResponse(BaseModel):
    data_source: Literal["openstreetmap"] = "openstreetmap"
    attribution: str = "© OpenStreetMap contributors"
    center: OSMSearchCenter
    radius_m: int = Field(gt=0)
    restaurants: tuple[OSMRestaurant, ...]
