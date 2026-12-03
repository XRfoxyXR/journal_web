from urllib.parse import urlencode

from fastapi import (
    APIRouter,
    Request,
    HTTPException,
    Depends,
    Query,
    Path
)

from fastapi.responses import RedirectResponse

from services.api import api_request
from services.security import validate_csrf_token

from routers.users import get_token

from routers.admin import (
    require_admin,
    get_form_data,
    render_page,
    get_error_message,
    get_authorization_redirect
)

from routers.journals import (
    get_groups,
    get_journal,
    get_directory,
    validate_journal,
    get_text_field
)


router = APIRouter(
    prefix="/admin/access",
    tags=["Управление доступом"]
)


# настройки

PAGE_SIZE = 20

MAX_ID = 18446744073709551615

MAX_TOPIC_PERMISSIONS = 5000

NOTICES = {
    "group_assigned": "Доступ к учебной группе предоставлен",
    "group_removed": "Доступ к учебной группе отозван",

    "journal_assigned": "Доступ к учебному журналу предоставлен",
    "journal_removed": "Доступ к учебному журналу отозван",

    "topics_updated": "Разрешения ассистента обновлены",

    "unchanged": "Нет изменений для сохранения"
}


# формирование ссылки на главную страницу

def access_page_url(
    user_q: str = "",
    journal_q: str = "",
    user_page: int = 1,
    journal_page: int = 1
):
    params = {}

    if user_q:
        params["user_q"] = user_q

    if journal_q:
        params["journal_q"] = journal_q

    if user_page > 1:
        params["user_page"] = user_page

    if journal_page > 1:
        params["journal_page"] = journal_page

    if not params:
        return "/admin/access"

    return (
        "/admin/access?"
        + urlencode(params)
    )


# формирование ссылки на назначения пользователя

def user_access_url(
    user_id: int,
    notice: str | None = None
):
    url = f"/admin/access/users/{user_id}"

    if notice:
        url += "?" + urlencode({
            "notice": notice
        })

    return url


# формирование ссылки на разрешения ассистента

def topic_permissions_url(
    user_id: int,
    journal_id: int,
    notice: str | None = None
):
    url = (
        f"/admin/access/users/{user_id}"
        f"/journals/{journal_id}/topics"
    )

    if notice:
        url += "?" + urlencode({
            "notice": notice
        })

    return url


# проверка идентификатора

def parse_id(value: str):
    if (
        not isinstance(value, str)
        or not value.isascii()
        or not value.isdigit()
        or len(value) > 20
    ):
        raise HTTPException(
            status_code=422,
            detail="Некорректный идентификатор"
        )

    result = int(value)

    if result <= 0 or result > MAX_ID:
        raise HTTPException(
            status_code=422,
            detail="Некорректный идентификатор"
        )

    return result


# проверка данных пользователя

def validate_access_user(user: dict):
    if (
        not isinstance(user, dict)

        or type(user.get("id")) is not int
        or user["id"] <= 0

        or not isinstance(user.get("name"), str)

        or type(user.get("is_active")) is not bool

        or not isinstance(user.get("roles"), list)

        or not all(
            isinstance(role, str)
            for role in user["roles"]
        )
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные пользователя"
        )

    return user


# проверка списка записей

def validate_list_response(
    result: dict,
    result_key: str
):
    if (
        not isinstance(result, dict)
        or not isinstance(result.get(result_key), list)
        or type(result.get("total")) is not int
        or result["total"] < 0
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные списка"
        )

    return result


# получение списка пользователей

async def get_users(
    token: str,
    q: str = "",
    page: int = 1
):
    params = {
        "limit": PAGE_SIZE,
        "offset": (page - 1) * PAGE_SIZE
    }

    if q:
        params["q"] = q

    result = await api_request(
        "GET",
        "/journal/admin/users",
        token=token,
        params=params
    )

    result = validate_list_response(
        result,
        "users"
    )

    result["users"] = [
        validate_access_user(user)
        for user in result["users"]
    ]

    return result


# получение списка учебных журналов

async def get_journals(
    token: str,
    q: str = "",
    page: int = 1
):
    params = {
        "limit": PAGE_SIZE,
        "offset": (page - 1) * PAGE_SIZE
    }

    if q:
        params["q"] = q

    result = await api_request(
        "GET",
        "/journal/journals",
        token=token,
        params=params
    )

    result = validate_list_response(
        result,
        "journals"
    )

    result["journals"] = [
        validate_journal(journal)
        for journal in result["journals"]
    ]

    return result


# получение всех учебных журналов

