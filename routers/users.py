from fastapi import APIRouter, Request, HTTPException

from services.api import api_request
from services.security import get_auth_token


router = APIRouter(
    prefix="/users",
    tags=["Пользователи"]
)


# получение текущего пользователя
async def get_current_user(request: Request):
    token = get_auth_token(request)

    if not token:
        return None

    try:
        return await api_request(
            "GET",
            "/journal/users/me",
            token=token
        )

    except HTTPException as error:
        if error.status_code == 401:
            return None

        raise


# получение токена
def get_token(request: Request):
    token = get_auth_token(request)

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Необходима авторизация",
            headers={
                "WWW-Authenticate": "Bearer"
            }
        )

    return token


# получение профиля
@router.get("/me")
async def get_profile(request: Request):
    token = get_token(request)

    return await api_request(
        "GET",
        "/journal/users/me",
        token=token
    )