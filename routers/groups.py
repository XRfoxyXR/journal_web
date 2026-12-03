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
    prefix="/admin/groups",
    tags=["Учебные группы"]
)


# настройки

PAGE_SIZE = 20

NOTICES = {
    "created": "Учебная группа успешно создана",
    "updated": "Учебная группа обновлена",
    "unchanged": "Нет изменений для сохранения",
    "activated": "Учебная группа активирована",
    "deactivated": "Учебная группа деактивирована",
    "deleted": "Учебная группа удалена"
}


# модели запросов

class GroupData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=1,
        max_length=255
    )

    specialization_id: int = Field(
        gt=0
    )


# формирование ссылки на страницу учебных групп

def groups_page_url(
    q: str = "",
    page: int = 1,
    specialization_id: int | None = None,
    is_active: bool | None = None,
    notice: str | None = None
):
    params = {}

    if q:
        params["q"] = q

    if page > 1:
        params["page"] = page

    if specialization_id is not None:
        params["specialization_id"] = specialization_id

    if is_active is not None:
        params["is_active"] = (
            "true" if is_active else "false"
        )

    if notice:
        params["notice"] = notice

    if not params:
        return "/admin/groups"

    return (
        "/admin/groups?"
        + urlencode(params)
    )


# получение списка специальностей

