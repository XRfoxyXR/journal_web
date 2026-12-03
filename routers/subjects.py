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
    ValidationError
)

from services.api import api_request

from routers.users import get_token

from routers.admin import (
    require_admin,
    get_form_data,
    render_page,
    get_error_message,
    get_authorization_redirect
)


router = APIRouter(
    prefix="/admin/subjects",
    tags=["Дисциплины"]
)


# настройки

PAGE_SIZE = 20

NOTICES = {
    "created": "Дисциплина успешно создана",
    "updated": "Дисциплина обновлена",
    "unchanged": "Нет изменений для сохранения",
    "deleted": "Дисциплина удалена"
}


# модели запросов

class SubjectData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    years_id: int = Field(
        gt=0,
        le=18446744073709551615
    )

    name: str = Field(
        min_length=1,
        max_length=255
    )

    code: str = Field(
        min_length=1,
        max_length=64
    )


# формирование ссылки на страницу дисциплин

def subjects_page_url(
    q: str = "",
    page: int = 1,
    years_id: int | None = None,
    notice: str | None = None
):
    params = {}

    if q:
        params["q"] = q

    if page > 1:
        params["page"] = page

    if years_id is not None:
        params["years_id"] = years_id

    if notice:
        params["notice"] = notice

    if not params:
        return "/admin/subjects"

    return (
        "/admin/subjects?"
        + urlencode(params)
    )


# получение списка учебных годов

async def get_years(token: str):
    years = []

    offset = 0

    limit = 100

    while True:

        result = await api_request(
            "GET",
            "/journal/years",
            token=token,
            params={
                "limit": limit,
                "offset": offset
            }
        )

        if (
            not isinstance(result, dict)
            or not isinstance(result.get("years"), list)
            or type(result.get("total")) is not int
            or result["total"] < 0
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректный список учебных годов"
            )

        items = result["years"]

        for year in items:

            if (
                not isinstance(year, dict)
                or type(year.get("id")) is not int
                or year["id"] <= 0
                or not isinstance(year.get("name"), str)
                or type(year.get("is_current")) is not bool
            ):
                raise HTTPException(
                    status_code=502,
                    detail="Некорректные данные учебного года"
                )

        years.extend(items)

        offset += len(items)

        if offset >= result["total"]:
            break

        if not items:
            raise HTTPException(
                status_code=502,
                detail="Не удалось получить полный список учебных годов"
            )

    return years


# проверка данных дисциплины

def validate_subject(subject: dict):
    if (
        not isinstance(subject, dict)
        or type(subject.get("id")) is not int
        or subject["id"] <= 0
        or type(subject.get("years_id")) is not int
        or subject["years_id"] <= 0
        or not isinstance(subject.get("name"), str)
        or not isinstance(subject.get("code"), str)
        or not isinstance(subject.get("year_name"), str)
        or type(subject.get("topics_count")) is not int
        or subject["topics_count"] < 0
        or type(subject.get("journals_count")) is not int
        or subject["journals_count"] < 0
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные дисциплины"
        )

    return subject


# получение информации о дисциплине

async def get_subject(
    token: str,
    subject_id: int
):
    result = await api_request(
        "GET",
        f"/journal/subjects/{subject_id}",
        token=token
    )

    subject = validate_subject(result)

    if subject["id"] != subject_id:
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные дисциплины"
        )

    return subject


# получение данных формы

def get_subject_data(form):
    result = {}

    for field in ("years_id", "name", "code"):

        value = form.get(field, "")

        result[field] = (
            value.strip()
            if isinstance(value, str)
            else ""
        )

    return result


# формирование страницы дисциплин

