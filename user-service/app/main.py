import hashlib
import os
import secrets
from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.schemas import LoginRequest, RegisterRequest
from app.storage import (
    create_account,
    create_session,
    delete_session,
    get_password_hash,
    get_session_email,
    hash_password,
    update_password_hash,
    verify_password,
)

app = FastAPI(root_path="/api/users", title="User Service")
SESSION_COOKIE_NAME = "dnd_session"
SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", "604800"))
COOKIE_SECURE = os.getenv("AUTH_COOKIE_SECURE", "false").lower() in {
    "1", "true", "yes", "on"
}


def _public_user(email: str) -> dict[str, str]:
    return {"email": email, "role": "user"}


def _issue_session(response: Response, email: str) -> None:
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    create_session(email, token_hash, SESSION_TTL_SECONDS)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


def _request_user(request: Request) -> str | None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    return get_session_email(token_hash)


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
    status_code=status.HTTP_201_CREATED,
    response_model=dict[str, str],
)
def register(credentials: RegisterRequest, response: Response) -> dict[str, str]:
    email = str(credentials.email).strip().lower()
    if not create_account(email, hash_password(credentials.password.get_secret_value())):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )
    _issue_session(response, email)
    return _public_user(email)


@app.post("/auth/session", response_model=dict[str, str])
def login(credentials: LoginRequest, response: Response) -> dict[str, str]:
    email = str(credentials.email).strip().lower()
    stored_hash = get_password_hash(email)
    candidate = credentials.password.get_secret_value()
    if stored_hash is None or not verify_password(candidate, stored_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email or password is incorrect.",
            headers={"WWW-Authenticate": "Cookie"},
        )
    if ":" not in stored_hash:
        update_password_hash(email, hash_password(candidate))
    _issue_session(response, email)
    return _public_user(email)


@app.get("/auth/me", response_model=dict[str, str])
def current_user(request: Request) -> dict[str, str]:
    email = _request_user(request)
    if email is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No active session.",
            headers={"WWW-Authenticate": "Cookie"},
        )
    return _public_user(email)


@app.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response) -> Response:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        delete_session(hashlib.sha256(token.encode("utf-8")).hexdigest())
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


from pydantic import BaseModel, Field
from app.storage import list_personal_places, write_personal_place


class PersonalPlace(BaseModel):
    restaurant_id: str = Field(min_length=1, max_length=200)
    restaurant_name: str = Field(min_length=1, max_length=200)
    favorite: bool = False
    visited: bool = False
    rating: int | None = Field(default=None, ge=1, le=5, strict=True)
    review: str = Field(default="", max_length=1000)


def _require_place_user(request: Request) -> str:
    email = _request_user(request)
    if email is None:
        raise HTTPException(status_code=401, detail="Please sign in again.")
    return email


@app.get("/auth/places", response_model=list[PersonalPlace])
def read_personal_places(request: Request):
    return list_personal_places(_require_place_user(request))


@app.put("/auth/places", response_model=PersonalPlace)
def update_personal_place(payload: PersonalPlace, request: Request):
    email = _require_place_user(request)
    value = payload.model_dump()
    value["review"] = value["review"].strip()
    value["restaurant_name"] = value["restaurant_name"].strip()
    if not value["restaurant_name"]:
        raise HTTPException(status_code=422, detail="Restaurant name is required.")
    write_personal_place(email, value)
    return value
