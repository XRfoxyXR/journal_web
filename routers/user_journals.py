from urllib.parse import urlencode

from fastapi import (
    APIRouter,
    Request,
    HTTPException,
    Query,
    Path
)

from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from services.api import api_request
from services.security import disable_cache

from routers.users import (
    get_current_user,
    get_token
)

from routers.admin import (
    get_error_message,
    get_authorization_redirect
)

from routers.journals import (
    MAX_ID,
    get_journal,
    get_directory,
    validate_journal,
    parse_number_filter,
    parse_period_filter,
    parse_active_filter
)


router = APIRouter(
    prefix="/journals",
    tags=["Учебные журналы пользователя"]
)

templates = Jinja2Templates(directory="html")


# настройки

PAGE_SIZE = 20


# формирование ссылки на страницу журналов

def journals_page_url(
    q: str = "",
    page: int = 1,
    group_id: int | None = None,
    years_id: int | None = None,
    course_number: str | None = None,
    semester: str | None = None,
    is_active: bool | None = None
):
    params = {}

    if q:
        params["q"] = q

    if page > 1:
        params["page"] = page

    if group_id is not None:
        params["group_id"] = group_id

    if years_id is not None:
        params["years_id"] = years_id

    if course_number is not None:
        params["course_number"] = course_number

    if semester is not None:
        params["semester"] = semester

    if is_active is not None:
        params["is_active"] = (
            "true" if is_active else "false"
        )

    if not params:
        return "/journals"

    return (
        "/journals?"
        + urlencode(params)
    )


# получение доступных учебных журналов

async def get_journals(
    token: str,
    q: str = "",
    page: int = 1,
    group_id: int | None = None,
    years_id: int | None = None,
    course_number: str | None = None,
    semester: str | None = None,
    is_active: bool | None = None
):
    params = {
        "limit": PAGE_SIZE,
        "offset": (page - 1) * PAGE_SIZE
    }

    filters = {
        "q": q,
        "group_id": group_id,
        "years_id": years_id,
        "course_number": course_number,
        "semester": semester,
        "is_active": is_active
    }

    for field, value in filters.items():

        if value is not None and value != "":
            params[field] = value

    result = await api_request(
        "GET",
        "/journal/journals/my",
        token=token,
        params=params
    )

    if (
        not isinstance(result, dict)
        or not isinstance(result.get("journals"), list)
        or type(result.get("total")) is not int
        or result["total"] < 0
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректный список учебных журналов"
        )

    result["journals"] = [
        validate_journal(journal)
        for journal in result["journals"]
    ]

    return result


# получение справочников доступных журналов

async def get_journal_directories(token: str):
    journals = await get_directory(
        token=token,
        path="/journal/journals/my",
        result_key="journals",
        validator=validate_journal
    )

    groups = {}
    years = {}

    for journal in journals:

        groups[journal["group_id"]] = {
            "id": journal["group_id"],
            "name": journal["group_name"],
            "is_active": journal["group_is_active"]
        }

        years[journal["years_id"]] = {
            "id": journal["years_id"],
            "name": journal["year_name"]
        }

    groups = sorted(
        groups.values(),
        key=lambda group: (
            group["name"].casefold(),
            group["id"]
        )
    )

    years = sorted(
        years.values(),
        key=lambda year: (
            year["name"],
            year["id"]
        ),
        reverse=True
    )

    return {
        "groups": groups,
        "years": years
    }


# формирование страницы учебных журналов

