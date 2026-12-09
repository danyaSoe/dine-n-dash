from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app import auth
from app.schemas import LoginRequest, LoginResponse, RegisterRequest, UserResponse


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    auth.validate_configuration()
    auth.initialize_database()
    yield


app = FastAPI(title="User Service", lifespan=lifespan)
bearer_scheme = HTTPBearer(auto_error=False)
SESSION_COOKIE_NAME = "dine_n_dash_session"
SESSION_COOKIE_PATH = "/api/users/auth"


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    errors = [
        {
            "loc": error["loc"],
            "msg": error["msg"],
            "type": error["type"],
        }
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "user-service"}


@app.post(
    "/auth/register",
    status_code=201,
    response_model=UserResponse,
    responses={409: {"description": "An account with that email already exists."}},
)
def register(request: RegisterRequest, response: Response) -> UserResponse:
    try:
        auth.create_user(request.email, request.password.get_secret_value())
        result = auth.login(request.email, request.password.get_secret_value())
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail="Akun dengan email tersebut sudah terdaftar.",
        ) from exc

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=result["access_token"],
        max_age=result["expires_in"],
        httponly=True,
        secure=auth.auth_cookie_secure(),
        samesite="lax",
        path=SESSION_COOKIE_PATH,
    )
    return UserResponse(**result["user"])


@app.post("/auth/login", response_model=LoginResponse)
def login(request: LoginRequest) -> LoginResponse:
    try:
        result = auth.login(request.email, request.password.get_secret_value())
    except PermissionError as exc:
        raise HTTPException(
            status_code=401,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    return LoginResponse(**result)


@app.post("/auth/session", response_model=UserResponse)
def create_browser_session(
    request: LoginRequest,
    response: Response,
) -> UserResponse:
    try:
        result = auth.login(request.email, request.password.get_secret_value())
    except PermissionError as exc:
        raise HTTPException(
            status_code=401,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=result["access_token"],
        max_age=result["expires_in"],
        httponly=True,
        secure=auth.auth_cookie_secure(),
        samesite="lax",
        path=SESSION_COOKIE_PATH,
    )
    return UserResponse(**result["user"])


def get_current_user(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
) -> dict[str, str]:
    token = (
        credentials.credentials
        if credentials is not None
        else request.cookies.get(SESSION_COOKIE_NAME)
    )
    if token is None:
        raise HTTPException(
            status_code=401,
            detail="Bearer token diperlukan.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return auth.get_active_session(token)
    except PermissionError as exc:
        raise HTTPException(
            status_code=401,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


@app.get("/auth/me", response_model=UserResponse)
def current_user(
    user: Annotated[dict[str, str], Depends(get_current_user)],
) -> UserResponse:
    return UserResponse(email=user["email"], role=user["role"])


@app.post("/auth/logout", status_code=204)
def logout(
    user: Annotated[dict[str, str], Depends(get_current_user)],
    response: Response,
) -> Response:
    auth.revoke_session(user["jti"])
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        secure=auth.auth_cookie_secure(),
        httponly=True,
        samesite="lax",
        path=SESSION_COOKIE_PATH,
    )
    response.status_code = 204
    return response
