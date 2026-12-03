import os
import re
import hmac
import secrets

from urllib.parse import urlsplit

from fastapi import Request, Response, HTTPException


# Настройки безопасности

AUTH_COOKIE_NAME = "journal_token"
CSRF_COOKIE_NAME = "journal_csrf"

COOKIE_SECURE = os.getenv(
    "JOURNAL_COOKIE_SECURE",
    "true"
).lower() != "false"

COOKIE_SAMESITE = "lax"

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")


# Проверка формата токена

def is_valid_token(token: str | None) -> bool:
    if not token:
        return False

    return TOKEN_PATTERN.fullmatch(token) is not None


# Получение токена авторизации

def get_auth_token(request: Request) -> str | None:
    token = request.cookies.get(AUTH_COOKIE_NAME)

    if not is_valid_token(token):
        return None

    return token


# Установка Cookie авторизации

def set_auth_cookie(
    response: Response,
    token: str
):
    if not is_valid_token(token):
        raise HTTPException(
            status_code=502,
            detail="API вернул некорректный токен"
        )

    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/"
    )


# Удаление Cookie авторизации

def delete_auth_cookie(response: Response):
    response.delete_cookie(
        key=AUTH_COOKIE_NAME,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/"
    )


# Генерация CSRF-токена

def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


# Получение или генерация CSRF-токена

def get_csrf_token(request: Request) -> str:
    token = request.cookies.get(CSRF_COOKIE_NAME)

    if is_valid_token(token):
        return token

    return generate_csrf_token()


# Установка CSRF Cookie

def set_csrf_cookie(
    response: Response,
    token: str
):
    if not is_valid_token(token):
        raise ValueError("Некорректный CSRF-токен")

    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/"
    )


# Удаление CSRF Cookie

def delete_csrf_cookie(response: Response):
    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/"
    )


# Получение источника запроса

def get_origin(url: str) -> tuple | None:
    try:
        parsed = urlsplit(url)

        if parsed.scheme not in ("http", "https"):
            return None

        if not parsed.hostname:
            return None

        if parsed.username or parsed.password:
            return None

        port = parsed.port

        if port is None:
            port = 443 if parsed.scheme == "https" else 80

        return (
            parsed.scheme,
            parsed.hostname.lower(),
            port
        )

    except ValueError:
        return None


# Проверка источника запроса

def validate_origin(request: Request):
    source = (
        request.headers.get("origin")
        or request.headers.get("referer")
    )

    expected_url = os.getenv(
        "JOURNAL_WEB_ORIGIN",
        "http://127.0.0.1:8000"
    )

    expected_origin = get_origin(expected_url)
    source_origin = get_origin(source) if source else None

    if (
        expected_origin is None
        or source_origin is None
        or source_origin != expected_origin
    ):
        raise HTTPException(
            status_code=403,
            detail="Недопустимый источник запроса"
        )


# Проверка CSRF-токена

def validate_csrf_token(
    request: Request,
    token: str | None
):
    validate_origin(request)

    cookie_token = request.cookies.get(
        CSRF_COOKIE_NAME
    )

    if (
        not is_valid_token(cookie_token)
        or not is_valid_token(token)
    ):
        raise HTTPException(
            status_code=403,
            detail="Отсутствует или повреждён CSRF-токен"
        )

    if not hmac.compare_digest(cookie_token, token):
        raise HTTPException(
            status_code=403,
            detail="Некорректный CSRF-токен"
        )


# Проверка CSRF для JavaScript-запросов

def require_csrf(request: Request):
    token = request.headers.get("X-CSRF-Token")

    validate_csrf_token(request, token)


# Безопасное перенаправление

def safe_redirect_url(
    url: str | None,
    default: str = "/"
) -> str:
    if not url:
        return default

    if not url.startswith("/"):
        return default

    if url.startswith("//") or "\\" in url:
        return default

    if any(ord(char) < 32 or ord(char) == 127 for char in url):
        return default

    try:
        parsed = urlsplit(url)
    except ValueError:
        return default

    if parsed.scheme or parsed.netloc:
        return default

    return url


# Запрет кеширования

def disable_cache(response: Response):
    response.headers["Cache-Control"] = (
        "no-store, private"
    )

    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"


# Заголовки безопасности

def set_security_headers(response: Response):
    response.headers["X-Content-Type-Options"] = "nosniff"

    response.headers["X-Frame-Options"] = "DENY"

    response.headers["Referrer-Policy"] = "same-origin"

    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(), geolocation=()"
    )

    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self'; "
        "img-src 'self' data:; "
        "font-src 'self'; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "base-uri 'none'; "
        "frame-ancestors 'none'; "
        "form-action 'self';"
    )

    if COOKIE_SECURE:
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000"
        )