async def get_all_journals(token: str):
    return await get_directory(
        token=token,
        path="/journal/journals",
        result_key="journals",
        validator=validate_journal
    )


# получение назначений пользователя

async def get_user_access(
    token: str,
    user_id: int
):
    result = await api_request(
        "GET",
        f"/journal/access/users/{user_id}",
        token=token
    )

    if (
        not isinstance(result, dict)
        or not isinstance(result.get("user"), dict)
        or not isinstance(result.get("groups"), list)
        or not isinstance(result.get("journals"), list)
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные назначений пользователя"
        )

    access_user = validate_access_user(
        result["user"]
    )

    if access_user["id"] != user_id:
        raise HTTPException(
            status_code=502,
            detail="Некорректный идентификатор пользователя"
        )

    return result


# получение пользователей учебного журнала

async def get_journal_users(
    token: str,
    journal_id: int
):
    result = await api_request(
        "GET",
        f"/journal/access/journals/{journal_id}/users",
        token=token
    )

    result = validate_list_response(
        result,
        "users"
    )

    if result.get("journal_id") != journal_id:
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные учебного журнала"
        )

    return result


# получение разрешений ассистента

async def get_topic_permissions(
    token: str,
    user_id: int,
    journal_id: int
):
    result = await api_request(
        "GET",
        (
            f"/journal/access/users/{user_id}"
            f"/journals/{journal_id}/topics"
        ),
        token=token
    )

    if (
        not isinstance(result, dict)

        or result.get("user_id") != user_id
        or result.get("journal_id") != journal_id

        or not isinstance(result.get("topics"), list)
        or not isinstance(result.get("allowed_topic_ids"), list)

        or type(result.get("total")) is not int
        or type(result.get("allowed_count")) is not int
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные разрешений ассистента"
        )

    for topic in result["topics"]:

        if (
            not isinstance(topic, dict)

            or type(topic.get("id")) is not int
            or topic["id"] <= 0

            or not isinstance(topic.get("name"), str)

            or type(topic.get("position")) is not int

            or type(topic.get("is_allowed")) is not bool
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректные данные темы"
            )

    return result


# проверка возможности изменения назначений

def can_manage_access(
    admin: dict,
    access_user: dict
):
    return (
        "admin" not in access_user["roles"]
        or access_user["id"] == admin["id"]
    )


# получение прав управления назначениями

def get_access_flags(
    admin: dict,
    access_user: dict
):
    roles = set(
        access_user["roles"]
    )

    can_manage = can_manage_access(
        admin,
        access_user
    )

    valid_roles = not (
        "group" in roles
        and len(roles) > 1
    )

    return {
        "can_manage_access": can_manage,

        "can_assign_groups": (
            can_manage
            and valid_roles
            and "group" in roles
        ),

        "can_assign_journals": (
            can_manage
            and valid_roles
            and bool(
                roles.intersection({
                    "teacher",
                    "assistant"
                })
            )
        ),

        "can_manage_topics": (
            can_manage
            and valid_roles
            and "assistant" in roles
        )
    }


# главная страница управления доступом

@router.get("")
async def admin_access(
    request: Request,

    user_q: str = Query(
        default="",
        max_length=255
    ),

    journal_q: str = Query(
        default="",
        max_length=255
    ),

    user_page: int = Query(
        default=1,
        ge=1,
        le=1000000
    ),

    journal_page: int = Query(
        default=1,
        ge=1,
        le=1000000
    ),

    user: dict = Depends(require_admin)
):
    token = get_token(request)

    user_q = user_q.strip()
    journal_q = journal_q.strip()

    users = []
    journals = []

    users_total = 0
    journals_total = 0

    users_error = None
    journals_error = None

    status_code = 200


    # получение пользователей

    try:

        result = await get_users(
            token=token,
            q=user_q,
            page=user_page
        )

        users = result["users"]

        users_total = result["total"]

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        users_error = get_error_message(error)

        status_code = error.status_code


    # получение учебных журналов

    try:

        result = await get_journals(
            token=token,
            q=journal_q,
            page=journal_page
        )

        journals = result["journals"]

        journals_total = result["total"]

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        journals_error = get_error_message(error)

        if status_code < 400:
            status_code = error.status_code


    # расчёт количества страниц

    user_total_pages = max(
        1,
        (users_total + PAGE_SIZE - 1) // PAGE_SIZE
    )

    journal_total_pages = max(
        1,
        (journals_total + PAGE_SIZE - 1) // PAGE_SIZE
    )


    # проверка текущих страниц

    if (
        not users_error
        and not journals_error
        and (
            user_page > user_total_pages
            or journal_page > journal_total_pages
        )
    ):
        return RedirectResponse(
            access_page_url(
                user_q=user_q,
                journal_q=journal_q,

                user_page=min(
                    user_page,
                    user_total_pages
                ),

                journal_page=min(
                    journal_page,
                    journal_total_pages
                )
            ),
            status_code=303
        )


    # формирование ссылок пагинации

    def page_url(
        users_page: int,
        journals_page: int
    ):
        return access_page_url(
            user_q=user_q,
            journal_q=journal_q,
            user_page=users_page,
            journal_page=journals_page
        )


    # формирование HTML

    return render_page(
        request=request,
        template="admin/access.html",
        user=user,
        context={
            "users": users,
            "journals": journals,

            "user_q": user_q,
            "journal_q": journal_q,

            "users_total": users_total,
            "journals_total": journals_total,

            "user_page": user_page,
            "journal_page": journal_page,

            "user_total_pages": user_total_pages,
            "journal_total_pages": journal_total_pages,

            "users_error": users_error,
            "journals_error": journals_error,

            "user_previous_url": page_url(
                max(1, user_page - 1),
                journal_page
            ),

            "user_next_url": page_url(
                min(user_total_pages, user_page + 1),
                journal_page
            ),

            "journal_previous_url": page_url(
                user_page,
                max(1, journal_page - 1)
            ),

            "journal_next_url": page_url(
                user_page,
                min(journal_total_pages, journal_page + 1)
            )
        },
        status_code=status_code
    )


