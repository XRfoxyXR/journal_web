from datetime import date, datetime
from zoneinfo import ZoneInfo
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
    prefix="/admin/years",
    tags=["Учебные годы"]
)


# настройки

PAGE_SIZE = 20

JOURNAL_TIMEZONE = ZoneInfo("Asia/Novokuznetsk")

NOTICES = {
    "created": "Учебный год успешно создан",
    "updated": "Учебный год обновлён",
    "unchanged": "Нет изменений для сохранения",
    "deleted": "Учебный год удалён"
}


# модели запросов

class YearData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_date: date
    end_date: date


# получение текущей даты

def get_today():
    return datetime.now(JOURNAL_TIMEZONE).date()


# формирование ссылки на страницу учебных годов

def years_page_url(
    page: int = 1,
    notice: str | None = None
):
    params = {}

    if page > 1:
        params["page"] = page

    if notice:
        params["notice"] = notice

    if not params:
        return "/admin/years"

    return (
        "/admin/years?"
        + urlencode(params)
    )


# проверка дат учебного года

def validate_dates(
    start_date: date,
    end_date: date
):
    if start_date >= end_date:
        raise HTTPException(
            status_code=400,
            detail=(
                "Дата окончания учебного года "
                "должна быть позже даты начала"
            )
        )


# подготовка информации об учебном годе

def prepare_year(
    year: dict,
    today: date
):
    if (
        not isinstance(year, dict)
        or type(year.get("id")) is not int
        or year["id"] <= 0
        or not isinstance(year.get("name"), str)
        or not isinstance(year.get("start_date"), str)
        or not isinstance(year.get("end_date"), str)
        or type(year.get("is_current")) is not bool
        or type(year.get("subjects_count")) is not int
        or year["subjects_count"] < 0
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные учебного года"
        )

    try:
        start_date = date.fromisoformat(
            year["start_date"]
        )

        end_date = date.fromisoformat(
            year["end_date"]
        )

    except ValueError:

        raise HTTPException(
            status_code=502,
            detail="Некорректные даты учебного года"
        )

    if start_date >= end_date:
        raise HTTPException(
            status_code=502,
            detail="Некорректный период учебного года"
        )


    # определение статуса

    if year["is_current"]:

        status = "current"
        status_name = "Текущий"

    elif today < start_date:

        status = "upcoming"
        status_name = "Предстоящий"

    else:

        status = "past"
        status_name = "Прошедший"


    # подготовка данных для шаблона

    result = dict(year)

    result["status"] = status

    result["status_name"] = status_name

    result["start_date_display"] = (
        start_date.strftime("%d.%m.%Y")
    )

    result["end_date_display"] = (
        end_date.strftime("%d.%m.%Y")
    )

    result["duration_days"] = (
        end_date - start_date
    ).days + 1

    return result


# получение информации об учебном годе

async def get_year(
    token: str,
    year_id: int
):
    result = await api_request(
        "GET",
        f"/journal/years/{year_id}",
        token=token
    )

    year = prepare_year(
        result,
        get_today()
    )

    if year["id"] != year_id:
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные учебного года"
        )

    return year


# получение данных формы

def get_year_data(form):
    start_date = form.get(
        "start_date",
        ""
    )

    end_date = form.get(
        "end_date",
        ""
    )

    return {
        "start_date": (
            start_date.strip()
            if isinstance(start_date, str)
            else ""
        ),

        "end_date": (
            end_date.strip()
            if isinstance(end_date, str)
            else ""
        )
    }


# формирование страницы учебных годов

