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
    prefix="/admin/students",
    tags=["Студенты"]
)


# настройки

PAGE_SIZE = 50

MAX_BULK_STUDENTS = 500

MAX_BULK_TEXT_LENGTH = 400000

NOTICES = {
    "created": "Студент успешно добавлен",
    "bulk_created": "Студенты успешно добавлены",
    "updated": "Информация о студенте обновлена",
    "unchanged": "Нет изменений для сохранения",
    "activated": "Студент активирован",
    "deactivated": "Студент деактивирован",
    "deleted": "Студент удалён"
}


# модели запросов

class StudentData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group_id: int = Field(
        gt=0,
        le=18446744073709551615
    )

    surname: str = Field(
        min_length=1,
        max_length=255
    )

    firstname: str = Field(
        min_length=1,
        max_length=255
    )

    middlename: str | None = Field(
        default=None,
        max_length=255
    )


class BulkStudentItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    surname: str = Field(
        min_length=1,
        max_length=255
    )

    firstname: str = Field(
        min_length=1,
        max_length=255
    )

    middlename: str | None = Field(
        default=None,
        max_length=255
    )


class BulkStudentGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group_id: int = Field(
        gt=0,
        le=18446744073709551615
    )


# формирование ссылки на страницу студентов

def students_page_url(
    q: str = "",
    page: int = 1,
    group_id: int | None = None,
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

    if is_active is not None:
        params["is_active"] = (
            "true" if is_active else "false"
        )

    if notice:
        params["notice"] = notice

    if not params:
        return "/admin/students"

    return (
        "/admin/students?"
        + urlencode(params)
    )


# получение списка учебных групп

async def get_groups(token: str):
    groups = []

    offset = 0

    limit = 100

    while True:

        result = await api_request(
            "GET",
            "/journal/groups",
            token=token,
            params={
                "limit": limit,
                "offset": offset
            }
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

        items = result["groups"]

        for group in items:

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

        groups.extend(items)

        offset += len(items)

        if offset >= result["total"]:
            break

        if not items:
            raise HTTPException(
                status_code=502,
                detail="Не удалось получить полный список учебных групп"
            )

    return groups


# получение информации о студенте

async def get_student(
    token: str,
    student_id: int
):
    result = await api_request(
        "GET",
        f"/journal/students/{student_id}",
        token=token
    )

    if (
        not isinstance(result, dict)
        or result.get("id") != student_id
        or type(result.get("group_id")) is not int
        or not isinstance(result.get("surname"), str)
        or not isinstance(result.get("firstname"), str)
        or type(result.get("is_active")) is not bool
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные студента"
        )

    if (
        result.get("middlename") is not None
        and not isinstance(result["middlename"], str)
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные студента"
        )

    return result


# получение текстового поля формы

def get_text_field(
    form,
    field_name: str
):
    value = form.get(
        field_name,
        ""
    )

    if not isinstance(value, str):
        return ""

    return value.strip()


# получение данных формы

def get_student_data(form):
    return {
        "group_id": get_text_field(
            form,
            "group_id"
        ),

        "surname": get_text_field(
            form,
            "surname"
        ),

        "firstname": get_text_field(
            form,
            "firstname"
        ),

        "middlename": (
            get_text_field(
                form,
                "middlename"
            ) or None
        )
    }


# разбор списка студентов

def parse_bulk_students(text: str):

    students = []
    errors = []

    seen_names = {}

    if len(text) > MAX_BULK_TEXT_LENGTH:
        return [], [{
            "row": None,
            "message": "Превышен допустимый размер списка студентов"
        }]

    lines = [
        (index, line)
        for index, line in enumerate(
            text.splitlines(),
            start=1
        )
        if line.strip()
    ]

    if not lines:
        return [], [{
            "row": None,
            "message": "Введите список студентов"
        }]

    if len(lines) > MAX_BULK_STUDENTS:
        return [], [{
            "row": None,
            "message": (
                f"Можно добавить не более "
                f"{MAX_BULK_STUDENTS} студентов за одну операцию"
            )
        }]


    # обработка отдельных строк

    for index, line in lines:

        if "\t" in line:

            parts = [
                " ".join(part.split())
                for part in line.split("\t")
            ]

        else:

            parts = line.split(maxsplit=2)


        # проверка количества полей

        if (
            len(parts) not in (2, 3)
            or not parts[0]
            or not parts[1]
        ):
            errors.append({
                "row": index,
                "full_name": line.strip(),
                "message": (
                    "Укажите фамилию и имя студента. "
                    "Отчество является необязательным."
                )
            })

            continue


        # подготовка данных студента

        surname = parts[0]
        firstname = parts[1]

        middlename = (
            parts[2].strip() or None
            if len(parts) == 3
            else None
        )

        full_name = " ".join(
            value
            for value in [
                surname,
                firstname,
                middlename
            ]
            if value
        )


        # проверка данных

        try:

            data = BulkStudentItem.model_validate({
                "surname": surname,
                "firstname": firstname,
                "middlename": middlename
            })

        except ValidationError:

            errors.append({
                "row": index,
                "full_name": full_name,
                "message": (
                    "Фамилия, имя или отчество "
                    "превышают допустимую длину"
                )
            })

            continue


        # проверка повторяющихся записей

        name_key = (
            " ".join(surname.split()).casefold(),
            " ".join(firstname.split()).casefold(),
            " ".join((middlename or "").split()).casefold()
        )

        if name_key in seen_names:

            errors.append({
                "row": index,
                "full_name": full_name,
                "message": (
                    "Студент повторяется в списке. "
                    f"Первая запись: строка {seen_names[name_key]}"
                )
            })

            continue

        seen_names[name_key] = index


        # добавление проверенных данных

        students.append({
            "row": index,
            **data.model_dump()
        })

    return students, errors


# обработка ошибок массового добавления

def get_bulk_student_errors(
    error: HTTPException,
    students: list
):
    errors = []

    if not isinstance(error.detail, dict):
        return errors

    items = error.detail.get("errors")

    if not isinstance(items, list):
        return errors

    for item in items:

        if not isinstance(item, dict):
            continue

        row = item.get("row")

        if (
            type(row) is int
            and 1 <= row <= len(students)
        ):
            student = students[row - 1]

            errors.append({
                "row": student["row"],

                "full_name": " ".join(
                    value
                    for value in [
                        student["surname"],
                        student["firstname"],
                        student["middlename"]
                    ]
                    if value
                ),

                "message": (
                    item["message"]
                    if isinstance(item.get("message"), str)
                    else "Некорректные данные студента"
                )
            })

    return errors


# формирование страницы студентов

async def render_students_page(
    request: Request,
    user: dict,
    q: str = "",
    page: int = 1,
    group_id: int | None = None,
    is_active: bool | None = None,
    notice: str | None = None,
    error_message: str | None = None,
    form_error: str | None = None,
    form_data: dict | None = None,
    open_create: bool = False,
    edit_student_id: int | None = None,
    edit_original_group_id: int | None = None,
    status_code: int = 200,
    open_bulk: bool = False,
    bulk_group_id: str = "",
    bulk_text: str = "",
    bulk_students: list | None = None,
    bulk_errors: list | None = None,
    bulk_error: str | None = None,
    bulk_preview: bool = False
):
    token = get_token(request)

    q = q.strip()

    students = []

    groups = []
    active_groups = []

    students_error = None
    groups_error = None

    total = 0
    total_pages = 1

    offset = (page - 1) * PAGE_SIZE

    params = {
        "limit": PAGE_SIZE,
        "offset": offset
    }

    if q:
        params["q"] = q

    if group_id is not None:
        params["group_id"] = group_id

    if is_active is not None:
        params["is_active"] = is_active


    # получение списка студентов

    try:
        result = await api_request(
            "GET",
            "/journal/students",
            token=token,
            params=params
        )

        if (
            not isinstance(result, dict)
            or not isinstance(result.get("students"), list)
            or type(result.get("total")) is not int
            or result["total"] < 0
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректный список студентов"
            )

        students = result["students"]

        total = result["total"]

        total_pages = max(
            1,
            (total + PAGE_SIZE - 1) // PAGE_SIZE
        )

        if page > total_pages:

            return RedirectResponse(
                students_page_url(
                    q=q,
                    page=total_pages,
                    group_id=group_id,
                    is_active=is_active,
                    notice=notice
                ),
                status_code=303
            )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        students_error = get_error_message(error)

        status_code = error.status_code

        students = []

        total = 0
        total_pages = 1

        page = 1
        offset = 0


    # получение списка учебных групп

    try:
        groups = await get_groups(token)

        active_groups = [
            group
            for group in groups
            if group["is_active"]
        ]

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        groups_error = (
            "Не удалось загрузить список учебных групп. "
            "Попробуйте обновить страницу."
        )

        status_code = error.status_code


    # формирование справочника учебных групп

    groups_by_id = {
        group["id"]: group
        for group in groups
    }


    # формирование HTML

    return render_page(
        request=request,
        template="admin/students.html",
        user=user,
        context={
            "students": students,

            "groups": groups,
            "active_groups": active_groups,
            "groups_by_id": groups_by_id,

            "q": q,

            "selected_group_id": group_id,

            "selected_is_active": is_active,

            "page": page,
            "total": total,
            "total_pages": total_pages,

            "first_student": (
                offset + 1 if total else 0
            ),

            "last_student": min(
                offset + PAGE_SIZE,
                total
            ),

            "previous_url": students_page_url(
                q=q,
                page=max(1, page - 1),
                group_id=group_id,
                is_active=is_active
            ),

            "next_url": students_page_url(
                q=q,
                page=min(total_pages, page + 1),
                group_id=group_id,
                is_active=is_active
            ),

            "refresh_url": students_page_url(
                q=q,
                page=page,
                group_id=group_id,
                is_active=is_active
            ),

            "notice": NOTICES.get(notice),

            "students_error": students_error,

            "groups_error": groups_error,

            "error_message": error_message,

            "form_error": form_error,

            "open_create": open_create,

            # массовое добавление студентов

            "open_bulk": open_bulk,

            "bulk_group_id": (
                bulk_group_id
                or (
                    str(group_id)
                    if group_id in groups_by_id
                    and groups_by_id[group_id]["is_active"]
                    else ""
                )
            ),

            "bulk_text": bulk_text,

            "bulk_students": bulk_students or [],

            "bulk_errors": bulk_errors or [],

            "bulk_error": bulk_error,

            "bulk_preview": bulk_preview,

            "max_bulk_students": MAX_BULK_STUDENTS,

            "max_bulk_text_length": MAX_BULK_TEXT_LENGTH,

            "edit_student_id": edit_student_id,

            "edit_original_group_id": edit_original_group_id,

            "form_data": (
                form_data
                if form_data is not None
                else {
                    "group_id": "",
                    "surname": "",
                    "firstname": "",
                    "middlename": None
                }
            )
        },
        status_code=status_code
    )


# страница списка студентов

@router.get("")
async def admin_students(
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

    # проверка фильтра по учебной группе

    selected_group_id = None

    if group_id:

        if (
            not group_id.isascii()
            or not group_id.isdigit()
            or int(group_id) <= 0
            or int(group_id) > 18446744073709551615
        ):
            raise HTTPException(
                status_code=422,
                detail="Некорректный идентификатор учебной группы"
            )

        selected_group_id = int(group_id)


    # проверка фильтра по активности

    selected_is_active = None

    if is_active:

        if is_active not in ("true", "false"):
            raise HTTPException(
                status_code=422,
                detail="Некорректный статус активности"
            )

        selected_is_active = is_active == "true"


    return await render_students_page(
        request=request,
        user=user,
        q=q,
        page=page,
        group_id=selected_group_id,
        is_active=selected_is_active,
        notice=notice
    )


# добавление студента

@router.post("/create")
async def create_student(
    request: Request,

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = get_student_data(form)

    try:
        data = StudentData.model_validate(
            form_data
        )

        await api_request(
            "POST",
            "/journal/students",
            token=token,
            json=data.model_dump()
        )

    except ValidationError:

        return await render_students_page(
            request=request,
            user=user,
            form_error=(
                "Проверьте фамилию, имя, отчество "
                "и выбранную учебную группу."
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
                "Не удалось подтвердить добавление студента. "
                "Проверьте список перед повторной попыткой."
            )

        else:

            message = get_error_message(error)

        return await render_students_page(
            request=request,
            user=user,
            form_error=message,
            form_data=form_data,
            open_create=True,
            status_code=error.status_code
        )

    return RedirectResponse(
        students_page_url(
            group_id=data.group_id,
            notice="created"
        ),
        status_code=303
    )


# массовое добавление студентов

@router.post("/bulk")
async def bulk_create_students(
    request: Request,

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    bulk_group_id = get_text_field(
        form,
        "group_id"
    )

    bulk_text = form.get(
        "students_text",
        ""
    )

    action = get_text_field(
        form,
        "action"
    )

    if not isinstance(bulk_text, str):
        bulk_text = ""

    students = []
    errors = []

    selected_group_id = None

    preview = False

    try:

        # проверка действия

        if action not in ("preview", "create"):
            raise HTTPException(
                status_code=400,
                detail="Некорректное действие"
            )


        # проверка учебной группы

        try:

            data = BulkStudentGroup.model_validate({
                "group_id": bulk_group_id
            })

        except ValidationError:

            raise HTTPException(
                status_code=422,
                detail="Выберите учебную группу"
            )

        selected_group_id = data.group_id

        groups = await get_groups(token)

        selected_group = next(
            (
                group
                for group in groups
                if group["id"] == selected_group_id
            ),
            None
        )

        if selected_group is None:
            raise HTTPException(
                status_code=404,
                detail="Учебная группа не найдена"
            )

        if not selected_group["is_active"]:
            raise HTTPException(
                status_code=409,
                detail="Учебная группа деактивирована"
            )


        # разбор списка студентов

        students, errors = parse_bulk_students(
            bulk_text
        )

        if errors:

            return await render_students_page(
                request=request,
                user=user,
                group_id=selected_group_id,
                open_bulk=True,
                bulk_group_id=bulk_group_id,
                bulk_text=bulk_text[:MAX_BULK_TEXT_LENGTH],
                bulk_students=students,
                bulk_errors=errors,
                bulk_error=(
                    "Исправьте ошибки в списке студентов"
                ),
                status_code=400
            )

        preview = True


        # предварительный просмотр

        if action == "preview":

            return await render_students_page(
                request=request,
                user=user,
                group_id=selected_group_id,
                open_bulk=True,
                bulk_group_id=bulk_group_id,
                bulk_text=bulk_text,
                bulk_students=students,
                bulk_preview=True
            )


        # подготовка запроса к API

        payload = {
            "group_id": selected_group_id,

            "students": [
                {
                    "surname": student["surname"],
                    "firstname": student["firstname"],
                    "middlename": student["middlename"]
                }
                for student in students
            ]
        }


        # массовое добавление студентов

        result = await api_request(
            "POST",
            "/journal/students/bulk",
            token=token,
            json=payload
        )


        # проверка результата операции

        if (
            not isinstance(result, dict)
            or type(result.get("group_id")) is not int
            or result["group_id"] != selected_group_id
            or type(result.get("created_count")) is not int
            or result["created_count"] != len(students)
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректный ответ API"
            )


    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect


        # обработка ошибок отдельных студентов

        errors = get_bulk_student_errors(
            error,
            students
        )


        # формирование сообщения об ошибке

        if error.status_code >= 500:

            if action == "create":

                message = (
                    "Не удалось подтвердить массовое добавление. "
                    "Проверьте список студентов "
                    "перед повторной попыткой."
                )

            else:

                message = get_error_message(error)

        elif (
            isinstance(error.detail, dict)
            and isinstance(error.detail.get("message"), str)
        ):

            message = error.detail["message"]

        else:

            message = get_error_message(error)


        # повторное отображение диалогового окна

        return await render_students_page(
            request=request,
            user=user,
            group_id=selected_group_id,
            open_bulk=True,
            bulk_group_id=bulk_group_id,
            bulk_text=bulk_text[:MAX_BULK_TEXT_LENGTH],
            bulk_students=students,
            bulk_errors=errors,
            bulk_error=message,
            bulk_preview=(
                preview
                and not errors
                and error.status_code < 500
            ),
            status_code=error.status_code
        )


    # возвращение к списку студентов

    return RedirectResponse(
        students_page_url(
            group_id=selected_group_id,
            notice="bulk_created"
        ),
        status_code=303
    )


# редактирование студента

@router.post("/{student_id}/update")
async def update_student(
    request: Request,

    student_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = get_student_data(form)

    student = None

    try:

        # получение текущих данных студента

        student = await get_student(
            token,
            student_id
        )

        data = StudentData.model_validate(
            form_data
        )

        changes = {}


        # изменение фамилии

        if data.surname != student["surname"]:
            changes["surname"] = data.surname


        # изменение имени

        if data.firstname != student["firstname"]:
            changes["firstname"] = data.firstname


        # изменение отчества

        if data.middlename != student.get("middlename"):
            changes["middlename"] = data.middlename


        # изменение учебной группы

        if data.group_id != student["group_id"]:
            changes["group_id"] = data.group_id


        # проверка наличия изменений

        if not changes:

            return RedirectResponse(
                students_page_url(
                    group_id=student["group_id"],
                    notice="unchanged"
                ),
                status_code=303
            )


        # обновление информации о студенте

        await api_request(
            "PATCH",
            f"/journal/students/{student_id}",
            token=token,
            json=changes
        )

    except ValidationError:

        return await render_students_page(
            request=request,
            user=user,
            form_error=(
                "Проверьте фамилию, имя, отчество "
                "и выбранную учебную группу."
            ),
            form_data=form_data,
            edit_student_id=student_id,
            edit_original_group_id=student["group_id"],
            status_code=422
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        if student is None or error.status_code == 404:

            return await render_students_page(
                request=request,
                user=user,
                error_message=get_error_message(error),
                status_code=error.status_code
            )

        return await render_students_page(
            request=request,
            user=user,
            form_error=get_error_message(error),
            form_data=form_data,
            edit_student_id=student_id,
            edit_original_group_id=student["group_id"],
            status_code=error.status_code
        )

    return RedirectResponse(
        students_page_url(
            group_id=data.group_id,
            notice="updated"
        ),
        status_code=303
    )


# активация и деактивация студента

@router.post("/{student_id}/activity")
async def update_student_activity(
    request: Request,

    student_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    student = None

    try:

        # проверка нового статуса

        value = form.get("is_active")

        if value not in ("true", "false"):
            raise HTTPException(
                status_code=422,
                detail="Некорректный статус активности"
            )

        is_active = value == "true"


        # получение информации о студенте

        student = await get_student(
            token,
            student_id
        )


        # проверка наличия изменений

        if student["is_active"] == is_active:

            return RedirectResponse(
                students_page_url(
                    group_id=student["group_id"],
                    notice="unchanged"
                ),
                status_code=303
            )


        # изменение активности

        await api_request(
            "PATCH",
            f"/journal/students/{student_id}",
            token=token,
            json={
                "is_active": is_active
            }
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_students_page(
            request=request,
            user=user,
            group_id=(
                student["group_id"]
                if student is not None
                else None
            ),
            error_message=get_error_message(error),
            status_code=error.status_code
        )

    return RedirectResponse(
        students_page_url(
            group_id=student["group_id"],
            notice=(
                "activated"
                if is_active
                else "deactivated"
            )
        ),
        status_code=303
    )


# удаление студента

@router.post("/{student_id}/delete")
async def delete_student(
    request: Request,

    student_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    user: dict = Depends(require_admin)
):
    await get_form_data(request)

    token = get_token(request)

    student = None

    try:

        # получение информации о студенте

        student = await get_student(
            token,
            student_id
        )


        # удаление студента

        await api_request(
            "DELETE",
            f"/journal/students/{student_id}",
            token=token
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_students_page(
            request=request,
            user=user,
            group_id=(
                student["group_id"]
                if student is not None
                else None
            ),
            error_message=get_error_message(error),
            status_code=error.status_code
        )

    return RedirectResponse(
        students_page_url(
            group_id=student["group_id"],
            notice="deleted"
        ),
        status_code=303
    )