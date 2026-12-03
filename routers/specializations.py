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
    prefix="/admin/specializations",
    tags=["Специальности"]
)


# настройки

PAGE_SIZE = 20

NOTICES = {
    "created": "Специальность успешно создана",
    "updated": "Специальность обновлена",
    "unchanged": "Нет изменений для сохранения",
    "deleted": "Специальность удалена"
}


# модели запросов

class SpecializationData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=1,
        max_length=255
    )

    code: str = Field(
        min_length=1,
        max_length=64
    )


# формирование ссылки на страницу специальностей

def specializations_page_url(
    q: str = "",
    page: int = 1,
    notice: str | None = None
):
    params = {}

    if q:
        params["q"] = q

    if page > 1:
        params["page"] = page

    if notice:
        params["notice"] = notice

    if not params:
        return "/admin/specializations"

    return (
        "/admin/specializations?"
        + urlencode(params)
    )


# получение информации о специальности

async def get_specialization(
    token: str,
    specialization_id: int
):
    result = await api_request(
        "GET",
        f"/journal/specializations/{specialization_id}",
        token=token
    )

    if (
        not isinstance(result, dict)
        or result.get("id") != specialization_id
        or not isinstance(result.get("name"), str)
        or not isinstance(result.get("code"), str)
        or type(result.get("groups_count")) is not int
        or result["groups_count"] < 0
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные специальности"
        )

    return result


# получение данных формы

def get_specialization_data(form):
    name = form.get("name", "")
    code = form.get("code", "")

    return {
        "name": name.strip() if isinstance(name, str) else "",
        "code": code.strip() if isinstance(code, str) else ""
    }


# формирование страницы специальностей

async def render_specializations_page(
    request: Request,
    user: dict,
    q: str = "",
    page: int = 1,
    notice: str | None = None,
    error_message: str | None = None,
    form_error: str | None = None,
    form_data: dict | None = None,
    open_create: bool = False,
    edit_specialization_id: int | None = None,
    status_code: int = 200
):
    token = get_token(request)

    q = q.strip()

    specializations = []

    total = 0
    total_pages = 1

    offset = (page - 1) * PAGE_SIZE

    params = {
        "limit": PAGE_SIZE,
        "offset": offset
    }

    if q:
        params["q"] = q


    # получение списка специальностей

    try:
        result = await api_request(
            "GET",
            "/journal/specializations",
            token=token,
            params=params
        )

        if (
            not isinstance(result, dict)
            or not isinstance(
                result.get("specializations"),
                list
            )
            or type(result.get("total")) is not int
            or result["total"] < 0
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректный список специальностей"
            )

        specializations = result["specializations"]

        total = result["total"]

        total_pages = max(
            1,
            (total + PAGE_SIZE - 1) // PAGE_SIZE
        )

        if page > total_pages:
            return RedirectResponse(
                specializations_page_url(
                    q,
                    total_pages,
                    notice
                ),
                status_code=303
            )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        if not error_message:
            error_message = get_error_message(error)

        status_code = error.status_code

        specializations = []

        total = 0
        total_pages = 1

        page = 1
        offset = 0


    # формирование HTML

    return render_page(
        request=request,
        template="admin/specializations.html",
        user=user,
        context={
            "specializations": specializations,

            "q": q,
            "page": page,
            "total": total,
            "total_pages": total_pages,

            "first_specialization": (
                offset + 1 if total else 0
            ),

            "last_specialization": min(
                offset + PAGE_SIZE,
                total
            ),

            "previous_url": specializations_page_url(
                q,
                max(1, page - 1)
            ),

            "next_url": specializations_page_url(
                q,
                min(total_pages, page + 1)
            ),

            "refresh_url": specializations_page_url(
                q,
                page
            ),

            "notice": NOTICES.get(notice),

            "error_message": error_message,
            "form_error": form_error,

            "open_create": open_create,

            "edit_specialization_id": edit_specialization_id,

            "form_data": (
                form_data
                if form_data is not None
                else {
                    "name": "",
                    "code": ""
                }
            )
        },
        status_code=status_code
    )


# страница списка специальностей

@router.get("")
async def admin_specializations(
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

    notice: str | None = Query(
        default=None,
        max_length=64
    ),

    user: dict = Depends(require_admin)
):
    return await render_specializations_page(
        request=request,
        user=user,
        q=q,
        page=page,
        notice=notice
    )


# создание специальности

@router.post("/create")
async def create_specialization(
    request: Request,

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = get_specialization_data(form)

    try:
        data = SpecializationData.model_validate(
            form_data
        )

        await api_request(
            "POST",
            "/journal/specializations",
            token=token,
            json=data.model_dump()
        )

    except ValidationError:

        return await render_specializations_page(
            request=request,
            user=user,
            form_error=(
                "Проверьте наименование "
                "и код специальности"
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
                "Не удалось подтвердить создание специальности. "
                "Проверьте список перед повторной попыткой."
            )

        else:
            message = get_error_message(error)

        return await render_specializations_page(
            request=request,
            user=user,
            form_error=message,
            form_data=form_data,
            open_create=True,
            status_code=error.status_code
        )

    return RedirectResponse(
        specializations_page_url(
            notice="created"
        ),
        status_code=303
    )


# редактирование специальности

@router.post("/{specialization_id}/update")
async def update_specialization(
    request: Request,

    specialization_id: int = Path(gt=0),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = get_specialization_data(form)

    try:
        specialization = await get_specialization(
            token,
            specialization_id
        )

        data = SpecializationData.model_validate(
            form_data
        )

        changes = {}

        if data.name != specialization["name"]:
            changes["name"] = data.name

        if data.code != specialization["code"]:
            changes["code"] = data.code

        if not changes:
            return RedirectResponse(
                specializations_page_url(
                    notice="unchanged"
                ),
                status_code=303
            )

        await api_request(
            "PATCH",
            f"/journal/specializations/{specialization_id}",
            token=token,
            json=changes
        )

    except ValidationError:

        return await render_specializations_page(
            request=request,
            user=user,
            form_error=(
                "Проверьте наименование "
                "и код специальности"
            ),
            form_data=form_data,
            edit_specialization_id=specialization_id,
            status_code=422
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_specializations_page(
            request=request,
            user=user,
            form_error=get_error_message(error),
            form_data=form_data,
            edit_specialization_id=specialization_id,
            status_code=error.status_code
        )

    return RedirectResponse(
        specializations_page_url(
            notice="updated"
        ),
        status_code=303
    )


# удаление специальности

@router.post("/{specialization_id}/delete")
async def delete_specialization(
    request: Request,

    specialization_id: int = Path(gt=0),

    user: dict = Depends(require_admin)
):
    await get_form_data(request)

    token = get_token(request)

    try:
        await api_request(
            "DELETE",
            f"/journal/specializations/{specialization_id}",
            token=token
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_specializations_page(
            request=request,
            user=user,
            error_message=get_error_message(error),
            status_code=error.status_code
        )

    return RedirectResponse(
        specializations_page_url(
            notice="deleted"
        ),
        status_code=303
    )