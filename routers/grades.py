from typing import Literal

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
    tags=["Успеваемость"]
)

templates = Jinja2Templates(directory="html")


# настройки

MAX_RECORDS = 2000

MAX_COMMENT_LENGTH = 2000

GRADE_VALUES = (2, 3, 4, 5)

GRADE_STATUSES = {
    "missing": "Работа не сдана",

    "debt": "Неудовлетворительная оценка",

    "not_transferred": "Оценка не перенесена",

    "transferred": "Оценка перенесена",

    "changed": "Оценка изменена после переноса"
}

TRANSFER_STATUSES = {
    "not_graded": "Оценка отсутствует",

    "not_transferred": "Не перенесена",

    "transferred": "Перенесена",

    "changed": "Изменена после переноса"
}

STATISTICS_FIELDS = (
    "topics_count",
    "graded_count",
    "passed_count",
    "failed_count",
    "missing_count",
    "debt_count",
    "transferred_count",
    "not_transferred_count",
    "changed_count",
    "pending_transfer_count"
)


# модели запросов

class GradeRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: int = Field(
        gt=0,
        le=MAX_ID
    )

    topic_id: int = Field(
        gt=0,
        le=MAX_ID
    )

    grade: Literal[2, 3, 4, 5]

    expected_grade: Literal[2, 3, 4, 5] | None

    comment: str | None = Field(
        default=None,
        max_length=MAX_COMMENT_LENGTH
    )


class TransferRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: int = Field(
        gt=0,
        le=MAX_ID
    )

    topic_id: int = Field(
        gt=0,
        le=MAX_ID
    )

    grade: Literal[2, 3, 4, 5]


class TransferGrades(BaseModel):
    model_config = ConfigDict(extra="forbid")

    records: list[TransferRecord] = Field(
        min_length=1,
        max_length=MAX_RECORDS
    )


class ResetTransferRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: int = Field(
        gt=0,
        le=MAX_ID
    )

    topic_id: int = Field(
        gt=0,
        le=MAX_ID
    )

    expected_transferred_grade: Literal[2, 3, 4, 5] | None


class ResetTransfer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    records: list[ResetTransferRecord] = Field(
        min_length=1,
        max_length=MAX_RECORDS
    )


# вспомогательные функции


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


# проверка идентификатора

def is_valid_id(value):

    return (
        type(value) is int
        and 0 < value <= MAX_ID
    )


# проверка оценки

def is_valid_grade(value):

    return (
        type(value) is int
        and value in GRADE_VALUES
    )


# ошибка получения данных