# формирование страницы назначений пользователя

async def render_user_access_page(
    request: Request,
    user: dict,
    user_id: int,
    notice: str | None = None,
    error_message: str | None = None,
    form_error: str | None = None,
    open_group_form: bool = False,
    open_journal_form: bool = False,
    selected_group_id: str = "",
    selected_journal_id: str = "",
    status_code: int = 200
):
    token = get_token(request)

    access_user = None

    assigned_groups = []
    assigned_journals = []

    available_groups = []
    available_journals = []

    access_error = None

    groups_error = None
    journals_error = None

    flags = {
        "can_manage_access": False,
        "can_assign_groups": False,
        "can_assign_journals": False,
        "can_manage_topics": False
    }


    # получение назначений пользователя

    try:

        result = await get_user_access(
            token,
            user_id
        )

        access_user = result["user"]

        assigned_groups = result["groups"]

        assigned_journals = result["journals"]

        flags = get_access_flags(
            user,
            access_user
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        access_error = get_error_message(error)

        status_code = error.status_code


    # получение доступных учебных групп

    if flags["can_assign_groups"]:

        try:

            groups = await get_groups(token)

            assigned_group_ids = {
                group["group_id"]
                for group in assigned_groups
            }

            available_groups = [
                group
                for group in groups
                if group["id"] not in assigned_group_ids
            ]

        except HTTPException as error:

            redirect = get_authorization_redirect(error)

            if redirect is not None:
                return redirect

            groups_error = get_error_message(error)

            if status_code < 400:
                status_code = error.status_code


    # получение доступных учебных журналов

    if flags["can_assign_journals"]:

        try:

            journals = await get_all_journals(token)

            assigned_journal_ids = {
                journal["journal_id"]
                for journal in assigned_journals
            }

            available_journals = [
                journal
                for journal in journals
                if journal["id"] not in assigned_journal_ids
            ]

        except HTTPException as error:

            redirect = get_authorization_redirect(error)

            if redirect is not None:
                return redirect

            journals_error = get_error_message(error)

            if status_code < 400:
                status_code = error.status_code


    # формирование HTML

    return render_page(
        request=request,
        template="admin/access_user.html",
        user=user,
        context={
            "user_id": user_id,

            "access_user": access_user,

            "assigned_groups": assigned_groups,
            "assigned_journals": assigned_journals,

            "available_groups": available_groups,
            "available_journals": available_journals,

            "notice": NOTICES.get(notice),

            "access_error": access_error,

            "groups_error": groups_error,
            "journals_error": journals_error,

            "error_message": error_message,
            "form_error": form_error,

            "open_group_form": open_group_form,
            "open_journal_form": open_journal_form,

            "selected_group_id": selected_group_id,
            "selected_journal_id": selected_journal_id,

            **flags
        },
        status_code=status_code
    )


# страница назначений пользователя

@router.get("/users/{user_id}")
async def admin_user_access(
    request: Request,

    user_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    notice: str | None = Query(
        default=None,
        max_length=64
    ),

    user: dict = Depends(require_admin)
):
    return await render_user_access_page(
        request=request,
        user=user,
        user_id=user_id,
        notice=notice
    )


# назначение доступа к учебной группе

@router.post("/users/{user_id}/groups/assign")
async def assign_group(
    request: Request,

    user_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    selected_group_id = get_text_field(
        form,
        "group_id"
    )

    try:

        group_id = parse_id(
            selected_group_id
        )

        await api_request(
            "POST",
            f"/journal/access/users/{user_id}/groups",
            token=token,
            json={
                "group_id": group_id
            }
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_user_access_page(
            request=request,
            user=user,
            user_id=user_id,

            form_error=get_error_message(error),

            open_group_form=True,

            selected_group_id=selected_group_id,

            status_code=error.status_code
        )

    return RedirectResponse(
        user_access_url(
            user_id,
            "group_assigned"
        ),
        status_code=303
    )


# отзыв доступа к учебной группе

@router.post("/users/{user_id}/groups/{group_id}/remove")
async def remove_group_access(
    request: Request,

    user_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    group_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    user: dict = Depends(require_admin)
):
    await get_form_data(request)

    token = get_token(request)

    try:

        await api_request(
            "DELETE",
            (
                f"/journal/access/users/{user_id}"
                f"/groups/{group_id}"
            ),
            token=token
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_user_access_page(
            request=request,
            user=user,
            user_id=user_id,

            error_message=get_error_message(error),

            status_code=error.status_code
        )

    return RedirectResponse(
        user_access_url(
            user_id,
            "group_removed"
        ),
        status_code=303
    )


# назначение доступа к учебному журналу

@router.post("/users/{user_id}/journals/assign")
async def assign_journal(
    request: Request,

    user_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    selected_journal_id = get_text_field(
        form,
        "journal_id"
    )

    try:

        journal_id = parse_id(
            selected_journal_id
        )

        await api_request(
            "POST",
            f"/journal/access/users/{user_id}/journals",
            token=token,
            json={
                "journal_id": journal_id
            }
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_user_access_page(
            request=request,
            user=user,
            user_id=user_id,

            form_error=get_error_message(error),

            open_journal_form=True,

            selected_journal_id=selected_journal_id,

            status_code=error.status_code
        )

    return RedirectResponse(
        user_access_url(
            user_id,
            "journal_assigned"
        ),
        status_code=303
    )


# отзыв доступа к учебному журналу

@router.post("/users/{user_id}/journals/{journal_id}/remove")
async def remove_journal_access(
    request: Request,

    user_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    user: dict = Depends(require_admin)
):
    await get_form_data(request)

    token = get_token(request)

    try:

        await api_request(
            "DELETE",
            (
                f"/journal/access/users/{user_id}"
                f"/journals/{journal_id}"
            ),
            token=token
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_user_access_page(
            request=request,
            user=user,
            user_id=user_id,

            error_message=get_error_message(error),

            status_code=error.status_code
        )

    return RedirectResponse(
        user_access_url(
            user_id,
            "journal_removed"
        ),
        status_code=303
    )


# страница пользователей учебного журнала

@router.get("/journals/{journal_id}")
async def admin_journal_access(
    request: Request,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    user: dict = Depends(require_admin)
):
    token = get_token(request)

    journal = None

    assigned_users = []

    total = 0

    journal_error = None
    users_error = None

    status_code = 200


    # получение информации о журнале

    try:

        journal = await get_journal(
            token,
            journal_id
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        journal_error = get_error_message(error)

        status_code = error.status_code


    # получение назначенных пользователей

    if journal is not None:

        try:

            result = await get_journal_users(
                token,
                journal_id
            )

            assigned_users = result["users"]

            total = result["total"]

        except HTTPException as error:

            redirect = get_authorization_redirect(error)

            if redirect is not None:
                return redirect

            users_error = get_error_message(error)

            status_code = error.status_code


    # формирование HTML

    return render_page(
        request=request,
        template="admin/access_journal.html",
        user=user,
        context={
            "journal": journal,

            "journal_id": journal_id,

            "assigned_users": assigned_users,

            "total": total,

            "journal_error": journal_error,
            "users_error": users_error
        },
        status_code=status_code
    )


# формирование страницы разрешений ассистента

async def render_topic_permissions_page(
    request: Request,
    user: dict,
    user_id: int,
    journal_id: int,
    notice: str | None = None,
    error_message: str | None = None,
    selected_topic_ids: list[int] | None = None,
    status_code: int = 200
):
    token = get_token(request)

    access_user = None
    journal = None

    topics = []

    allowed_topic_ids = []

    total = 0
    allowed_count = 0

    access_error = None

    can_manage = False


    # получение данных пользователя и журнала

    try:

        result = await get_user_access(
            token,
            user_id
        )

        access_user = result["user"]

        journal = await get_journal(
            token,
            journal_id
        )

        flags = get_access_flags(
            user,
            access_user
        )

        can_manage = flags["can_manage_topics"]


        # получение разрешений

        result = await get_topic_permissions(
            token,
            user_id,
            journal_id
        )

        topics = result["topics"]

        total = result["total"]

        allowed_count = result["allowed_count"]

        allowed_topic_ids = result["allowed_topic_ids"]

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        access_error = get_error_message(error)

        can_manage = False

        status_code = error.status_code


    # восстановление данных формы при ошибке

    if selected_topic_ids is None:

        selected_topic_ids = allowed_topic_ids


    # формирование HTML

    return render_page(
        request=request,
        template="admin/access_topics.html",
        user=user,
        context={
            "access_user": access_user,

            "journal": journal,

            "user_id": user_id,
            "journal_id": journal_id,

            "topics": topics,

            "total": total,

            "allowed_count": allowed_count,

            "allowed_topic_ids": allowed_topic_ids,

            "selected_topic_ids": set(
                selected_topic_ids
            ),

            "can_manage_topics": can_manage,

            "max_topic_permissions": MAX_TOPIC_PERMISSIONS,

            "notice": NOTICES.get(notice),

            "access_error": access_error,

            "error_message": error_message
        },
        status_code=status_code
    )


# страница разрешений ассистента

@router.get("/users/{user_id}/journals/{journal_id}/topics")
async def admin_topic_permissions(
    request: Request,

    user_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    notice: str | None = Query(
        default=None,
        max_length=64
    ),

    user: dict = Depends(require_admin)
):
    return await render_topic_permissions_page(
        request=request,
        user=user,

        user_id=user_id,
        journal_id=journal_id,

        notice=notice
    )


# получение данных формы разрешений

async def get_topic_permission_form(request: Request):

    async with request.form(
        max_files=0,
        max_fields=MAX_TOPIC_PERMISSIONS + 1
    ) as form:

        csrf_token = form.get("csrf_token")

        validate_csrf_token(
            request,
            csrf_token if isinstance(csrf_token, str) else None
        )

        topic_values = form.getlist("topic_ids")

        if len(topic_values) > MAX_TOPIC_PERMISSIONS:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Превышено допустимое "
                    "количество разрешений на темы"
                )
            )

        topic_ids = [
            parse_id(value)
            for value in topic_values
        ]

        if len(topic_ids) != len(set(topic_ids)):
            raise HTTPException(
                status_code=422,
                detail="Список содержит повторяющиеся темы"
            )

    return topic_ids


# сохранение разрешений ассистента

@router.post(
    "/users/{user_id}/journals/{journal_id}/topics/update"
)
async def update_topic_permissions(
    request: Request,

    user_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    user: dict = Depends(require_admin)
):
    token = get_token(request)

    topic_ids = None

    try:

        # получение выбранных тем

        topic_ids = await get_topic_permission_form(
            request
        )


        # получение текущих разрешений

        result = await get_topic_permissions(
            token,
            user_id,
            journal_id
        )


        # проверка принадлежности тем

        available_topic_ids = {
            topic["id"]
            for topic in result["topics"]
        }

        if not set(topic_ids).issubset(
            available_topic_ids
        ):
            raise HTTPException(
                status_code=422,
                detail=(
                    "Некоторые выбранные темы "
                    "не принадлежат дисциплине журнала"
                )
            )


        # проверка наличия изменений

        if set(topic_ids) == set(
            result["allowed_topic_ids"]
        ):
            return RedirectResponse(
                topic_permissions_url(
                    user_id,
                    journal_id,
                    "unchanged"
                ),
                status_code=303
            )


        # сохранение разрешений

        await api_request(
            "PUT",
            (
                f"/journal/access/users/{user_id}"
                f"/journals/{journal_id}/topics"
            ),
            token=token,
            json={
                "topic_ids": topic_ids
            }
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        if error.status_code == 403:
            raise

        message = get_error_message(error)

        if isinstance(error.detail, dict):

            detail_message = error.detail.get(
                "message"
            )

            if isinstance(detail_message, str):
                message = detail_message

        return await render_topic_permissions_page(
            request=request,
            user=user,

            user_id=user_id,
            journal_id=journal_id,

            error_message=message,

            selected_topic_ids=topic_ids,

            status_code=error.status_code
        )

    return RedirectResponse(
        topic_permissions_url(
            user_id,
            journal_id,
            "topics_updated"
        ),
        status_code=303
    )