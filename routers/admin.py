from typing import Annotated
from urllib.parse import urlencode

import re

from fastapi import (
    APIRouter,
    Request,
    HTTPException,
    Depends,
    Query,
    Path
)

from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    ValidationError
)

from services.api import api_request

from services.security import (
    get_csrf_token,
    set_csrf_cookie,
    validate_csrf_token,
    disable_cache
)

from routers.users import (
    get_token,
    get_current_user
)


router = APIRouter(
    prefix="/admin",
    tags=["Администрирование"]
)

templates = Jinja2Templates(directory="html")


# Настройки

PAGE_SIZE = 20

ROLE_NAMES = {
    "admin": "Администратор",
    "teacher": "Преподаватель",
    "assistant": "Ассистент",
    "group": "Групповой аккаунт"
}

MANAGEABLE_ROLES = {
    "teacher",
    "assistant",
    "group"
}

USER_TABS = {
    "info",
    "roles",
    "code",
    "sessions"
}

CODE_PATTERN = re.compile(
    r"^[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{12}$"
)


# Модели запросов

class CreateUser(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=1,
        max_length=255
    )

    description: str | None = Field(
        default=None,
        max_length=20000
    )

    roles: list[
        Annotated[str, Field(
            min_length=1,
            max_length=64
        )]
    ] = Field(
        min_length=1,
        max_length=3
    )


class UpdateUser(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=1,
        max_length=255
    )

    description: str | None = Field(
        default=None,
        max_length=20000
    )