def invalid_response(message: str):

    raise HTTPException(
        status_code=502,
        detail=message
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


# проверка повторяющихся записей

def validate_records(records):

    keys = [
        (
            record.student_id,
            record.topic_id
        )
        for record in records
    ]

    if len(keys) != len(set(keys)):

        raise HTTPException(
            status_code=400,
            detail=(
                "Список содержит повторяющиеся "
                "оценки студента по одной теме"
            )
        )


# проверка статистики студента

def validate_statistics(statistics: dict):

    if not isinstance(statistics, dict):

        invalid_response(
            "Некорректная статистика студента"
        )

    for field in STATISTICS_FIELDS:

        value = statistics.get(field)

        if (
            type(value) is not int
            or value < 0
        ):

            invalid_response(
                "Некорректная статистика успеваемости"
            )

    average_grade = statistics.get(
        "average_grade"
    )

    if average_grade is not None:

        if (
            type(average_grade) not in (int, float)
            or not 2 <= average_grade <= 5
        ):

            invalid_response(
                "Некорректный средний балл студента"
            )

    return statistics


# проверка данных журнала успеваемости

def validate_grades_response(
    result: dict,
    journal_id: int
):

    if (
        not isinstance(result, dict)
        or not isinstance(result.get("journal"), dict)
        or not isinstance(result.get("permissions"), dict)
        or not isinstance(result.get("students"), list)
        or not isinstance(result.get("topics"), list)
        or not isinstance(result.get("grades"), list)
    ):

        invalid_response(
            "Некорректные данные журнала успеваемости"
        )


    # проверка журнала

    journal = validate_journal(
        result["journal"]
    )

    if journal["id"] != journal_id:

        invalid_response(
            "Некорректный идентификатор журнала"
        )


    # проверка полномочий

    permissions = result["permissions"]

    for field in (
        "can_edit",
        "can_delete",
        "can_transfer"
    ):

        if type(permissions.get(field)) is not bool:

            invalid_response(
                "Некорректные полномочия пользователя"
            )

    allowed_topic_ids = permissions.get(
        "allowed_topic_ids"
    )

    if not isinstance(allowed_topic_ids, list):

        invalid_response(
            "Некорректный список разрешённых тем"
        )


    # проверка студентов

    student_ids = set()

    for student in result["students"]:

        if (
            not isinstance(student, dict)
            or not is_valid_id(student.get("id"))
            or student["id"] in student_ids
            or not isinstance(student.get("surname"), str)
            or not isinstance(student.get("firstname"), str)
            or (
                student.get("middlename") is not None
                and not isinstance(
                    student["middlename"],
                    str
                )
            )
            or type(student.get("is_active")) is not bool
        ):

            invalid_response(
                "Некорректные данные студента"
            )

        validate_statistics(
            student.get("statistics")
        )

        student_ids.add(
            student["id"]
        )


    # проверка тем дисциплины

    topic_ids = set()

    for topic in result["topics"]:

        if (
            not isinstance(topic, dict)
            or not is_valid_id(topic.get("id"))
            or topic["id"] in topic_ids
            or not isinstance(topic.get("name"), str)
            or type(topic.get("position")) is not int
            or topic["position"] <= 0
            or (
                topic.get("description") is not None
                and not isinstance(
                    topic["description"],
                    str
                )
            )
        ):

            invalid_response(
                "Некорректные данные темы дисциплины"
            )

        topic_ids.add(
            topic["id"]
        )


    # проверка разрешённых тем

    for topic_id in allowed_topic_ids:

        if (
            not is_valid_id(topic_id)
            or topic_id not in topic_ids
        ):

            invalid_response(
                "Обнаружена неизвестная разрешённая тема"
            )

    if len(allowed_topic_ids) != len(
        set(allowed_topic_ids)
    ):

        invalid_response(
            "Обнаружены повторяющиеся разрешённые темы"
        )


    # проверка оценок

    grade_ids = set()

    grade_keys = set()

    for grade in result["grades"]:

        if (
            not isinstance(grade, dict)
            or not is_valid_id(grade.get("id"))
            or grade["id"] in grade_ids
            or not is_valid_id(grade.get("student_id"))
            or grade["student_id"] not in student_ids
            or not is_valid_id(grade.get("topic_id"))
            or grade["topic_id"] not in topic_ids
            or not is_valid_grade(grade.get("grade"))
            or (
                grade.get("transferred_grade") is not None
                and not is_valid_grade(
                    grade["transferred_grade"]
                )
            )
            or not isinstance(grade.get("status"), str)
            or grade["status"] not in GRADE_STATUSES
            or not isinstance(
                grade.get("transfer_status"),
                str
            )
            or grade["transfer_status"] not in TRANSFER_STATUSES
            or type(grade.get("is_debt")) is not bool
            or not isinstance(grade.get("created_at"), str)
        ):

            invalid_response(
                "Некорректные данные оценки"
            )


        # проверка дополнительных данных

        if (
            grade.get("comment") is not None
            and not isinstance(grade["comment"], str)
        ):

            invalid_response(
                "Некорректный комментарий к оценке"
            )

        if (
            "user_id" in grade
            and not is_valid_id(grade["user_id"])
        ):

            invalid_response(
                "Некорректный идентификатор автора оценки"
            )

        if (
            grade.get("author_name") is not None
            and not isinstance(grade["author_name"], str)
        ):

            invalid_response(
                "Некорректные данные автора оценки"
            )


        # проверка повторяющихся оценок

        key = (
            grade["student_id"],
            grade["topic_id"]
        )

        if key in grade_keys:

            invalid_response(
                "Обнаружены повторяющиеся оценки"
            )

        grade_ids.add(
            grade["id"]
        )

        grade_keys.add(key)

    return result


# получение журнала успеваемости через API

async def get_grades(
    token: str,
    journal_id: int
):

    result = await api_request(
        "GET",

        f"/journal/grades/{journal_id}",

        token=token
    )

    return validate_grades_response(
        result,
        journal_id
    )


# определение полномочий для отдельной ячейки

def get_cell_permissions(
    student: dict,
    topic: dict,
    grade: dict | None,
    permissions: dict,
    user: dict
):

    roles = set(
        user["roles"]
    )

    is_teacher = "teacher" in roles

    is_assistant = "assistant" in roles

    allowed_topic_ids = permissions[
        "allowed_topic_ids"
    ]

    can_edit = (
        permissions["can_edit"]
        and topic["id"] in allowed_topic_ids
    )


    # ограничения группового аккаунта

    if "group" in roles:

        can_edit = False


    # ограничения неактивных студентов

    if not student["is_active"]:

        if not is_teacher or grade is None:

            can_edit = False


    # дополнительные ограничения ассистента

    if (
        can_edit
        and is_assistant
        and not is_teacher
        and grade is not None
    ):

        is_own_grade = (
            grade.get("user_id")
            == user["id"]
        )

        # чужой комментарий может быть скрыт API,
        # поэтому окончательная проверка выполняется сервером

        if (
            not is_own_grade
            and grade.get("comment") is not None
        ):

            can_edit = False


    # возможность изменения комментария

    can_comment = (
        can_edit
        and grade is not None
        and (
            is_teacher
            or (
                is_assistant
                and grade.get("user_id") == user["id"]
            )
        )
    )


    # возможность удаления оценки

    can_delete = (
        permissions["can_delete"]
        and grade is not None
        and grade.get("transferred_grade") is None
    )


    # возможность подтверждения переноса

    can_transfer = (
        permissions["can_transfer"]
        and grade is not None
        and grade.get("transfer_status") in (
            "not_transferred",
            "changed"
        )
    )


    # возможность сброса переноса

    can_reset_transfer = (
        permissions["can_transfer"]
        and grade is not None
        and grade.get("transferred_grade") is not None
    )

    return {
        "can_edit": can_edit,

        "can_comment": can_comment,

        "can_delete": can_delete,

        "can_transfer": can_transfer,

        "can_reset_transfer": can_reset_transfer
    }


# подготовка отдельной ячейки

def prepare_grade_cell(
    student: dict,
    topic: dict,
    grade: dict | None,
    permissions: dict,
    user: dict
):

    cell_permissions = get_cell_permissions(
        student,
        topic,
        grade,
        permissions,
        user
    )


    # ячейка без оценки

    if grade is None:

        return {
            "id": None,

            "student_id": str(
                student["id"]
            ),

            "topic_id": str(
                topic["id"]
            ),

            "grade": None,

            "transferred_grade": None,

            "status": "missing",

            "status_name": GRADE_STATUSES[
                "missing"
            ],

            "transfer_status": "not_graded",

            "transfer_status_name": TRANSFER_STATUSES[
                "not_graded"
            ],

            "has_grade": False,

            "is_debt": True,

            "comment": None,

            "author_name": None,

            "created_at": None,

            **cell_permissions
        }


    # ячейка с существующей оценкой

    return {
        "id": str(
            grade["id"]
        ),

        "student_id": str(
            student["id"]
        ),

        "topic_id": str(
            topic["id"]
        ),

        "grade": grade["grade"],

        "transferred_grade": grade.get(
            "transferred_grade"
        ),

        "status": grade["status"],

        "status_name": GRADE_STATUSES[
            grade["status"]
        ],

        "transfer_status": grade[
            "transfer_status"
        ],

        "transfer_status_name": TRANSFER_STATUSES[
            grade["transfer_status"]
        ],

        "has_grade": True,

        "is_debt": grade["is_debt"],

        "comment": grade.get(
            "comment"
        ),

        "author_name": grade.get(
            "author_name"
        ),

        "created_at": grade.get(
            "created_at"
        ),

        **cell_permissions
    }


# подготовка таблицы успеваемости

def prepare_grades_table(
    result: dict,
    user: dict
):

    permissions = result[
        "permissions"
    ].copy()

    permissions["allowed_topic_ids"] = set(
        permissions["allowed_topic_ids"]
    )


    # формирование словаря существующих оценок

    grades = {
        (
            grade["student_id"],
            grade["topic_id"]
        ): grade
        for grade in result["grades"]
    }


    # подготовка тем дисциплины

    topics = []

    for topic in result["topics"]:

        topics.append({
            **topic,

            "id": str(
                topic["id"]
            ),

            "number_label": str(
                topic["position"]
            ).zfill(2),

            "can_edit": (
                permissions["can_edit"]
                and topic["id"] in permissions[
                    "allowed_topic_ids"
                ]
            )
        })


    # подготовка студентов

    students = []

    for number, student in enumerate(
        result["students"],
        start=1
    ):

        cells = {}


        # формирование оценок по темам

        for topic in result["topics"]:

            grade = grades.get(
                (
                    student["id"],
                    topic["id"]
                )
            )

            cells[str(topic["id"])] = (
                prepare_grade_cell(
                    student,
                    topic,
                    grade,
                    permissions,
                    user
                )
            )


        # подготовка строки студента

        students.append({
            **student,

            "id": str(
                student["id"]
            ),

            "number": number,

            "full_name": get_student_name(
                student
            ),

            "grades": cells
        })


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


    # подготовка статистики журнала

    active_students = [
        student
        for student in students
        if student["is_active"]
    ]

    pending_transfer_count = sum(
        student["statistics"][
            "pending_transfer_count"
        ]
        for student in students
    )

    debt_count = sum(
        student["statistics"][
            "debt_count"
        ]
        for student in active_students
    )

    passed_count = sum(
        student["statistics"][
            "passed_count"
        ]
        for student in active_students
    )


    # подготовка полномочий для браузера

    prepared_permissions = {
        "can_edit": permissions["can_edit"],

        "can_delete": permissions["can_delete"],

        "can_transfer": permissions["can_transfer"],

        "allowed_topic_ids": [
            str(topic_id)
            for topic_id in sorted(
                permissions["allowed_topic_ids"]
            )
        ]
    }

    return {
        "journal": journal,

        "permissions": prepared_permissions,

        "students": students,

        "topics": topics,

        "students_count": len(students),

        "active_students_count": len(
            active_students
        ),

        "topics_count": len(topics),

        "grades_count": len(
            result["grades"]
        ),

        "pending_transfer_count": pending_transfer_count,

        "debt_count": debt_count,

        "passed_count": passed_count,

        "can_edit": permissions["can_edit"],

        "can_delete": permissions["can_delete"],

        "can_transfer": permissions["can_transfer"]
    }


# страница журнала успеваемости

@router.get("/{journal_id}/grades")
async def grades_page(
    request: Request,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    )
):

    user = await get_current_user(
        request
    )

    if user is None:

        return RedirectResponse(
            "/login",
            status_code=303
        )

    token = get_token(request)

    grades_error = None

    status_code = 200


    # данные по умолчанию

    data = {
        "journal": None,

        "permissions": {
            "can_edit": False,

            "can_delete": False,

            "can_transfer": False,

            "allowed_topic_ids": []
        },

        "students": [],

        "topics": [],

        "students_count": 0,

        "active_students_count": 0,

        "topics_count": 0,

        "grades_count": 0,

        "pending_transfer_count": 0,

        "debt_count": 0,

        "passed_count": 0,

        "can_edit": False,

        "can_delete": False,

        "can_transfer": False
    }


    # получение данных успеваемости

    try:

        result = await get_grades(
            token,
            journal_id
        )

        data = prepare_grades_table(
            result,
            user
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(
            error
        )

        if redirect is not None:

            return redirect

        if error.status_code == 404:

            raise

        grades_error = get_error_message(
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

        name="journals/grades.html",

        context={
            "user": user,

            "is_admin": "admin" in roles,

            "is_teacher": "teacher" in roles,

            "is_assistant": "assistant" in roles,

            "is_group": "group" in roles,

            "csrf_token": csrf_token,

            "journal_id": journal_id,

            "grades_error": grades_error,

            "grade_values": GRADE_VALUES,

            "grade_statuses": GRADE_STATUSES,

            "transfer_statuses": TRANSFER_STATUSES,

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

@router.get("/{journal_id}/grades/data")
async def grades_data(
    request: Request,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    )
):

    user = await require_user(
        request
    )

    token = get_token(request)

    result = await get_grades(
        token,
        journal_id
    )

    return prepare_grades_table(
        result,
        user
    )


# выставление или изменение оценки

@router.patch("/{journal_id}/grades/cell")
async def update_grade(
    request: Request,

    data: GradeRecord,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    )
):

    await require_user(request)

    check_csrf(request)

    token = get_token(request)


    # подготовка записи

    record = {
        "student_id": data.student_id,

        "topic_id": data.topic_id,

        "grade": data.grade,

        "expected_grade": data.expected_grade
    }


    # подготовка комментария

    # если комментарий не передан,
    # API сохранит прежнее значение

    if "comment" in data.model_fields_set:

        comment = data.comment

        if comment is not None:

            comment = comment.strip()

        record["comment"] = comment or None


    # сохранение оценки

    result = await api_request(
        "PUT",

        f"/journal/grades/{journal_id}",

        token=token,

        json={
            "records": [record]
        }
    )

    return {
        "message": "Оценка сохранена",

        "journal_id": str(journal_id),

        "student_id": str(
            data.student_id
        ),

        "topic_id": str(
            data.topic_id
        ),

        "grade": data.grade,

        "created_count": result.get(
            "created_count"
        ),

        "updated_count": result.get(
            "updated_count"
        ),

        "unchanged_count": result.get(
            "unchanged_count"
        )
    }


# удаление оценки

@router.delete("/{journal_id}/grades/cell")
async def delete_grade(
    request: Request,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    ),

    student_id: int = Query(
        gt=0,
        le=MAX_ID
    ),

    topic_id: int = Query(
        gt=0,
        le=MAX_ID
    )
):

    await require_user(request)

    check_csrf(request)

    token = get_token(request)


    # удаление оценки через API

    await api_request(
        "DELETE",

        f"/journal/grades/{journal_id}",

        token=token,

        params={
            "student_id": student_id,

            "topic_id": topic_id
        }
    )

    return {
        "message": "Оценка удалена",

        "journal_id": str(journal_id),

        "student_id": str(student_id),

        "topic_id": str(topic_id)
    }


