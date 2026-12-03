from datetime import datetime

from fastapi import (
    APIRouter,
    Request,
    HTTPException,
    Query,
    Path
)

from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from pydantic import (
    BaseModel,
    ConfigDict,
    Field
)

from services.api import api_request

from services.security import (
    get_csrf_token,
    set_csrf_cookie,
    validate_csrf_token,
    disable_cache
)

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
    validate_journal
)


router = APIRouter(
    prefix="/journals",
    tags=["Посещаемость"]
)

templates = Jinja2Templates(directory="html")


# настройки

MAX_RECORDS = 500

MAX_COMMENT_LENGTH = 2000


# модели запросов

class CreateLesson(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date: str = Field(
        min_length=1,
        max_length=32
    )


class UpdateCell(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date: str = Field(
        min_length=1,
        max_length=32
    )

    student_id: int = Field(
        gt=0,
        le=MAX_ID
    )

    attendance_status_id: int = Field(
        gt=0,
        le=MAX_ID
    )

    comment: str | None = Field(
        default=None,
        max_length=MAX_COMMENT_LENGTH
    )


# проверка авторизации

async def require_user(request: Request):
    user = await get_current_user(request)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Необходимо авторизоваться"
        )

    return user


# проверка CSRF-токена

def check_csrf(request: Request):
    validate_csrf_token(
        request,
        request.headers.get("X-CSRF-Token")
    )


# проверка даты учебного занятия

def parse_lesson_date(
    value: str,
    status_code: int = 422
):
    try:

        if not isinstance(value, str):
            raise ValueError

        result = datetime.fromisoformat(value)

        if (
            result.tzinfo is not None
            or result.microsecond != 0
            or "T" not in value
        ):
            raise ValueError

    except ValueError as exc:

        raise HTTPException(
            status_code=status_code,
            detail="Некорректная дата или время занятия"
        ) from exc

    return result.isoformat(
        timespec="seconds"
    )


# получение полного имени студента

def get_student_name(student: dict):
    return " ".join(
        value
        for value in (
            student["surname"],
            student["firstname"],
            student.get("middlename")
        )
        if value
    )


# проверка данных посещаемости

def validate_attendance_response(
    result: dict,
    journal_id: int
):
    if (
        not isinstance(result, dict)
        or not isinstance(result.get("journal"), dict)
        or not isinstance(result.get("permissions"), dict)
        or not isinstance(result.get("statuses"), list)
        or not isinstance(result.get("students"), list)
        or not isinstance(result.get("lessons"), list)
        or not isinstance(result.get("attendance"), list)
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные посещаемости"
        )

    journal = validate_journal(
        result["journal"]
    )

    if journal["id"] != journal_id:
        raise HTTPException(
            status_code=502,
            detail="Некорректный идентификатор журнала"
        )

    if type(result["permissions"].get("can_edit")) is not bool:
        raise HTTPException(
            status_code=502,
            detail="Некорректные полномочия пользователя"
        )


    # проверка справочника статусов

    status_ids = set()

    status_codes = set()

    for status in result["statuses"]:

        if (
            not isinstance(status, dict)
            or type(status.get("id")) is not int
            or status["id"] <= 0
            or status["id"] in status_ids
            or not isinstance(status.get("code"), str)
            or not status["code"]
            or status["code"] in status_codes
            or not isinstance(status.get("name"), str)
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректный статус посещаемости"
            )

        status_ids.add(status["id"])

        status_codes.add(status["code"])


    # проверка статуса присутствия

    present_status_id = result.get(
        "present_status_id"
    )

    if present_status_id is not None:

        if (
            type(present_status_id) is not int
            or present_status_id not in status_ids
            or not any(
                status["id"] == present_status_id
                and status["code"] == "П"
                for status in result["statuses"]
            )
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректный статус присутствия"
            )


    # проверка студентов

    student_ids = set()

    for student in result["students"]:

        if (
            not isinstance(student, dict)
            or type(student.get("id")) is not int
            or student["id"] <= 0
            or student["id"] in student_ids
            or not isinstance(student.get("surname"), str)
            or not isinstance(student.get("firstname"), str)
            or (
                student.get("middlename") is not None
                and not isinstance(student["middlename"], str)
            )
            or type(student.get("is_active")) is not bool
            or not isinstance(student.get("statistics"), dict)
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректные данные студента"
            )

        statistics = student["statistics"]

        if (
            type(statistics.get("total_records")) is not int
            or statistics["total_records"] < 0
            or not isinstance(statistics.get("statuses"), dict)
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректная статистика посещаемости"
            )

        for field in ("present_count", "absence_count"):

            value = statistics.get(field)

            if value is not None and (
                type(value) is not int
                or value < 0
            ):
                raise HTTPException(
                    status_code=502,
                    detail="Некорректная статистика посещаемости"
                )

        for code, count in statistics["statuses"].items():

            if (
                code not in status_codes
                or type(count) is not int
                or count < 0
            ):
                raise HTTPException(
                    status_code=502,
                    detail="Некорректная статистика статусов"
                )

        student_ids.add(student["id"])


    # проверка дат занятий

    lessons = [
        parse_lesson_date(
            value,
            status_code=502
        )
        for value in result["lessons"]
    ]

    lesson_dates = set(lessons)

    if len(lessons) != len(lesson_dates):
        raise HTTPException(
            status_code=502,
            detail="Обнаружены повторяющиеся занятия"
        )

    result["lessons"] = sorted(lessons)


    # проверка записей посещаемости

    record_keys = set()

    statuses_by_id = {
        status["id"]: status
        for status in result["statuses"]
    }

    for record in result["attendance"]:

        if (
            not isinstance(record, dict)
            or type(record.get("id")) is not int
            or record["id"] <= 0
            or type(record.get("student_id")) is not int
            or record["student_id"] not in student_ids
            or type(record.get("attendance_status_id")) is not int
            or record["attendance_status_id"] not in status_ids
            or not isinstance(record.get("status_code"), str)
            or (
                record.get("comment") is not None
                and not isinstance(record["comment"], str)
            )
        ):
            raise HTTPException(
                status_code=502,
                detail="Некорректная запись посещаемости"
            )

        status = statuses_by_id[
            record["attendance_status_id"]
        ]

        if record["status_code"] != status["code"]:
            raise HTTPException(
                status_code=502,
                detail="Некорректный код статуса посещаемости"
            )

        record["date"] = parse_lesson_date(
            record.get("date"),
            status_code=502
        )

        if record["date"] not in lesson_dates:
            raise HTTPException(
                status_code=502,
                detail="Запись относится к неизвестному занятию"
            )

        key = (
            record["student_id"],
            record["date"]
        )

        if key in record_keys:
            raise HTTPException(
                status_code=502,
                detail="Обнаружены повторяющиеся записи посещаемости"
            )

        record_keys.add(key)

    return result


# получение посещаемости через API

async def get_attendance(
    token: str,
    journal_id: int
):
    result = await api_request(
        "GET",
        f"/journal/attendance/{journal_id}",
        token=token
    )

    return validate_attendance_response(
        result,
        journal_id
    )


# подготовка таблицы посещаемости

def prepare_attendance_table(result: dict):
    present_status_id = result.get(
        "present_status_id"
    )

    statuses = {
        status["id"]: status
        for status in result["statuses"]
    }


    # подготовка учебных занятий

    lessons = []

    for value in result["lessons"]:

        lesson_date = datetime.fromisoformat(
            value
        )

        lessons.append({
            "date": value,

            "date_label": lesson_date.strftime(
                "%d.%m"
            ),

            "time_label": lesson_date.strftime(
                "%H:%M:%S"
                if lesson_date.second
                else "%H:%M"
            ),

            "full_date_label": lesson_date.strftime(
                "%d.%m.%Y %H:%M:%S"
            )
        })


    # формирование словаря посещаемости

    attendance = {
        student["id"]: {}
        for student in result["students"]
    }

    for record in result["attendance"]:

        status = statuses[
            record["attendance_status_id"]
        ]

        is_present = (
            record["attendance_status_id"]
            == present_status_id
        )

        attendance[record["student_id"]][record["date"]] = {
            "id": str(record["id"]),

            "status_id": str(
                record["attendance_status_id"]
            ),

            "status_code": status["code"],

            "status_name": status["name"],

            "is_present": is_present,

            "display_code": (
                "" if is_present else status["code"]
            ),

            "comment": record.get("comment")
        }


    # подготовка студентов

    students = []

    for number, student in enumerate(
        result["students"],
        start=1
    ):
        students.append({
            **student,

            "id": str(student["id"]),

            "number": number,

            "full_name": get_student_name(
                student
            ),

            "attendance": attendance[
                student["id"]
            ]
        })


    # определение возможности редактирования

    can_edit = result["permissions"]["can_edit"]

    active_students_count = sum(
        1
        for student in students
        if student["is_active"]
    )

    can_create = (
        can_edit
        and present_status_id is not None
        and 0 < active_students_count <= MAX_RECORDS
    )


    # подготовка справочника статусов

    prepared_statuses = [
        {
            **status,

            "id": str(status["id"])
        }
        for status in result["statuses"]
    ]


    # подготовка идентификаторов журнала

    journal = result["journal"].copy()

    for field in (
        "id",
        "group_id",
        "subject_id",
        "years_id"
    ):
        journal[field] = str(
            journal[field]
        )


    return {
        "journal": journal,

        "students": students,

        "lessons": lessons,

        "statuses": prepared_statuses,

        "present_status_id": (
            str(present_status_id)
            if present_status_id is not None
            else None
        ),

        "students_count": len(students),

        "active_students_count": active_students_count,

        "lessons_count": len(lessons),

        "can_edit": can_edit,

        "can_create": can_create
    }


# страница журнала посещаемости

@router.get("/{journal_id}/attendance")
async def attendance_page(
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

    attendance_error = None

    status_code = 200

    data = {
        "journal": None,

        "students": [],
        "lessons": [],
        "statuses": [],

        "present_status_id": None,

        "students_count": 0,
        "active_students_count": 0,
        "lessons_count": 0,

        "can_edit": False,
        "can_create": False
    }


    # получение данных посещаемости

    try:

        result = await get_attendance(
            token,
            journal_id
        )

        data = prepare_attendance_table(
            result
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        if error.status_code == 404:
            raise

        attendance_error = get_error_message(
            error
        )

        status_code = error.status_code


    # определение ролей пользователя

    roles = set(
        user["roles"]
    )


    # получение CSRF-токена

    csrf_token = get_csrf_token(
        request
    )


    # формирование HTML

    response = templates.TemplateResponse(
        request=request,

        name="journals/attendance.html",

        context={
            "user": user,

            "is_admin": "admin" in roles,
            "is_teacher": "teacher" in roles,
            "is_assistant": "assistant" in roles,
            "is_group": "group" in roles,

            "csrf_token": csrf_token,

            "journal_id": journal_id,

            "attendance_error": attendance_error,

            "max_records": MAX_RECORDS,

            "max_comment_length": MAX_COMMENT_LENGTH,

            **data
        },

        status_code=status_code
    )

    set_csrf_cookie(
        response,
        csrf_token
    )

    disable_cache(response)

    return response


# получение актуальных данных таблицы

@router.get("/{journal_id}/attendance/data")
async def attendance_data(
    request: Request,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    )
):
    await require_user(request)

    token = get_token(request)

    result = await get_attendance(
        token,
        journal_id
    )

    return prepare_attendance_table(
        result
    )


# добавление учебного занятия

@router.post(
    "/{journal_id}/attendance/lessons",
    status_code=201
)
async def create_lesson(
    request: Request,

    data: CreateLesson,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    )
):
    await require_user(request)

    check_csrf(request)

    token = get_token(request)

    lesson_date = parse_lesson_date(
        data.date
    )


    # получение актуального состава журнала

    result = await get_attendance(
        token,
        journal_id
    )


    # проверка полномочий

    if not result["permissions"]["can_edit"]:
        raise HTTPException(
            status_code=403,
            detail="Нет доступа к изменению посещаемости"
        )


    # проверка статуса присутствия

    present_status_id = result.get(
        "present_status_id"
    )

    if present_status_id is None:
        raise HTTPException(
            status_code=409,
            detail="Статус присутствия не настроен"
        )


    # проверка существующего занятия

    if lesson_date in result["lessons"]:
        raise HTTPException(
            status_code=409,
            detail=(
                "Занятие на указанную дату "
                "и время уже существует"
            )
        )


    # получение активных студентов

    active_students = [
        student
        for student in result["students"]
        if student["is_active"]
    ]

    if not active_students:
        raise HTTPException(
            status_code=409,
            detail="В группе нет активных студентов"
        )

    if len(active_students) > MAX_RECORDS:
        raise HTTPException(
            status_code=409,
            detail=(
                "Превышено допустимое "
                "количество студентов"
            )
        )


    # подготовка записей посещаемости

    records = [
        {
            "student_id": student["id"],

            "attendance_status_id": present_status_id
        }
        for student in active_students
    ]


    # создание занятия

    await api_request(
        "POST",

        f"/journal/attendance/{journal_id}/lessons",

        token=token,

        json={
            "date": lesson_date,

            "records": records
        }
    )

    return {
        "message": "Учебное занятие успешно добавлено",

        "journal_id": str(journal_id),

        "date": lesson_date,

        "records_count": len(records)
    }


# изменение ячейки посещаемости

@router.patch("/{journal_id}/attendance/cell")
async def update_cell(
    request: Request,

    data: UpdateCell,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    )
):
    await require_user(request)

    check_csrf(request)

    token = get_token(request)

    lesson_date = parse_lesson_date(
        data.date
    )


    # подготовка записи посещаемости

    record = {
        "student_id": data.student_id,

        "attendance_status_id": data.attendance_status_id
    }


    # подготовка комментария

    # если комментарий не передан,
    # API сохранит прежнее значение

    if "comment" in data.model_fields_set:

        comment = data.comment

        if comment is not None:

            comment = comment.strip()

        record["comment"] = comment or None


    # обновление посещаемости студента

    await api_request(
        "PUT",

        f"/journal/attendance/{journal_id}/lessons",

        token=token,

        json={
            "date": lesson_date,

            "records": [record]
        }
    )

    return {
        "message": "Посещаемость обновлена",

        "journal_id": str(journal_id),

        "student_id": str(data.student_id),

        "attendance_status_id": str(
            data.attendance_status_id
        ),

        "date": lesson_date
    }


# удаление учебного занятия

@router.delete("/{journal_id}/attendance/lessons")
async def delete_lesson(
    request: Request,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    date: str = Query(
        min_length=1,
        max_length=32
    )
):
    await require_user(request)

    check_csrf(request)

    token = get_token(request)

    lesson_date = parse_lesson_date(date)


    # удаление посещаемости занятия

    result = await api_request(
        "DELETE",

        f"/journal/attendance/{journal_id}/lessons",

        token=token,

        params={
            "date": lesson_date
        }
    )

    return {
        "message": "Учебное занятие удалено",

        "journal_id": str(journal_id),

        "date": lesson_date,

        "deleted_count": result.get(
            "deleted_count"
        )
    }