class AssignRole(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: str = Field(
        min_length=1,
        max_length=64
    )


# Проверка полномочий администратора

async def require_admin(request: Request):
    user = await get_current_user(request)

    if not user:
        raise HTTPException(
            status_code=303,
            headers={
                "Location": "/login"
            }
        )

    if "admin" not in user.get("roles", []):
        raise HTTPException(
            status_code=303,
            headers={
                "Location": "/"
            }
        )

    return user


# Получение и проверка данных HTML-формы

async def get_form_data(request: Request):

    async with request.form(
        max_files=0,
        max_fields=20
    ) as form:

        csrf_token = form.get("csrf_token")

        validate_csrf_token(
            request,
            csrf_token if isinstance(csrf_token, str)
            else None
        )

        return form


# Формирование ответа HTML

def render_page(
    request: Request,
    template: str,
    user: dict,
    context: dict | None = None,
    status_code: int = 200
):
    csrf_token = get_csrf_token(request)

    response = templates.TemplateResponse(
        request=request,
        name=template,
        context={
            "user": user,
            "is_admin": True,
            "csrf_token": csrf_token,
            "role_names": ROLE_NAMES,
            **(context or {})
        },
        status_code=status_code
    )

    set_csrf_cookie(response, csrf_token)

    disable_cache(response)

    return response


# Формирование сообщения об ошибке

def get_error_message(error: HTTPException):

    if error.status_code >= 500:
        return (
            "Не удалось выполнить запрос к Journal API. "
            "Попробуйте обновить страницу."
        )

    if isinstance(error.detail, str):
        return error.detail

    return "Не удалось выполнить операцию"


# Проверка ошибок авторизации

def get_authorization_redirect(
    error: HTTPException
):
    if error.status_code == 401:
        return RedirectResponse(
            "/login",
            status_code=303
        )

    return None


# Формирование ссылки на список пользователей

def users_page_url(
    q: str = "",
    page: int = 1
):
    params = {}

    if q:
        params["q"] = q

    if page > 1:
        params["page"] = page

    if not params:
        return "/admin/users"

    return (
        "/admin/users?"
        + urlencode(params)
    )


# Формирование ссылки на аккаунт пользователя

def user_page_url(
    user_id: int,
    tab: str = "info",
    show_code: bool = False,
    notice: str | None = None
):
    params = {
        "tab": tab
    }

    if show_code:
        params["show_code"] = "true"

    if notice:
        params["notice"] = notice

    return (
        f"/admin/users/{user_id}?"
        + urlencode(params)
    )


# Получение системных ролей

async def get_roles(token: str):

    roles = await api_request(
        "GET",
        "/journal/admin/roles",
        token=token
    )

    if (
        not isinstance(roles, list)
        or not all(
            isinstance(role, dict)
            and isinstance(role.get("name"), str)
            for role in roles
        )
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректный список ролей"
        )

    return roles


# Получение доступных для назначения ролей

def get_assignable_roles(
    roles: list,
    assigned_roles: list
):
    available = []

    for role in roles:

        name = role["name"]

        if role.get("is_manageable") is not True:
            continue

        if name not in MANAGEABLE_ROLES:
            continue

        if name in assigned_roles:
            continue

        if "group" in assigned_roles:
            continue

        if name == "group" and assigned_roles:
            continue

        available.append(role)

    return available


# Получение аккаунта пользователя

async def get_account(
    token: str,
    user_id: int
):
    account = await api_request(
        "GET",
        f"/journal/admin/users/{user_id}",
        token=token
    )

    if (
        not isinstance(account, dict)
        or account.get("id") != user_id
        or not isinstance(account.get("name"), str)
        or not isinstance(account.get("roles"), list)
        or type(account.get("is_active")) is not bool
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные аккаунта"
        )

    return account


# Проверка возможности управления аккаунтом

def can_manage_account(
    user: dict,
    account: dict
):
    return (
        "admin" not in account["roles"]
        or user["id"] == account["id"]
    )


# Проверка возможности удаления и деактивации

def can_delete_account(
    user: dict,
    account: dict
):
    return (
        "admin" not in account["roles"]
        and user["id"] != account["id"]
    )


# Проверка возможности изменения аккаунта

async def require_manageable_account(
    token: str,
    user: dict,
    user_id: int
):
    account = await get_account(
        token,
        user_id
    )

    if not can_manage_account(user, account):
        raise HTTPException(
            status_code=403,
            detail="Управление другим администратором запрещено"
        )

    return account


# Проверка кода доступа

def validate_access_code(result):

    code = (
        result.get("code")
        if isinstance(result, dict)
        else None
    )

    if (
        not isinstance(code, str)
        or not CODE_PATTERN.fullmatch(code)
    ):
        raise HTTPException(
            status_code=502,
            detail="Получен некорректный код доступа"
        )

    return code


# Получение списка авторизационных сеансов

async def get_sessions(
    token: str,
    user_id: int
):
    result = await api_request(
        "GET",
        f"/journal/admin/users/{user_id}/sessions",
        token=token
    )

    if (
        not isinstance(result, dict)
        or not isinstance(result.get("sessions"), list)
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректный список сеансов"
        )

    return result["sessions"]


# Формирование страницы списка пользователей

async def render_users_page(
    request: Request,
    user: dict,
    q: str = "",
    page: int = 1,
    form_error: str | None = None,
    form_data: dict | None = None,
    open_create: bool = False,
    status_code: int = 200
):
    token = get_token(request)

    q = q.strip()

    accounts = []
    roles = []

    total = 0
    total_pages = 1

    users_error = None
    roles_error = None

    offset = (page - 1) * PAGE_SIZE

    params = {
        "limit": PAGE_SIZE,
        "offset": offset
    }

    if q:
        params["q"] = q


    # Получение списка пользователей

    try:
        result = await api_request(
            "GET",
            "/journal/admin/users",
            token=token,
            params=params
        )

        if (
            not isinstance(result, dict)
            or not isinstance(result.get("users"), list)
            or type(result.get("total")) is not int
            or result["total"] < 0
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректный список пользователей"
            )

        accounts = result["users"]

        total = result["total"]

        total_pages = max(
            1,
            (total + PAGE_SIZE - 1) // PAGE_SIZE
        )

        if page > total_pages:
            return RedirectResponse(
                users_page_url(q, total_pages),
                status_code=303
            )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        users_error = get_error_message(error)

        status_code = error.status_code

        accounts = []

        total = 0
        total_pages = 1

        page = 1
        offset = 0


    # Получение доступных ролей

    try:
        system_roles = await get_roles(token)

        roles = get_assignable_roles(
            system_roles,
            []
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        roles_error = get_error_message(error)

        status_code = error.status_code


    # Формирование страницы

    return render_page(
        request=request,
        template="admin/users.html",
        user=user,
        context={
            "accounts": accounts,
            "assignable_roles": roles,

            "q": q,
            "page": page,
            "total": total,
            "total_pages": total_pages,

            "first_user": (
                offset + 1 if total else 0
            ),

            "last_user": min(
                offset + PAGE_SIZE,
                total
            ),

            "previous_url": users_page_url(
                q,
                max(1, page - 1)
            ),

            "next_url": users_page_url(
                q,
                min(total_pages, page + 1)
            ),

            "refresh_url": users_page_url(
                q,
                page
            ),

            "users_error": users_error,
            "roles_error": roles_error,
            "form_error": form_error,

            "open_create": open_create,

            "form_data": form_data or {
                "name": "",
                "description": "",
                "roles": []
            }
        },
        status_code=status_code
    )


# Страница списка пользователей

@router.get("/users")
async def admin_users(
    request: Request,

    q: str = Query(
        default="",
        max_length=255
    ),

    page: int = Query(
        default=1,
        ge=1,
        le=1000000
    ),

    user: dict = Depends(require_admin)
):
    return await render_users_page(
        request=request,
        user=user,
        q=q,
        page=page
    )


# Создание пользователя

@router.post("/users/create")
async def create_user(
    request: Request,

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = {
        "name": form.get("name", "").strip(),

        "description": (
            form.get("description", "").strip() or None
        ),

        "roles": list(
            dict.fromkeys(form.getlist("roles"))
        )
    }

    try:
        data = CreateUser.model_validate(form_data)

        if not set(data.roles).issubset(MANAGEABLE_ROLES):
            raise HTTPException(
                status_code=403,
                detail="Выбрана недоступная роль"
            )

        if "group" in data.roles and len(data.roles) > 1:
            raise HTTPException(
                status_code=400,
                detail="Групповая роль не совмещается с другими"
            )

        result = await api_request(
            "POST",
            "/journal/admin/users",
            token=token,
            json=data.model_dump()
        )

        account_id = (
            result.get("id")
            if isinstance(result, dict)
            else None
        )

        if (
            type(account_id) is not int
            or account_id <= 0
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректный ответ API"
            )

    except ValidationError:

        return await render_users_page(
            request=request,
            user=user,
            form_error=(
                "Проверьте наименование, описание "
                "и выбранные роли."
            ),
            form_data=form_data,
            open_create=True,
            status_code=422
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        if error.status_code >= 500:
            message = (
                "Не удалось подтвердить создание аккаунта. "
                "Проверьте список пользователей "
                "перед повторной попыткой."
            )

        else:
            message = get_error_message(error)

        return await render_users_page(
            request=request,
            user=user,
            form_error=message,
            form_data=form_data,
            open_create=True,
            status_code=error.status_code
        )

    return RedirectResponse(
        user_page_url(
            account_id,
            tab="code",
            show_code=True,
            notice="created"
        ),
        status_code=303
    )



# Сообщения об успешных операциях

USER_NOTICES = {
    "created": "Пользователь успешно создан",
    "updated": "Информация о пользователе обновлена",
    "unchanged": "Нет изменений для сохранения",
    "activated": "Аккаунт активирован",
    "deactivated": "Аккаунт деактивирован",
    "role_added": "Роль назначена",
    "role_removed": "Роль снята",
    "role_code_changed": "Роли изменены. Код доступа обновлён",
    "code_updated": "Код доступа обновлён",
    "session_terminated": "Авторизационный сеанс завершён",
    "sessions_terminated": "Все авторизационные сеансы завершены"
}


# Формирование страницы аккаунта

async def render_user_page(
    request: Request,
    user: dict,
    user_id: int,
    tab: str = "info",
    show_code: bool = False,
    notice: str | None = None,
    error_message: str | None = None,
    form_data: dict | None = None,
    status_code: int = 200
):
    token = get_token(request)

    account = None

    roles = []
    available_roles = []
    role_info = {}

    sessions = []
    sessions_loaded = False

    access_code = None

    is_self = user["id"] == user_id

    is_protected = False

    manageable = False
    deletable = False

    if tab not in USER_TABS:
        tab = "info"


    # Получение информации об аккаунте

    try:
        account = await get_account(
            token,
            user_id
        )

        is_protected = (
            "admin" in account["roles"]
        )

        manageable = can_manage_account(
            user,
            account
        )

        deletable = can_delete_account(
            user,
            account
        )


        # Получение ролей

        if tab == "roles":

            roles = await get_roles(token)

            role_info = {
                role["name"]: role
                for role in roles
            }

            if manageable:
                available_roles = get_assignable_roles(
                    roles,
                    account["roles"]
                )


        # Получение кода доступа

        if (
            tab == "code"
            and manageable
            and show_code
        ):
            result = await api_request(
                "GET",
                f"/journal/admin/users/{user_id}/code",
                token=token
            )

            access_code = validate_access_code(result)


        # Получение авторизационных сеансов

        if tab == "sessions" and manageable:

            sessions = await get_sessions(
                token,
                user_id
            )

            sessions_loaded = True


    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        if error.status_code == 404 and account is None:
            raise

        if not error_message:
            error_message = get_error_message(error)

        status_code = error.status_code


    # Формирование страницы

    return render_page(
        request=request,
        template="admin/user.html",
        user=user,
        context={
            "user_id": user_id,
            "account": account,

            "tab": tab,

            "is_self": is_self,
            "is_protected": is_protected,

            "can_manage": manageable,
            "can_delete": deletable,

            "roles": roles,
            "role_info": role_info,
            "available_roles": available_roles,

            "sessions": sessions,
            "sessions_total": (
                len(sessions)
                if sessions_loaded
                else None
            ),

            "sessions_loaded": sessions_loaded,

            "access_code": access_code,
            "own_code_result": False,

            "notice": USER_NOTICES.get(notice),

            "error_message": error_message,

            "form_data": (
                form_data
                if form_data is not None
                else {
                    "name": account["name"] if account else "",

                    "description": (
                        account.get("description") or ""
                        if account else ""
                    )
                }
            )
        },
        status_code=status_code
    )


# Отображение ошибки операции

async def render_user_error(
    request: Request,
    user: dict,
    user_id: int,
    tab: str,
    error: HTTPException,
    form_data: dict | None = None
):
    redirect = get_authorization_redirect(error)

    if redirect is not None:
        return redirect

    return await render_user_page(
        request=request,
        user=user,
        user_id=user_id,
        tab=tab,
        error_message=get_error_message(error),
        form_data=form_data,
        status_code=error.status_code
    )


# Страница управления аккаунтом

@router.get("/users/{user_id}")
async def admin_user(
    request: Request,

    user_id: int = Path(gt=0),

    tab: str = Query(
        default="info",
        max_length=16
    ),

    show_code: bool = False,

    notice: str | None = Query(
        default=None,
        max_length=64
    ),

    user: dict = Depends(require_admin)
):
    return await render_user_page(
        request=request,
        user=user,
        user_id=user_id,
        tab=tab,
        show_code=show_code,
        notice=notice
    )


# Редактирование пользователя

@router.post("/users/{user_id}/update")
async def update_user(
    request: Request,

    user_id: int = Path(gt=0),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = {
        "name": form.get("name", "").strip(),

        "description": (
            form.get("description", "").strip() or None
        )
    }

    try:
        account = await require_manageable_account(
            token,
            user,
            user_id
        )

        data = UpdateUser.model_validate(form_data)

        changes = {}

        if data.name != account["name"]:
            changes["name"] = data.name

        if data.description != account.get("description"):
            changes["description"] = data.description

        if not changes:
            return RedirectResponse(
                user_page_url(
                    user_id,
                    notice="unchanged"
                ),
                status_code=303
            )

        await api_request(
            "PATCH",
            f"/journal/admin/users/{user_id}",
            token=token,
            json=changes
        )

    except ValidationError:

        return await render_user_page(
            request=request,
            user=user,
            user_id=user_id,
            tab="info",
            form_data=form_data,
            error_message=(
                "Проверьте наименование и описание аккаунта"
            ),
            status_code=422
        )

    except HTTPException as error:

        return await render_user_error(
            request,
            user,
            user_id,
            "info",
            error,
            form_data=form_data
        )

    return RedirectResponse(
        user_page_url(
            user_id,
            notice="updated"
        ),
        status_code=303
    )


# Активация и деактивация пользователя

@router.post("/users/{user_id}/activity")
async def update_user_activity(
    request: Request,

    user_id: int = Path(gt=0),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    try:
        account = await get_account(
            token,
            user_id
        )

        if not can_delete_account(user, account):
            raise HTTPException(
                status_code=403,
                detail="Изменение активности аккаунта запрещено"
            )

        value = form.get("is_active")

        if value not in ("true", "false"):
            raise HTTPException(
                status_code=422,
                detail="Некорректное состояние аккаунта"
            )

        is_active = value == "true"

        await api_request(
            "PATCH",
            f"/journal/admin/users/{user_id}",
            token=token,
            json={
                "is_active": is_active
            }
        )

    except HTTPException as error:

        return await render_user_error(
            request,
            user,
            user_id,
            "info",
            error
        )

    return RedirectResponse(
        user_page_url(
            user_id,
            notice=(
                "activated"
                if is_active
                else "deactivated"
            )
        ),
        status_code=303
    )


# Удаление пользователя

@router.post("/users/{user_id}/delete")
async def delete_user(
    request: Request,

    user_id: int = Path(gt=0),

    user: dict = Depends(require_admin)
):
    await get_form_data(request)

    token = get_token(request)

    try:
        account = await get_account(
            token,
            user_id
        )

        if not can_delete_account(user, account):
            raise HTTPException(
                status_code=403,
                detail="Удаление аккаунта запрещено"
            )

        await api_request(
            "DELETE",
            f"/journal/admin/users/{user_id}",
            token=token
        )

    except HTTPException as error:

        return await render_user_error(
            request,
            user,
            user_id,
            "info",
            error
        )

    return RedirectResponse(
        "/admin/users",
        status_code=303
    )


# Назначение роли

@router.post("/users/{user_id}/add-role")
async def add_user_role(
    request: Request,

    user_id: int = Path(gt=0),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    try:
        account = await require_manageable_account(
            token,
            user,
            user_id
        )

        data = AssignRole.model_validate({
            "role": form.get("role")
        })

        roles = await get_roles(token)

        available_roles = get_assignable_roles(
            roles,
            account["roles"]
        )

        available_names = {
            role["name"]
            for role in available_roles
        }

        if data.role not in available_names:
            raise HTTPException(
                status_code=400,
                detail="Назначение выбранной роли невозможно"
            )

        result = await api_request(
            "POST",
            f"/journal/admin/users/{user_id}/roles",
            token=token,
            json=data.model_dump()
        )

    except ValidationError:

        return await render_user_page(
            request=request,
            user=user,
            user_id=user_id,
            tab="roles",
            error_message="Выберите корректную роль",
            status_code=422
        )

    except HTTPException as error:

        return await render_user_error(
            request,
            user,
            user_id,
            "roles",
            error
        )


    # При изменении собственных ролей
    # текущий сеанс завершается

    if user["id"] == user_id:
        return RedirectResponse(
            "/login",
            status_code=303
        )

    return RedirectResponse(
        user_page_url(
            user_id,
            tab="roles",
            notice=(
                "role_code_changed"
                if result.get("code_rotated")
                else "role_added"
            )
        ),
        status_code=303
    )


# Снятие роли

@router.post("/users/{user_id}/remove-role")
async def remove_user_role(
    request: Request,

    user_id: int = Path(gt=0),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    try:
        account = await require_manageable_account(
            token,
            user,
            user_id
        )

        data = AssignRole.model_validate({
            "role": form.get("role")
        })

        if data.role not in MANAGEABLE_ROLES:
            raise HTTPException(
                status_code=403,
                detail="Снятие выбранной роли запрещено"
            )

        if data.role not in account["roles"]:
            raise HTTPException(
                status_code=404,
                detail="Роль не назначена пользователю"
            )

        roles = await get_roles(token)

        manageable_roles = {
            role["name"]
            for role in roles
            if role.get("is_manageable") is True
        }

        if data.role not in manageable_roles:
            raise HTTPException(
                status_code=403,
                detail="Снятие выбранной роли запрещено"
            )

        result = await api_request(
            "DELETE",
            f"/journal/admin/users/{user_id}/roles/{data.role}",
            token=token
        )

    except ValidationError:

        return await render_user_page(
            request=request,
            user=user,
            user_id=user_id,
            tab="roles",
            error_message="Указана некорректная роль",
            status_code=422
        )

    except HTTPException as error:

        return await render_user_error(
            request,
            user,
            user_id,
            "roles",
            error
        )

    if user["id"] == user_id:
        return RedirectResponse(
            "/login",
            status_code=303
        )

    return RedirectResponse(
        user_page_url(
            user_id,
            tab="roles",
            notice=(
                "role_code_changed"
                if result.get("code_rotated")
                else "role_removed"
            )
        ),
        status_code=303
    )


# Генерация нового кода доступа

@router.post("/users/{user_id}/regenerate-code")
async def regenerate_user_code(
    request: Request,

    user_id: int = Path(gt=0),

    user: dict = Depends(require_admin)
):
    await get_form_data(request)

    token = get_token(request)

    is_self = user["id"] == user_id


    # Проверка возможности управления аккаунтом

    try:
        await require_manageable_account(
            token,
            user,
            user_id
        )

    except HTTPException as error:

        return await render_user_error(
            request,
            user,
            user_id,
            "code",
            error
        )


    # Генерация нового кода

    try:
        result = await api_request(
            "POST",
            f"/journal/admin/users/{user_id}/code",
            token=token
        )

        code = validate_access_code(result)

    except HTTPException as error:

        # При сетевой ошибке собственный код
        # уже мог быть изменён на стороне API

        if is_self and error.status_code >= 500:

            return render_page(
                request=request,
                template="admin/user.html",
                user=user,
                context={
                    "user_id": user_id,
                    "own_code_result": True,
                    "access_code": None,

                    "error_message": (
                        "Не удалось подтвердить обновление кода. "
                        "Код мог быть изменён. "
                        "Не повторяйте операцию вслепую. "
                        "При потере доступа потребуется "
                        "восстановление через сервер."
                    )
                },
                status_code=error.status_code
            )

        return await render_user_error(
            request,
            user,
            user_id,
            "code",
            error
        )


    # Отображение нового собственного кода
    # без повторных авторизованных запросов

    if is_self:

        return render_page(
            request=request,
            template="admin/user.html",
            user=user,
            context={
                "user_id": user_id,
                "own_code_result": True,
                "access_code": code,
                "error_message": None
            }
        )


    # Переход на вкладку кода другого пользователя

    return RedirectResponse(
        user_page_url(
            user_id,
            tab="code",
            show_code=True,
            notice="code_updated"
        ),
        status_code=303
    )


# Завершение конкретного сеанса

@router.post("/users/{user_id}/terminate-session")
async def terminate_user_session(
    request: Request,

    user_id: int = Path(gt=0),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    try:
        await require_manageable_account(
            token,
            user,
            user_id
        )

        session_id = form.get("session_id", "")

        if (
            not session_id.isascii()
            or not session_id.isdigit()
            or len(session_id) > 20
            or int(session_id) <= 0
            or int(session_id) > 18446744073709551615
        ):
            raise HTTPException(
                status_code=422,
                detail="Некорректный идентификатор сеанса"
            )

        session_id = int(session_id)

        await api_request(
            "DELETE",
            f"/journal/admin/users/{user_id}/sessions/{session_id}",
            token=token
        )

    except HTTPException as error:

        return await render_user_error(
            request,
            user,
            user_id,
            "sessions",
            error
        )


    # Если был завершён текущий сеанс,
    # при открытии страницы require_admin
    # перенаправит пользователя на авторизацию

    return RedirectResponse(
        user_page_url(
            user_id,
            tab="sessions",
            notice="session_terminated"
        ),
        status_code=303
    )


# Завершение всех сеансов пользователя

@router.post("/users/{user_id}/terminate-all")
async def terminate_all_user_sessions(
    request: Request,

    user_id: int = Path(gt=0),

    user: dict = Depends(require_admin)
):
    await get_form_data(request)

    token = get_token(request)

    try:
        await require_manageable_account(
            token,
            user,
            user_id
        )

        await api_request(
            "DELETE",
            f"/journal/admin/users/{user_id}/sessions",
            token=token
        )

    except HTTPException as error:

        return await render_user_error(
            request,
            user,
            user_id,
            "sessions",
            error
        )

    if user["id"] == user_id:
        return RedirectResponse(
            "/login",
            status_code=303
        )

    return RedirectResponse(
        user_page_url(
            user_id,
            tab="sessions",
            notice="sessions_terminated"
        ),
        status_code=303
    )