# подтверждение переноса оценок

@router.post("/{journal_id}/grades/transfer")
async def transfer_grades(
    request: Request,

    data: TransferGrades,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    )
):

    await require_user(request)

    check_csrf(request)

    token = get_token(request)


    # проверка повторяющихся записей

    validate_records(
        data.records
    )


    # подготовка записей

    records = [
        record.model_dump()
        for record in data.records
    ]


    # подтверждение переноса

    result = await api_request(
        "POST",

        f"/journal/grades/{journal_id}/transfer",

        token=token,

        json={
            "records": records
        }
    )

    return {
        "message": "Перенос оценок подтверждён",

        "journal_id": str(journal_id),

        "transferred_count": result.get(
            "transferred_count"
        ),

        "unchanged_count": result.get(
            "unchanged_count"
        )
    }


# сброс отметок переноса

@router.post("/{journal_id}/grades/transfer/reset")
async def reset_grade_transfer(
    request: Request,

    data: ResetTransfer,

    journal_id: int = Path(
        gt=0,
        le=MAX_ID
    )
):

    await require_user(request)

    check_csrf(request)

    token = get_token(request)


    # проверка повторяющихся записей

    validate_records(
        data.records
    )


    # подготовка записей

    records = [
        record.model_dump()
        for record in data.records
    ]


    # сброс отметок переноса

    result = await api_request(
        "POST",

        f"/journal/grades/{journal_id}/transfer/reset",

        token=token,

        json={
            "records": records
        }
    )

    return {
        "message": "Отметки переноса сброшены",

        "journal_id": str(journal_id),

        "reset_count": result.get(
            "reset_count"
        ),

        "unchanged_count": result.get(
            "unchanged_count"
        )
    }