async def render_years_page(
    request: Request,
    user: dict,
    page: int = 1,
    notice: str | None = None,
    error_message: str | None = None,
    form_error: str | None = None,
    form_data: dict | None = None,
    open_create: bool = False,
    edit_year_id: int | None = None,
    status_code: int = 200
):
    token = get_token(request)

    today = get_today()

    years = []

    current_year = None

    years_error = None
    current_year_error = None

    total = 0
    total_pages = 1

    offset = (page - 1) * PAGE_SIZE


    # получение списка учебных годов

    try:
        result = await api_request(
            "GET",
            "/journal/years",
            token=token,
            params={
                "limit": PAGE_SIZE,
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

        years = [
            prepare_year(year, today)
            for year in result["years"]
        ]

        total = result["total"]

        total_pages = max(
            1,
            (total + PAGE_SIZE - 1) // PAGE_SIZE
        )

        if page > total_pages:

            return RedirectResponse(
                years_page_url(
                    page=total_pages,
                    notice=notice
                ),
                status_code=303
            )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        years_error = get_error_message(error)

        status_code = error.status_code

        years = []

        total = 0
        total_pages = 1

        page = 1
        offset = 0


    # получение текущего учебного года

    try:
        result = await api_request(
            "GET",
            "/journal/years/current",
            token=token
        )

        current_year = prepare_year(
            result,
            today
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        if error.status_code != 404:

            current_year_error = (
                "Не удалось получить информацию "
                "о текущем учебном годе."
            )

            status_code = error.status_code


    # формирование HTML

    return render_page(
        request=request,
        template="admin/years.html",
        user=user,
        context={
            "years": years,

            "current_year": current_year,

            "today": today.isoformat(),

            "page": page,
            "total": total,
            "total_pages": total_pages,

            "first_year": (
                offset + 1 if total else 0
            ),

            "last_year": min(
                offset + PAGE_SIZE,
                total
            ),

            "previous_url": years_page_url(
                page=max(1, page - 1)
            ),

            "next_url": years_page_url(
                page=min(total_pages, page + 1)
            ),

            "refresh_url": years_page_url(
                page=page
            ),

            "notice": NOTICES.get(notice),

            "years_error": years_error,

            "current_year_error": current_year_error,

            "error_message": error_message,

            "form_error": form_error,

            "open_create": open_create,

            "edit_year_id": edit_year_id,

            "form_data": (
                form_data
                if form_data is not None
                else {
                    "start_date": "",
                    "end_date": ""
                }
            )
        },
        status_code=status_code
    )


# страница списка учебных годов

@router.get("")
async def admin_years(
    request: Request,

    page: int = Query(
        default=1,
        ge=1,
        le=1000000
    ),

    notice: str | None = Query(
        default=None,
        max_length=64
    ),

    user: dict = Depends(require_admin)
):
    return await render_years_page(
        request=request,
        user=user,
        page=page,
        notice=notice
    )


# создание учебного года

@router.post("/create")
async def create_year(
    request: Request,

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = get_year_data(form)

    try:

        # проверка данных формы

        data = YearData.model_validate(
            form_data
        )

        validate_dates(
            data.start_date,
            data.end_date
        )


        # создание учебного года

        await api_request(
            "POST",
            "/journal/years",
            token=token,
            json=data.model_dump(
                mode="json"
            )
        )

    except ValidationError:

        return await render_years_page(
            request=request,
            user=user,
            form_error=(
                "Проверьте даты начала "
                "и окончания учебного года."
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
                "Не удалось подтвердить создание учебного года. "
                "Проверьте список перед повторной попыткой."
            )

        else:

            message = get_error_message(error)

        return await render_years_page(
            request=request,
            user=user,
            form_error=message,
            form_data=form_data,
            open_create=True,
            status_code=error.status_code
        )

    return RedirectResponse(
        years_page_url(
            notice="created"
        ),
        status_code=303
    )


# редактирование учебного года

@router.post("/{year_id}/update")
async def update_year(
    request: Request,

    year_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = get_year_data(form)

    year = None

    try:

        # получение текущих данных

        year = await get_year(
            token,
            year_id
        )


        # проверка данных формы

        data = YearData.model_validate(
            form_data
        )

        validate_dates(
            data.start_date,
            data.end_date
        )

        changes = {}


        # изменение даты начала

        if data.start_date.isoformat() != year["start_date"]:

            changes["start_date"] = (
                data.start_date.isoformat()
            )


        # изменение даты окончания

        if data.end_date.isoformat() != year["end_date"]:

            changes["end_date"] = (
                data.end_date.isoformat()
            )


        # проверка наличия изменений

        if not changes:

            return RedirectResponse(
                years_page_url(
                    notice="unchanged"
                ),
                status_code=303
            )


        # обновление учебного года

        await api_request(
            "PATCH",
            f"/journal/years/{year_id}",
            token=token,
            json=changes
        )

    except ValidationError:

        return await render_years_page(
            request=request,
            user=user,
            form_error=(
                "Проверьте даты начала "
                "и окончания учебного года."
            ),
            form_data=form_data,
            edit_year_id=year_id,
            status_code=422
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        if year is None or error.status_code == 404:

            return await render_years_page(
                request=request,
                user=user,
                error_message=get_error_message(error),
                status_code=error.status_code
            )

        return await render_years_page(
            request=request,
            user=user,
            form_error=get_error_message(error),
            form_data=form_data,
            edit_year_id=year_id,
            status_code=error.status_code
        )

    return RedirectResponse(
        years_page_url(
            notice="updated"
        ),
        status_code=303
    )


# удаление учебного года

@router.post("/{year_id}/delete")
async def delete_year(
    request: Request,

    year_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    user: dict = Depends(require_admin)
):
    await get_form_data(request)

    token = get_token(request)

    try:
        await api_request(
            "DELETE",
            f"/journal/years/{year_id}",
            token=token
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_years_page(
            request=request,
            user=user,
            error_message=get_error_message(error),
            status_code=error.status_code
        )

    return RedirectResponse(
        years_page_url(
            notice="deleted"
        ),
        status_code=303
    )