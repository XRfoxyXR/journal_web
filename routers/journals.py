import re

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

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator
)

from services.api import api_request

from routers.users import get_token

from routers.subjects import (
    get_years,
    validate_subject
)

from routers.admin import (
    require_admin,
    get_form_data,
    render_page,
    get_error_message,
    get_authorization_redirect
)


router = APIRouter(
    prefix="/admin/journals",
    tags=["Учебные журналы"]
)


# настройки

PAGE_SIZE = 20

MAX_ID = 18446744073709551615

PERIOD_MAX_LENGTH = 10

PERIOD_PATTERN = re.compile(
    r"([0-9]+)(?:\s*-\s*([0-9]+))?"
)

NOTICES = {
    "created": "Учебный журнал успешно создан",
    "updated": "Учебный журнал обновлён",
    "unchanged": "Нет изменений для сохранения",
    "activated": "Учебный журнал активирован",
    "deactivated": "Учебный журнал деактивирован",
    "deleted": "Учебный журнал удалён"
}


# обработка курса и семестра

def normalize_period(value: str):

    if not isinstance(value, str):
        raise ValueError(
            "Укажите число или диапазон чисел"
        )

    value = value.strip()

    if len(value) > 64:
        raise ValueError(
            "Превышена допустимая длина значения"
        )

    match = PERIOD_PATTERN.fullmatch(value)

    if match is None:
        raise ValueError(
            "Укажите число или диапазон через дефис"
        )

    start = int(match.group(1))

    end = (
        int(match.group(2))
        if match.group(2) is not None
        else start
    )

    if start <= 0 or end <= 0:
        raise ValueError(
            "Значения должны быть больше нуля"
        )

    if start > end:
        raise ValueError(
            "Начало диапазона не может быть больше конца"
        )

    result = (
        str(start)
        if start == end
        else f"{start}-{end}"
    )

    if len(result) > PERIOD_MAX_LENGTH:
        raise ValueError(
            f"Максимальная длина значения — "
            f"{PERIOD_MAX_LENGTH} символов"
        )

    return result


# обработка курса и семестра

def normalize_period(value: str):

    if not isinstance(value, str):
        raise ValueError(
            "Укажите число или диапазон чисел"
        )

    value = value.strip()

    if len(value) > 64:
        raise ValueError(
            "Превышена допустимая длина значения"
        )

    match = PERIOD_PATTERN.fullmatch(value)

    if match is None:
        raise ValueError(
            "Укажите число или диапазон через дефис"
        )

    start = int(match.group(1))

    end = (
        int(match.group(2))
        if match.group(2) is not None
        else start
    )

    if start <= 0 or end <= 0:
        raise ValueError(
            "Значения должны быть больше нуля"
        )

    if start > end:
        raise ValueError(
            "Начало диапазона не может быть больше конца"
        )

    result = (
        str(start)
        if start == end
        else f"{start}-{end}"
    )

    if len(result) > PERIOD_MAX_LENGTH:
        raise ValueError(
            f"Максимальная длина значения — "
            f"{PERIOD_MAX_LENGTH} символов"
        )

    return result


# модели запросов

class JournalData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group_id: int = Field(
        gt=0,
        le=MAX_ID
    )

    subject_id: int = Field(
        gt=0,
        le=MAX_ID
    )

    course_number: str = Field(
        min_length=1,
        max_length=PERIOD_MAX_LENGTH
    )

    semester: str = Field(
        min_length=1,
        max_length=PERIOD_MAX_LENGTH
    )

    @field_validator(
        "course_number",
        "semester",
        mode="before"
    )
    @classmethod
    def validate_period(cls, value):
        return normalize_period(value)

    
# формирование ссылки на страницу журналов

def journals_page_url(
    q: str = "",
    page: int = 1,
    group_id: int | None = None,
    subject_id: int | None = None,
    years_id: int | None = None,
    course_number: str | None = None,
    semester: str | None = None,
    is_active: bool | None = None,
    notice: str | None = None
):
    params = {}

    if q:
        params["q"] = q

    if page > 1:
        params["page"] = page

    if group_id is not None:
        params["group_id"] = group_id

    if subject_id is not None:
        params["subject_id"] = subject_id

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

    if notice:
        params["notice"] = notice

    if not params:
        return "/admin/journals"

    return (
        "/admin/journals?"
        + urlencode(params)
    )


# проверка числового фильтра

def parse_number_filter(
    value: str,
    field_name: str
):
    if not value:
        return None

    if (
        not value.isascii()
        or not value.isdigit()
        or int(value) <= 0
        or int(value) > MAX_ID
    ):
        raise HTTPException(
            status_code=422,
            detail=f"Некорректное значение фильтра: {field_name}"
        )

    return int(value)


# проверка фильтра курса и семестра