async def render_journals_page(
    request: Request,
    user: dict,
    q: str = "",
    page: int = 1,
    group_id: int | None = None,
    years_id: int | None = None,
    course_number: str | None = None,
    semester: str | None = None,
    is_active: bool | None = None
):
    token = get_token(request)

    q = q.strip()

    journals = []
    groups = []
    years = []

    journals_error = None
    directories_error = None

    total = 0
    total_pages = 1

    status_code = 200

    offset = (page - 1) * PAGE_SIZE


    # параметры фильтрации

    filters = {
        "q": q,
        "group_id": group_id,
        "years_id": years_id,
        "course_number": course_number,
        "semester": semester,
        "is_active": is_active
    }


    # получение учебных журналов

    try:

        result = await get_journals(
            token=token,
            page=page,
            **filters
        )

        journals = result["journals"]

        total = result["total"]

        total_pages = max(
            1,
            (total + PAGE_SIZE - 1) // PAGE_SIZE
        )

        if page > total_pages:

            return RedirectResponse(
                journals_page_url(
                    page=total_pages,
                    **filters
                ),
                status_code=303
            )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        journals_error = get_error_message(error)

        status_code = error.status_code

        journals = []

        total = 0
        total_pages = 1

        page = 1
        offset = 0


    # получение справочников

    try:

        directories = await get_journal_directories(
            token
        )

        groups = directories["groups"]
        years = directories["years"]

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        directories_error = (
            "Не удалось загрузить параметры фильтрации."
        )

        if status_code < 400:
            status_code = error.status_code


    # формирование справочников

    groups_by_id = {
        group["id"]: group
        for group in groups
    }

    years_by_id = {
        year["id"]: year
        for year in years
    }


    # определение ролей пользователя

    roles = set(
        user["roles"]
    )

    is_admin = "admin" in roles

    is_teacher = "teacher" in roles

    is_assistant = "assistant" in roles

    is_group = "group" in roles


    # проверка наличия фильтров

    has_filters = any(
        value is not None and value != ""
        for value in filters.values()
    )


    # формирование HTML

    response = templates.TemplateResponse(
        request=request,
        name="journals/journals.html",
        context={
            "user": user,

            "is_admin": is_admin,
            "is_teacher": is_teacher,
            "is_assistant": is_assistant,
            "is_group": is_group,

            "journals": journals,

            "groups": groups,
            "years": years,

            "groups_by_id": groups_by_id,
            "years_by_id": years_by_id,

            "q": q,

            "selected_group_id": group_id,
            "selected_years_id": years_id,

            "selected_course_number": course_number,
            "selected_semester": semester,

            "selected_is_active": is_active,

            "has_filters": has_filters,

            "page": page,
            "total": total,
            "total_pages": total_pages,

            "first_journal": (
                offset + 1 if total else 0
            ),

            "last_journal": min(
                offset + PAGE_SIZE,
                total
            ),

            "previous_url": journals_page_url(
                page=max(1, page - 1),
                **filters
            ),

            "next_url": journals_page_url(
                page=min(total_pages, page + 1),
                **filters
            ),

            "refresh_url": journals_page_url(
                page=page,
                **filters
            ),

            "journals_error": journals_error,
            "directories_error": directories_error
        },
        status_code=status_code
    )

    disable_cache(response)

    return response


# страница доступных учебных журналов

@router.get("")
async def user_journals(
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

    group_id: str = Query(
        default="",
        max_length=20
    ),

    years_id: str = Query(
        default="",
        max_length=20
    ),

    course_number: str = Query(
        default="",
        max_length=64
    ),

    semester: str = Query(
        default="",
        max_length=64
    ),

    is_active: str = Query(
        default="",
        max_length=5
    )
):
    user = await get_current_user(request)

    if user is None:
        return RedirectResponse(
            "/login",
            status_code=303
        )

    return await render_journals_page(
        request=request,
        user=user,

        q=q,
        page=page,

        group_id=parse_number_filter(
            group_id,
            "Учебная группа"
        ),

        years_id=parse_number_filter(
            years_id,
            "Учебный год"
        ),

        course_number=parse_period_filter(
            course_number,
            "Курс"
        ),

        semester=parse_period_filter(
            semester,
            "Семестр"
        ),

        is_active=parse_active_filter(
            is_active
        )
    )

# страница конкретного учебного журнала

@router.get("/{journal_id}")
async def user_journal(
    request: Request,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    )
):
    user = await get_current_user(request)

    if user is None:
        return RedirectResponse(
            "/login",
            status_code=303
        )

    token = get_token(request)

    journal = None

    journal_error = None

    status_code = 200


    # получение информации об учебном журнале

    try:

        journal = await get_journal(
            token,
            journal_id
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        if error.status_code == 404:
            raise

        journal_error = get_error_message(error)

        status_code = error.status_code


    # определение ролей пользователя

    roles = set(
        user["roles"]
    )

    is_admin = "admin" in roles

    is_teacher = "teacher" in roles

    is_assistant = "assistant" in roles

    is_group = "group" in roles


    # определение состояния учебного журнала

    journal_is_active = bool(
        journal
        and journal["is_active"]
        and journal["group_is_active"]
    )


    # формирование HTML

    response = templates.TemplateResponse(
        request=request,
        name="journals/journal.html",
        context={
            "user": user,

            "is_admin": is_admin,
            "is_teacher": is_teacher,
            "is_assistant": is_assistant,
            "is_group": is_group,

            "journal": journal,

            "journal_id": journal_id,

            "journal_is_active": journal_is_active,

            "journal_error": journal_error
        },
        status_code=status_code
    )

    disable_cache(response)

    return response