async def render_subjects_page(
    request: Request,
    user: dict,
    q: str = "",
    page: int = 1,
    years_id: int | None = None,
    notice: str | None = None,
    error_message: str | None = None,
    form_error: str | None = None,
    form_data: dict | None = None,
    open_create: bool = False,
    edit_subject_id: int | None = None,
    edit_subject: dict | None = None,
    status_code: int = 200
):
    token = get_token(request)

    q = q.strip()

    subjects = []
    years = []

    current_year = None

    subjects_error = None
    years_error = None

    total = 0
    total_pages = 1

    offset = (page - 1) * PAGE_SIZE

    params = {
        "limit": PAGE_SIZE,
        "offset": offset
    }

    if q:
        params["q"] = q

    if years_id is not None:
        params["years_id"] = years_id


    # получение списка дисциплин

    try:
        result = await api_request(
            "GET",
            "/journal/subjects",
            token=token,
            params=params
        )

        if (
            not isinstance(result, dict)
            or not isinstance(result.get("subjects"), list)
            or type(result.get("total")) is not int
            or result["total"] < 0
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректный список дисциплин"
            )

        subjects = [
            validate_subject(subject)
            for subject in result["subjects"]
        ]

        total = result["total"]

        total_pages = max(
            1,
            (total + PAGE_SIZE - 1) // PAGE_SIZE
        )

        if page > total_pages:

            return RedirectResponse(
                subjects_page_url(
                    q=q,
                    page=total_pages,
                    years_id=years_id,
                    notice=notice
                ),
                status_code=303
            )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        subjects_error = get_error_message(error)

        status_code = error.status_code

        subjects = []

        total = 0
        total_pages = 1

        page = 1
        offset = 0


    # получение списка учебных годов

    try:
        years = await get_years(token)

        current_year = next(
            (
                year
                for year in years
                if year["is_current"]
            ),
            None
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        years_error = (
            "Не удалось загрузить список учебных годов. "
            "Попробуйте обновить страницу."
        )

        status_code = error.status_code


    # формирование справочника учебных годов

    years_by_id = {
        year["id"]: year
        for year in years
    }


    # определение учебного года для новой дисциплины

    default_years_id = ""

    if years_id in years_by_id:

        default_years_id = years_id

    elif current_year is not None:

        default_years_id = current_year["id"]


    # формирование HTML

    return render_page(
        request=request,
        template="admin/subjects.html",
        user=user,
        context={
            "subjects": subjects,

            "years": years,
            "years_by_id": years_by_id,

            "current_year": current_year,

            "default_years_id": default_years_id,

            "q": q,

            "selected_years_id": years_id,

            "page": page,
            "total": total,
            "total_pages": total_pages,

            "first_subject": (
                offset + 1 if total else 0
            ),

            "last_subject": min(
                offset + PAGE_SIZE,
                total
            ),

            "previous_url": subjects_page_url(
                q=q,
                page=max(1, page - 1),
                years_id=years_id
            ),

            "next_url": subjects_page_url(
                q=q,
                page=min(total_pages, page + 1),
                years_id=years_id
            ),

            "refresh_url": subjects_page_url(
                q=q,
                page=page,
                years_id=years_id
            ),

            "notice": NOTICES.get(notice),

            "subjects_error": subjects_error,

            "years_error": years_error,

            "error_message": error_message,

            "form_error": form_error,

            "open_create": open_create,

            "edit_subject_id": edit_subject_id,

            "edit_subject": edit_subject,

            "form_data": (
                form_data
                if form_data is not None
                else {
                    "years_id": default_years_id,
                    "name": "",
                    "code": ""
                }
            )
        },
        status_code=status_code
    )


# страница списка дисциплин

@router.get("")
async def admin_subjects(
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

    years_id: str = Query(
        default="",
        max_length=20
    ),

    notice: str | None = Query(
        default=None,
        max_length=64
    ),

    user: dict = Depends(require_admin)
):

    # проверка фильтра по учебному году

    selected_years_id = None

    if years_id:

        if (
            not years_id.isascii()
            or not years_id.isdigit()
            or int(years_id) <= 0
            or int(years_id) > 18446744073709551615
        ):
            raise HTTPException(
                status_code=422,
                detail="Некорректный идентификатор учебного года"
            )

        selected_years_id = int(years_id)

    return await render_subjects_page(
        request=request,
        user=user,
        q=q,
        page=page,
        years_id=selected_years_id,
        notice=notice
    )


# создание дисциплины

@router.post("/create")
async def create_subject(
    request: Request,

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = get_subject_data(form)

    try:
        data = SubjectData.model_validate(
            form_data
        )

        await api_request(
            "POST",
            "/journal/subjects",
            token=token,
            json=data.model_dump()
        )

    except ValidationError:

        return await render_subjects_page(
            request=request,
            user=user,
            form_error=(
                "Проверьте наименование, код дисциплины "
                "и выбранный учебный год."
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
                "Не удалось подтвердить создание дисциплины. "
                "Проверьте список перед повторной попыткой."
            )

        else:

            message = get_error_message(error)

        return await render_subjects_page(
            request=request,
            user=user,
            form_error=message,
            form_data=form_data,
            open_create=True,
            status_code=error.status_code
        )

    return RedirectResponse(
        subjects_page_url(
            years_id=data.years_id,
            notice="created"
        ),
        status_code=303
    )


# редактирование дисциплины

@router.post("/{subject_id}/update")
async def update_subject(
    request: Request,

    subject_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = get_subject_data(form)

    subject = None

    try:

        # получение текущих данных дисциплины

        subject = await get_subject(
            token,
            subject_id
        )


        # проверка данных формы

        data = SubjectData.model_validate(
            form_data
        )

        changes = {}


        # изменение наименования

        if data.name != subject["name"]:
            changes["name"] = data.name


        # изменение кода

        if data.code != subject["code"]:
            changes["code"] = data.code


        # изменение учебного года

        if data.years_id != subject["years_id"]:

            if subject["journals_count"] > 0:

                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Невозможно изменить учебный год дисциплины, "
                        "так как для неё уже созданы журналы."
                    )
                )

            changes["years_id"] = data.years_id


        # проверка наличия изменений

        if not changes:

            return RedirectResponse(
                subjects_page_url(
                    years_id=subject["years_id"],
                    notice="unchanged"
                ),
                status_code=303
            )


        # обновление дисциплины

        await api_request(
            "PATCH",
            f"/journal/subjects/{subject_id}",
            token=token,
            json=changes
        )

    except ValidationError:

        return await render_subjects_page(
            request=request,
            user=user,
            form_error=(
                "Проверьте наименование, код дисциплины "
                "и выбранный учебный год."
            ),
            form_data=form_data,
            edit_subject_id=subject_id,
            edit_subject=subject,
            status_code=422
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        if subject is None:

            return await render_subjects_page(
                request=request,
                user=user,
                error_message=get_error_message(error),
                status_code=error.status_code
            )

        return await render_subjects_page(
            request=request,
            user=user,
            form_error=get_error_message(error),
            form_data=form_data,
            edit_subject_id=subject_id,
            edit_subject=subject,
            status_code=error.status_code
        )

    return RedirectResponse(
        subjects_page_url(
            years_id=data.years_id,
            notice="updated"
        ),
        status_code=303
    )


# удаление дисциплины

@router.post("/{subject_id}/delete")
async def delete_subject(
    request: Request,

    subject_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    user: dict = Depends(require_admin)
):
    await get_form_data(request)

    token = get_token(request)

    subject = None

    try:

        # получение информации о дисциплине

        subject = await get_subject(
            token,
            subject_id
        )


        # проверка связанных данных

        if (
            subject["topics_count"] > 0
            or subject["journals_count"] > 0
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Невозможно удалить дисциплину, "
                    "так как к ней привязаны темы "
                    "или учебные журналы."
                )
            )


        # удаление дисциплины

        await api_request(
            "DELETE",
            f"/journal/subjects/{subject_id}",
            token=token
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_subjects_page(
            request=request,
            user=user,
            years_id=(
                subject["years_id"]
                if subject is not None
                else None
            ),
            error_message=get_error_message(error),
            status_code=error.status_code
        )

    return RedirectResponse(
        subjects_page_url(
            years_id=subject["years_id"],
            notice="deleted"
        ),
        status_code=303
    )