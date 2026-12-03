import re

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from services.api import api_request

from services.security import (
    get_auth_token,
    set_auth_cookie,
    delete_auth_cookie,
    get_csrf_token,
    generate_csrf_token,
    set_csrf_cookie,
    delete_csrf_cookie,
    validate_csrf_token,
    require_csrf
)


router = APIRouter(
    prefix="/auth",
    tags=["Авторизация"]
)

templates = Jinja2Templates(directory="html")


# Настройки авторизации

ACCESS_CODE_PATTERN = re.compile(
    r"[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{12}"
)


# Формирование страницы авторизации

def render_login_page(
    request: Request,
    error: str | None = None,
    retry_after: int = 0,
    status_code: int = 200
):
    csrf_token = get_csrf_token(request)

    response = templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "csrf_token": csrf_token,
            "error": error,
            "retry_after": retry_after
        },
        status_code=status_code
    )

    set_csrf_cookie(response, csrf_token)

    if status_code == 429:
        response.headers["Retry-After"] = str(retry_after)

    return response


# Получение CSRF-токена для JavaScript

@router.get("/csrf")
async def csrf(request: Request, response: Response):
    token = get_csrf_token(request)

    set_csrf_cookie(response, token)

    return {
        "csrf_token": token
    }


# Авторизация

@router.post("/login")
async def login(request: Request):

    # Получение данных HTML-формы

    async with request.form(
        max_files=0,
        max_fields=10
    ) as form:

        code = form.get("code")

        csrf_token = form.get("csrf_token")


    # Проверка CSRF-токена

    try:
        validate_csrf_token(
            request,
            csrf_token if isinstance(csrf_token, str)
            else None
        )

    except HTTPException as error:
        return render_login_page(
            request,
            error="Не удалось проверить безопасность запроса. "
                  "Попробуйте войти повторно.",
            status_code=error.status_code
        )


    # Проверка формата кода

    if not isinstance(code, str) or len(code) > 64:
        return render_login_page(
            request,
            error="Некорректный формат кода доступа",
            status_code=422
        )

    code = code.strip().upper()

    if not ACCESS_CODE_PATTERN.fullmatch(code):
        return render_login_page(
            request,
            error="Введите корректный 12-символьный код доступа",
            status_code=422
        )


    # Запрос авторизации к Journal API

    try:
        result = await api_request(
            "POST",
            "/journal/auth/login",
            json={
                "code": code
            },
            headers={
                "User-Agent": request.headers.get(
                    "User-Agent",
                    ""
                )[:1024]
            }
        )

        token = (
            result.get("token")
            if isinstance(result, dict)
            else None
        )

        if not isinstance(token, str):
            raise HTTPException(
                status_code=502,
                detail="API не вернул токен авторизации"
            )


        # Перенаправление на главную страницу

        response = RedirectResponse(
            url="/",
            status_code=303
        )


        # Установка авторизационной Cookie

        set_auth_cookie(response, token)


        # Обновление CSRF-токена после авторизации

        set_csrf_cookie(
            response,
            generate_csrf_token()
        )

        return response


    # Обработка ошибок авторизации

    except HTTPException as error:

        retry_after = 0

        if error.status_code == 401:
            message = "Неверный код доступа"

        elif error.status_code == 403:
            message = (
                error.detail
                if isinstance(error.detail, str)
                else "Доступ запрещён"
            )

        elif error.status_code == 422:
            message = "Некорректный формат кода доступа"

        elif error.status_code == 429:

            try:
                retry_after = max(
                    1,
                    int(
                        (error.headers or {}).get(
                            "Retry-After",
                            "300"
                        )
                    )
                )

            except (ValueError, TypeError):
                retry_after = 300

            message = (
                "Слишком много попыток входа. "
                "Повторите попытку позднее."
            )

        elif error.status_code >= 500:
            message = (
                "Сервис временно недоступен. "
                "Попробуйте позднее."
            )

        else:
            message = "Не удалось выполнить авторизацию"

        return render_login_page(
            request,
            error=message,
            retry_after=retry_after,
            status_code=error.status_code
        )


# Выход из аккаунта

@router.post("/logout")
async def logout(
    request: Request,
    response: Response
):
    require_csrf(request)

    token = get_auth_token(request)

    if token:
        try:
            await api_request(
                "POST",
                "/journal/auth/logout",
                token=token
            )

        except HTTPException as error:
            if error.status_code != 401:
                raise

    delete_auth_cookie(response)
    delete_csrf_cookie(response)

    return {
        "message": "Выход выполнен"
    }