def parse_period_filter(
    value: str,
    field_name: str
):
    if not value.strip():
        return None

    try:
        return normalize_period(value)

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Некорректное значение фильтра: "
                f"{field_name}. {exc}"
            )
        ) from exc


# проверка фильтра активности

def parse_active_filter(value: str):
    if not value:
        return None

    if value not in ("true", "false"):
        raise HTTPException(
            status_code=422,
            detail="Некорректное значение фильтра активности"
        )

    return value == "true"


# проверка данных учебной группы

def validate_group(group: dict):
    if (
        not isinstance(group, dict)
        or type(group.get("id")) is not int
        or group["id"] <= 0
        or not isinstance(group.get("name"), str)
        or type(group.get("is_active")) is not bool
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные учебной группы"
        )

    return group


# получение справочника через API

async def get_directory(
    token: str,
    path: str,
    result_key: str,
    validator
):
    items = []

    offset = 0

    limit = 100

    received_ids = set()

    while True:

        result = await api_request(
            "GET",
            path,
            token=token,
            params={
                "limit": limit,
                "offset": offset
            }
        )

        if (
            not isinstance(result, dict)
            or not isinstance(result.get(result_key), list)
            or type(result.get("total")) is not int
            or result["total"] < 0
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректные данные справочника"
            )

        records = result[result_key]

        for record in records:

            item = validator(record)

            if item["id"] in received_ids:
                raise HTTPException(
                    status_code=502,
                    detail="Справочник содержит повторяющиеся записи"
                )

            received_ids.add(
                item["id"]
            )

            items.append(item)

        offset += len(records)

        if offset >= result["total"]:
            break

        if not records:
            raise HTTPException(
                status_code=502,
                detail="Не удалось получить полный справочник"
            )

    return items


# получение списка учебных групп

async def get_groups(token: str):
    return await get_directory(
        token=token,
        path="/journal/groups",
        result_key="groups",
        validator=validate_group
    )


# получение списка дисциплин

async def get_subjects(token: str):
    return await get_directory(
        token=token,
        path="/journal/subjects",
        result_key="subjects",
        validator=validate_subject
    )


# проверка данных учебного журнала

def validate_journal(journal: dict):
    if not isinstance(journal, dict):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные учебного журнала"
        )

    positive_fields = (
        "id",
        "group_id",
        "subject_id",
        "years_id"
    )

    period_fields = (
        "course_number",
        "semester"
    )

    text_fields = (
        "group_name",
        "subject_name",
        "subject_code",
        "year_name"
    )

    count_fields = (
        "students_count",
        "active_students_count",
        "topics_count"
    )

    boolean_fields = (
        "is_active",
        "group_is_active"
    )

    if (
        any(
            type(journal.get(field)) is not int
            or journal[field] <= 0
            for field in positive_fields
        )

        or any(
            not isinstance(journal.get(field), str)
            for field in text_fields
        )

        or any(
            type(journal.get(field)) is not int
            or journal[field] < 0
            for field in count_fields
        )

        or any(
            type(journal.get(field)) is not bool
            for field in boolean_fields
        )
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные учебного журнала"
        )

    # проверка курса и семестра

    for field in period_fields:

        try:
            value = journal.get(field)

            if normalize_period(value) != value:
                raise ValueError(
                    "Некорректный формат диапазона"
                )

        except ValueError as exc:
            raise HTTPException(
                status_code=502,
                detail=(
                    "Некорректные данные курса "
                    "или семестра учебного журнала"
                )
            ) from exc

    return journal


# получение информации об учебном журнале

async def get_journal(
    token: str,
    journal_id: int
):
    result = await api_request(
        "GET",
        f"/journal/journals/{journal_id}",
        token=token
    )

    journal = validate_journal(result)

    if journal["id"] != journal_id:
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные учебного журнала"
        )

    return journal


# получение текстового поля формы

def get_text_field(
    form,
    field_name: str
):
    value = form.get(
        field_name,
        ""
    )

    return (
        value.strip()
        if isinstance(value, str)
        else ""
    )


# получение данных учебного журнала

def get_journal_data(form):
    return {
        field: get_text_field(
            form,
            field
        )

        for field in (
            "group_id",
            "subject_id",
            "course_number",
            "semester"
        )
    }


# формирование страницы учебных журналов