async def get_specializations(token: str):
    specializations = []

    offset = 0

    limit = 100

    while True:

        result = await api_request(
            "GET",
            "/journal/specializations",
            token=token,
            params={
                "limit": limit,
                "offset": offset
            }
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

        items = result["specializations"]

        specializations.extend(items)

        offset += len(items)

        if offset >= result["total"]:
            break

        if not items:
            raise HTTPException(
                status_code=502,
                detail="Не удалось получить полный список специальностей"
            )

    return specializations


# получение информации об учебной группе

async def get_group(
    token: str,
    group_id: int
):
    result = await api_request(
        "GET",
        f"/journal/groups/{group_id}",
        token=token
    )

    if (
        not isinstance(result, dict)
        or result.get("id") != group_id
        or not isinstance(result.get("name"), str)
        or type(result.get("specialization_id")) is not int
        or type(result.get("is_active")) is not bool
        or type(result.get("students_count")) is not int
        or type(result.get("active_students_count")) is not int
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные учебной группы"
        )

    return result


# получение данных формы

def get_group_data(form):
    name = form.get("name", "")

    specialization_id = form.get(
        "specialization_id",
        ""
    )

    return {
        "name": (
            name.strip()
            if isinstance(name, str)
            else ""
        ),

        "specialization_id": specialization_id
    }


# формирование страницы учебных групп

async def render_groups_page(
    request: Request,
    user: dict,
    q: str = "",
    page: int = 1,
    specialization_id: int | None = None,
    is_active: bool | None = None,
    notice: str | None = None,
    error_message: str | None = None,
    form_error: str | None = None,
    form_data: dict | None = None,
    open_create: bool = False,
    edit_group_id: int | None = None,
    status_code: int = 200
):
    token = get_token(request)

    q = q.strip()

    groups = []
    specializations = []

    groups_error = None
    specializations_error = None

    total = 0
    total_pages = 1

    offset = (page - 1) * PAGE_SIZE

    params = {
        "limit": PAGE_SIZE,
        "offset": offset
    }

    if q:
        params["q"] = q

    if specialization_id is not None:
        params["specialization_id"] = specialization_id

    if is_active is not None:
        params["is_active"] = is_active


    # получение списка учебных групп

    try:
        result = await api_request(
            "GET",
            "/journal/groups",
            token=token,
            params=params
        )

        if (
            not isinstance(result, dict)
            or not isinstance(result.get("groups"), list)
            or type(result.get("total")) is not int
            or result["total"] < 0
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректный список учебных групп"
            )

        groups = result["groups"]

        total = result["total"]

        total_pages = max(
            1,
            (total + PAGE_SIZE - 1) // PAGE_SIZE
        )

        if page > total_pages:
            return RedirectResponse(
                groups_page_url(
                    q=q,
                    page=total_pages,
                    specialization_id=specialization_id,
                    is_active=is_active,
                    notice=notice
                ),
                status_code=303
            )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        groups_error = get_error_message(error)

        status_code = error.status_code

        groups = []

        total = 0
        total_pages = 1

        page = 1
        offset = 0


    # получение списка специальностей

    try:
        specializations = await get_specializations(
            token
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        specializations_error = (
            "Не удалось загрузить список специальностей. "
            "Попробуйте обновить страницу."
        )

        status_code = error.status_code


    # формирование HTML

    return render_page(
        request=request,
        template="admin/groups.html",
        user=user,
        context={
            "groups": groups,
            "specializations": specializations,

            "q": q,

            "selected_specialization_id": specialization_id,

            "selected_is_active": is_active,

            "page": page,
            "total": total,
            "total_pages": total_pages,

            "first_group": (
                offset + 1 if total else 0
            ),

            "last_group": min(
                offset + PAGE_SIZE,
                total
            ),

            "previous_url": groups_page_url(
                q=q,
                page=max(1, page - 1),
                specialization_id=specialization_id,
                is_active=is_active
            ),

            "next_url": groups_page_url(
                q=q,
                page=min(total_pages, page + 1),
                specialization_id=specialization_id,
                is_active=is_active
            ),

            "refresh_url": groups_page_url(
                q=q,
                page=page,
                specialization_id=specialization_id,
                is_active=is_active
            ),

            "notice": NOTICES.get(notice),

            "groups_error": groups_error,

            "specializations_error": specializations_error,

            "error_message": error_message,

            "form_error": form_error,

            "open_create": open_create,

            "edit_group_id": edit_group_id,

            "form_data": (
                form_data
                if form_data is not None
                else {
                    "name": "",
                    "specialization_id": ""
                }
            )
        },
        status_code=status_code
    )


# страница списка учебных групп

@router.get("")
async def admin_groups(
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

    specialization_id: str = Query(
        default="",
        max_length=20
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

    # проверка фильтра по специальности

    selected_specialization_id = None

    if specialization_id:

        if (
            not specialization_id.isascii()
            or not specialization_id.isdigit()
            or int(specialization_id) <= 0
            or int(specialization_id) > 18446744073709551615
        ):
            raise HTTPException(
                status_code=422,
                detail="Некорректный идентификатор специальности"
            )

        selected_specialization_id = int(
            specialization_id
        )


    # проверка фильтра по активности

    selected_is_active = None

    if is_active:

        if is_active not in ("true", "false"):
            raise HTTPException(
                status_code=422,
                detail="Некорректный статус активности"
            )

        selected_is_active = is_active == "true"


    return await render_groups_page(
        request=request,
        user=user,
        q=q,
        page=page,
        specialization_id=selected_specialization_id,
        is_active=selected_is_active,
        notice=notice
    )


# создание учебной группы

@router.post("/create")
async def create_group(
    request: Request,

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = get_group_data(form)

    try:
        data = GroupData.model_validate(
            form_data
        )

        await api_request(
            "POST",
            "/journal/groups",
            token=token,
            json=data.model_dump()
        )

    except ValidationError:

        return await render_groups_page(
            request=request,
            user=user,
            form_error=(
                "Проверьте наименование группы "
                "и выбранную специальность."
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
                "Не удалось подтвердить создание учебной группы. "
                "Проверьте список перед повторной попыткой."
            )

        else:

            message = get_error_message(error)

        return await render_groups_page(
            request=request,
            user=user,
            form_error=message,
            form_data=form_data,
            open_create=True,
            status_code=error.status_code
        )

    return RedirectResponse(
        groups_page_url(
            notice="created"
        ),
        status_code=303
    )


# редактирование учебной группы

@router.post("/{group_id}/update")
async def update_group(
    request: Request,

    group_id: int = Path(gt=0),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = get_group_data(form)

    try:
        group = await get_group(
            token,
            group_id
        )

        data = GroupData.model_validate(
            form_data
        )

        changes = {}

        if data.name != group["name"]:
            changes["name"] = data.name

        if data.specialization_id != group["specialization_id"]:
            changes["specialization_id"] = data.specialization_id

        if not changes:

            return RedirectResponse(
                groups_page_url(
                    notice="unchanged"
                ),
                status_code=303
            )

        await api_request(
            "PATCH",
            f"/journal/groups/{group_id}",
            token=token,
            json=changes
        )

    except ValidationError:

        return await render_groups_page(
            request=request,
            user=user,
            form_error=(
                "Проверьте наименование группы "
                "и выбранную специальность."
            ),
            form_data=form_data,
            edit_group_id=group_id,
            status_code=422
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_groups_page(
            request=request,
            user=user,
            form_error=get_error_message(error),
            form_data=form_data,
            edit_group_id=group_id,
            status_code=error.status_code
        )

    return RedirectResponse(
        groups_page_url(
            notice="updated"
        ),
        status_code=303
    )


# активация и деактивация учебной группы

@router.post("/{group_id}/activity")
async def update_group_activity(
    request: Request,

    group_id: int = Path(gt=0),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    try:
        value = form.get("is_active")

        if value not in ("true", "false"):
            raise HTTPException(
                status_code=422,
                detail="Некорректный статус активности"
            )

        is_active = value == "true"

        await api_request(
            "PATCH",
            f"/journal/groups/{group_id}",
            token=token,
            json={
                "is_active": is_active
            }
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_groups_page(
            request=request,
            user=user,
            error_message=get_error_message(error),
            status_code=error.status_code
        )

    return RedirectResponse(
        groups_page_url(
            notice=(
                "activated"
                if is_active
                else "deactivated"
            )
        ),
        status_code=303
    )


# удаление учебной группы

@router.post("/{group_id}/delete")
async def delete_group(
    request: Request,

    group_id: int = Path(gt=0),

    user: dict = Depends(require_admin)
):
    await get_form_data(request)

    token = get_token(request)

    try:
        await api_request(
            "DELETE",
            f"/journal/groups/{group_id}",
            token=token
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_groups_page(
            request=request,
            user=user,
            error_message=get_error_message(error),
            status_code=error.status_code
        )

    return RedirectResponse(
        groups_page_url(
            notice="deleted"
        ),
        status_code=303
    )