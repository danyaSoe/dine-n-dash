from app.clients.errors import (
    DependencyNotFoundError,
    DependencyRequestError,
    RouteUnavailableError,
)
from app.clients.http import request_model, service_url
from app.schemas import RouteEstimateResponse


def get_route_estimate(
    origin: str,
    destination: str,
    *,
    origin_coordinates: tuple[float, float] | None = None,
    destination_coordinates: tuple[float, float] | None = None,
) -> RouteEstimateResponse:
    if (origin_coordinates is None) != (destination_coordinates is None):
        raise ValueError(
            "Origin and destination coordinates must be provided together."
        )

    base_url = service_url("MOBILITY_SERVICE_URL", "http://127.0.0.1:8001")
    params = {"origin": origin, "destination": destination}
    if origin_coordinates is not None and destination_coordinates is not None:
        params.update(
            {
                "origin_lat": str(origin_coordinates[0]),
                "origin_lon": str(origin_coordinates[1]),
                "destination_lat": str(destination_coordinates[0]),
                "destination_lon": str(destination_coordinates[1]),
            }
        )

    try:
        return request_model(
            service_name="Campus Mobility Service",
            url=f"{base_url}/routes/estimate",
            params=params,
            response_model=RouteEstimateResponse,
        )
    except DependencyNotFoundError as exc:
        raise RouteUnavailableError(str(exc)) from exc
    except DependencyRequestError:
        raise