async def render_journals_page(
    request: Request,
    user: dict,
    q: str = "",
    page: int = 1,
    group_id: int | None = None,
    subject_id: int | None = None,
    years_id: int | None = None,
    course_number: str | None = None,
    semester: str | None = None,
    is_active: bool | None = None,
    notice: str | None = None,
    error_message: str | None = None,
    form_error: str | None = None,
    form_data: dict | None = None,
    open_create: bool = False,
    edit_journal_id: int | None = None,
    edit_journal: dict | None = None,
    status_code: int = 200
):
    token = get_token(request)

    q = q.strip()

    journals = []
    groups = []
    subjects = []
    years = []

    current_year = None

    journals_error = None

    directory_errors = {}

    total = 0
    total_pages = 1

    offset = (page - 1) * PAGE_SIZE


    # параметры фильтрации

    filters = {
        "q": q,

        "group_id": group_id,
        "subject_id": subject_id,
        "years_id": years_id,

        "course_number": course_number,
        "semester": semester,

        "is_active": is_active
    }

    params = {
        "limit": PAGE_SIZE,
        "offset": offset
    }

    for field, value in filters.items():

        if value is not None and value != "":
            params[field] = value


    # получение списка учебных журналов

    try:
        result = await api_request(
            "GET",
            "/journal/journals",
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

        journals = [
            validate_journal(journal)
            for journal in result["journals"]
        ]

        total = result["total"]

        total_pages = max(
            1,
            (total + PAGE_SIZE - 1) // PAGE_SIZE
        )

        if page > total_pages:

            return RedirectResponse(
                journals_page_url(
                    page=total_pages,
                    notice=notice,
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

    directories = (
        ("groups", get_groups, "учебных групп"),
        ("subjects", get_subjects, "дисциплин"),
        ("years", get_years, "учебных годов")
    )

    directory_data = {}

    for key, getter, label in directories:

        try:
            directory_data[key] = await getter(token)

        except HTTPException as error:

            redirect = get_authorization_redirect(error)

            if redirect is not None:
                return redirect

            directory_data[key] = []

            directory_errors[key] = (
                f"Не удалось загрузить список {label}."
            )

            if status_code < 400:
                status_code = error.status_code

    groups = directory_data["groups"]
    subjects = directory_data["subjects"]
    years = directory_data["years"]


    # получение активных учебных групп

    active_groups = [
        group
        for group in groups
        if group["is_active"]
    ]


    # формирование справочников

    groups_by_id = {
        group["id"]: group
        for group in groups
    }

    subjects_by_id = {
        subject["id"]: subject
        for subject in subjects
    }

    years_by_id = {
        year["id"]: year
        for year in years
    }


    # получение текущего учебного года

    current_year = next(
        (
            year
            for year in years
            if year["is_current"]
        ),
        None
    )


    # определение значений для нового журнала

    default_group_id = ""

    if (
        group_id in groups_by_id
        and groups_by_id[group_id]["is_active"]
    ):
        default_group_id = group_id

    default_subject_id = (
        subject_id
        if subject_id in subjects_by_id
        else ""
    )

    default_years_id = ""

    if default_subject_id:

        default_years_id = (
            subjects_by_id[default_subject_id]["years_id"]
        )

    elif years_id in years_by_id:

        default_years_id = years_id

    elif current_year is not None:

        default_years_id = current_year["id"]


    # формирование HTML

    return render_page(
        request=request,
        template="admin/journals.html",
        user=user,
        context={
            "journals": journals,

            "groups": groups,
            "active_groups": active_groups,

            "subjects": subjects,
            "years": years,

            "groups_by_id": groups_by_id,
            "subjects_by_id": subjects_by_id,
            "years_by_id": years_by_id,

            "current_year": current_year,

            "default_group_id": default_group_id,
            "default_subject_id": default_subject_id,
            "default_years_id": default_years_id,

            "q": q,

            "selected_group_id": group_id,
            "selected_subject_id": subject_id,
            "selected_years_id": years_id,

            "selected_course_number": course_number,
            "selected_semester": semester,

            "selected_is_active": is_active,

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

            "notice": NOTICES.get(notice),

            "journals_error": journals_error,

            "groups_error": directory_errors.get("groups"),
            "subjects_error": directory_errors.get("subjects"),
            "years_error": directory_errors.get("years"),

            "error_message": error_message,

            "form_error": form_error,

            "open_create": open_create,

            "edit_journal_id": edit_journal_id,

            "edit_journal": edit_journal,

            "form_data": (
                form_data
                if form_data is not None
                else {
                    "group_id": default_group_id,
                    "subject_id": default_subject_id,
                    "course_number": course_number or "",
                    "semester": semester or ""
                }
            )
        },
        status_code=status_code
    )


# страница списка учебных журналов

@router.get("")
async def admin_journals(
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

    subject_id: str = Query(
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
    ),

    notice: str | None = Query(
        default=None,
        max_length=64
    ),

    user: dict = Depends(require_admin)
):
    return await render_journals_page(
        request=request,
        user=user,
        q=q,
        page=page,

        group_id=parse_number_filter(
            group_id,
            "Учебная группа"
        ),

        subject_id=parse_number_filter(
            subject_id,
            "Дисциплина"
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
        ),

        notice=notice
    )


# создание учебного журнала

@router.post("/create")
async def create_journal(
    request: Request,

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = get_journal_data(form)

    try:

        # проверка данных формы

        data = JournalData.model_validate(
            form_data
        )


        # создание учебного журнала

        await api_request(
            "POST",
            "/journal/journals",
            token=token,
            json=data.model_dump()
        )

    except ValidationError:

        return await render_journals_page(
            request=request,
            user=user,
            form_error=(
                "Проверьте выбранную группу, дисциплину, "
                "курс и семестр. Допускается число "
                "или диапазон чисел через дефис."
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
                "Не удалось подтвердить создание журнала. "
                "Проверьте список перед повторной попыткой."
            )

        else:

            message = get_error_message(error)

        return await render_journals_page(
            request=request,
            user=user,
            form_error=message,
            form_data=form_data,
            open_create=True,
            status_code=error.status_code
        )

    return RedirectResponse(
        journals_page_url(
            group_id=data.group_id,
            notice="created"
        ),
        status_code=303
    )


# редактирование учебного журнала

@router.post("/{journal_id}/update")
async def update_journal(
    request: Request,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = get_journal_data(form)

    journal = None

    try:

        # получение текущих данных журнала

        journal = await get_journal(
            token,
            journal_id
        )


        # проверка данных формы

        data = JournalData.model_validate(
            form_data
        )


        # формирование изменений

        changes = {}

        for field, value in data.model_dump().items():

            if value != journal[field]:
                changes[field] = value


        # проверка наличия изменений

        if not changes:

            return RedirectResponse(
                journals_page_url(
                    group_id=journal["group_id"],
                    notice="unchanged"
                ),
                status_code=303
            )


        # обновление учебного журнала

        await api_request(
            "PATCH",
            f"/journal/journals/{journal_id}",
            token=token,
            json=changes
        )

    except ValidationError:

        return await render_journals_page(
            request=request,
            user=user,
            form_error=(
                "Проверьте выбранную группу, дисциплину, "
                "курс и семестр. Допускается число "
                "или диапазон чисел через дефис."
            ),
            form_data=form_data,
            edit_journal_id=journal_id,
            edit_journal=journal,
            status_code=422
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        if journal is None:

            return await render_journals_page(
                request=request,
                user=user,
                error_message=get_error_message(error),
                status_code=error.status_code
            )

        return await render_journals_page(
            request=request,
            user=user,
            form_error=get_error_message(error),
            form_data=form_data,
            edit_journal_id=journal_id,
            edit_journal=journal,
            status_code=error.status_code
        )

    return RedirectResponse(
        journals_page_url(
            group_id=data.group_id,
            notice="updated"
        ),
        status_code=303
    )


# изменение активности учебного журнала

@router.post("/{journal_id}/activity")
async def update_journal_activity(
    request: Request,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    value = get_text_field(
        form,
        "is_active"
    )

    journal = None

    try:

        # проверка значения активности

        if value not in ("true", "false"):

            raise HTTPException(
                status_code=400,
                detail="Некорректное значение активности"
            )

        is_active = value == "true"


        # получение информации о журнале

        journal = await get_journal(
            token,
            journal_id
        )


        # проверка текущего состояния

        if journal["is_active"] == is_active:

            return RedirectResponse(
                journals_page_url(
                    group_id=journal["group_id"],
                    notice="unchanged"
                ),
                status_code=303
            )


        # проверка активности учебной группы

        if (
            is_active
            and not journal["group_is_active"]
        ):
            raise HTTPException(
                status_code=409,
                detail="Учебная группа деактивирована"
            )


        # изменение активности журнала

        await api_request(
            "PATCH",
            f"/journal/journals/{journal_id}",
            token=token,
            json={
                "is_active": is_active
            }
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_journals_page(
            request=request,
            user=user,
            group_id=(
                journal["group_id"]
                if journal is not None
                else None
            ),
            error_message=get_error_message(error),
            status_code=error.status_code
        )

    return RedirectResponse(
        journals_page_url(
            group_id=journal["group_id"],
            notice=(
                "activated"
                if is_active
                else "deactivated"
            )
        ),
        status_code=303
    )


# удаление учебного журнала

@router.post("/{journal_id}/delete")
async def delete_journal(
    request: Request,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    user: dict = Depends(require_admin)
):
    await get_form_data(request)

    token = get_token(request)

    journal = None

    try:

        # получение информации о журнале

        journal = await get_journal(
            token,
            journal_id
        )


        # удаление учебного журнала

        await api_request(
            "DELETE",
            f"/journal/journals/{journal_id}",
            token=token
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_journals_page(
            request=request,
            user=user,
            group_id=(
                journal["group_id"]
                if journal is not None
                else None
            ),
            error_message=get_error_message(error),
            status_code=error.status_code
        )

    return RedirectResponse(
        journals_page_url(
            group_id=journal["group_id"],
            notice="deleted"
        ),
        status_code=303
    )