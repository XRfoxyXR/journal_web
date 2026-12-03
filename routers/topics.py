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

from routers.subjects import get_subject

from routers.admin import (
    require_admin,
    get_form_data,
    render_page,
    get_error_message,
    get_authorization_redirect
)


router = APIRouter(
    prefix="/admin/topics",
    tags=["Темы дисциплин"]
)


# настройки

MAX_BULK_TOPICS = 500
MAX_REORDER_TOPICS = 5000

NOTICES = {
    "created": "Тема успешно создана",
    "bulk_created": "Темы успешно добавлены",
    "updated": "Тема обновлена",
    "unchanged": "Нет изменений для сохранения",
    "reordered": "Последовательность тем изменена",
    "deleted": "Тема удалена"
}


# модели запросов

class TopicData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=1,
        max_length=255
    )

    description: str | None = Field(
        default=None,
        max_length=16000
    )


# формирование ссылки на страницу тем

def topics_page_url(
    subject_id: int,
    q: str = "",
    notice: str | None = None
):
    params = {
        "subject_id": subject_id
    }

    if q:
        params["q"] = q

    if notice:
        params["notice"] = notice

    return (
        "/admin/topics?"
        + urlencode(params)
    )


# проверка данных темы

def validate_topic(
    topic: dict,
    subject_id: int
):
    if (
        not isinstance(topic, dict)
        or type(topic.get("id")) is not int
        or topic["id"] <= 0
        or type(topic.get("subject_id")) is not int
        or topic["subject_id"] != subject_id
        or not isinstance(topic.get("name"), str)
        or type(topic.get("position")) is not int
        or topic["position"] <= 0
        or type(topic.get("grades_count")) is not int
        or topic["grades_count"] < 0
        or (
            topic.get("description") is not None
            and not isinstance(topic["description"], str)
        )
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные темы"
        )

    return topic


# получение списка тем дисциплины

async def get_topics(
    token: str,
    subject_id: int,
    q: str = ""
):
    params = {
        "subject_id": subject_id
    }

    if q:
        params["q"] = q

    result = await api_request(
        "GET",
        "/journal/topics",
        token=token,
        params=params
    )

    if (
        not isinstance(result, dict)
        or not isinstance(result.get("topics"), list)
        or type(result.get("total")) is not int
        or result["total"] != len(result["topics"])
    ):
        raise HTTPException(
            status_code=502,
            detail="Некорректный список тем дисциплины"
        )

    topics = [
        validate_topic(topic, subject_id)
        for topic in result["topics"]
    ]

    topic_ids = [
        topic["id"]
        for topic in topics
    ]

    if len(topic_ids) != len(set(topic_ids)):
        raise HTTPException(
            status_code=502,
            detail="Список содержит повторяющиеся темы"
        )

    return topics


# получение информации о теме

async def get_topic(
    token: str,
    subject_id: int,
    topic_id: int
):
    result = await api_request(
        "GET",
        f"/journal/topics/{topic_id}",
        token=token
    )

    if (
        isinstance(result, dict)
        and result.get("subject_id") != subject_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Тема не найдена в указанной дисциплине"
        )

    topic = validate_topic(
        result,
        subject_id
    )

    if topic["id"] != topic_id:
        raise HTTPException(
            status_code=502,
            detail="Некорректные данные темы"
        )

    return topic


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


# получение данных темы

def get_topic_data(form):
    return {
        "name": get_text_field(
            form,
            "name"
        ),

        "description": (
            get_text_field(
                form,
                "description"
            ) or None
        )
    }


# формирование страницы тем дисциплины

async def render_topics_page(
    request: Request,
    user: dict,
    subject_id: int,
    q: str = "",
    notice: str | None = None,
    error_message: str | None = None,
    form_error: str | None = None,
    form_data: dict | None = None,
    bulk_error: str | None = None,
    bulk_text: str = "",
    open_create: bool = False,
    open_bulk: bool = False,
    edit_topic_id: int | None = None,
    status_code: int = 200
):
    token = get_token(request)

    q = q.strip()

    subject = None
    topics = []

    subject_error = None
    topics_error = None


    # получение информации о дисциплине

    try:
        subject = await get_subject(
            token,
            subject_id
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        subject_error = get_error_message(error)

        status_code = error.status_code


    # получение списка тем

    if subject is not None:

        try:
            topics = await get_topics(
                token,
                subject_id,
                q=q
            )

        except HTTPException as error:

            redirect = get_authorization_redirect(error)

            if redirect is not None:
                return redirect

            topics_error = get_error_message(error)

            status_code = error.status_code


    # возможность изменения последовательности

    can_reorder = (
        subject is not None
        and not q
        and topics_error is None
        and 1 < len(topics) <= MAX_REORDER_TOPICS
    )


    # информация об учебных данных

    total_grades = sum(
        topic["grades_count"]
        for topic in topics
    )


    # ссылка на список дисциплин

    subjects_url = "/admin/subjects"

    if subject is not None:

        subjects_url += "?" + urlencode({
            "years_id": subject["years_id"]
        })


    # формирование HTML

    return render_page(
        request=request,
        template="admin/topics.html",
        user=user,
        context={
            "subject": subject,

            "subject_id": subject_id,

            "topics": topics,

            "q": q,

            "total": len(topics),

            "total_grades": total_grades,

            "can_reorder": can_reorder,

            "max_bulk_topics": MAX_BULK_TOPICS,

            "max_reorder_topics": MAX_REORDER_TOPICS,

            "subjects_url": subjects_url,

            "refresh_url": topics_page_url(
                subject_id=subject_id,
                q=q
            ),

            "reset_url": topics_page_url(
                subject_id=subject_id
            ),

            "notice": NOTICES.get(notice),

            "subject_error": subject_error,

            "topics_error": topics_error,

            "error_message": error_message,

            "form_error": form_error,

            "bulk_error": bulk_error,

            "bulk_text": bulk_text,

            "open_create": open_create,

            "open_bulk": open_bulk,

            "edit_topic_id": edit_topic_id,

            "form_data": (
                form_data
                if form_data is not None
                else {
                    "name": "",
                    "description": None
                }
            )
        },
        status_code=status_code
    )


# страница тем дисциплины

@router.get("")
async def admin_topics(
    request: Request,

    subject_id: int = Query(
        gt=0,
        le=18446744073709551615
    ),

    q: str = Query(
        default="",
        max_length=255
    ),

    notice: str | None = Query(
        default=None,
        max_length=64
    ),

    user: dict = Depends(require_admin)
):
    return await render_topics_page(
        request=request,
        user=user,
        subject_id=subject_id,
        q=q,
        notice=notice
    )


# создание темы

@router.post("/{subject_id}/create")
async def create_topic(
    request: Request,

    subject_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = get_topic_data(form)

    try:

        # проверка данных формы

        data = TopicData.model_validate(
            form_data
        )


        # создание темы

        await api_request(
            "POST",
            "/journal/topics",
            token=token,
            json={
                "subject_id": subject_id,
                **data.model_dump()
            }
        )

    except ValidationError:

        return await render_topics_page(
            request=request,
            user=user,
            subject_id=subject_id,
            form_error=(
                "Проверьте наименование "
                "и описание темы."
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
                "Не удалось подтвердить создание темы. "
                "Проверьте список перед повторной попыткой."
            )

        else:

            message = get_error_message(error)

        return await render_topics_page(
            request=request,
            user=user,
            subject_id=subject_id,
            form_error=message,
            form_data=form_data,
            open_create=True,
            status_code=error.status_code
        )

    return RedirectResponse(
        topics_page_url(
            subject_id=subject_id,
            notice="created"
        ),
        status_code=303
    )


# массовое создание тем

@router.post("/{subject_id}/bulk")
async def create_bulk_topics(
    request: Request,

    subject_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    bulk_text = get_text_field(
        form,
        "topics_text"
    )

    try:

        # получение наименований тем

        names = [
            line.strip()
            for line in bulk_text.splitlines()
            if line.strip()
        ]


        # проверка количества тем

        if not names:

            raise HTTPException(
                status_code=400,
                detail="Укажите хотя бы одну тему"
            )

        if len(names) > MAX_BULK_TOPICS:

            raise HTTPException(
                status_code=400,
                detail=(
                    f"За одну операцию можно добавить "
                    f"не более {MAX_BULK_TOPICS} тем"
                )
            )


        # подготовка списка тем

        topics = []

        for index, name in enumerate(
            names,
            start=1
        ):

            if len(name) > 255:

                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Наименование темы №{index} "
                        "превышает 255 символов"
                    )
                )

            topics.append({
                "name": name,
                "description": None
            })


        # массовое создание тем

        await api_request(
            "POST",
            "/journal/topics/bulk",
            token=token,
            json={
                "subject_id": subject_id,
                "topics": topics
            }
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        if error.status_code >= 500:

            message = (
                "Не удалось подтвердить добавление тем. "
                "Проверьте список перед повторной попыткой."
            )

        else:

            message = get_error_message(error)

        return await render_topics_page(
            request=request,
            user=user,
            subject_id=subject_id,
            bulk_error=message,
            bulk_text=bulk_text,
            open_bulk=True,
            status_code=error.status_code
        )

    return RedirectResponse(
        topics_page_url(
            subject_id=subject_id,
            notice="bulk_created"
        ),
        status_code=303
    )


# редактирование темы

@router.post("/{subject_id}/{topic_id}/update")
async def update_topic(
    request: Request,

    subject_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    topic_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    form_data = get_topic_data(form)

    topic = None

    try:

        # получение текущих данных темы

        topic = await get_topic(
            token,
            subject_id,
            topic_id
        )


        # проверка данных формы

        data = TopicData.model_validate(
            form_data
        )

        changes = {}


        # изменение наименования

        if data.name != topic["name"]:
            changes["name"] = data.name


        # изменение описания

        if data.description != topic["description"]:
            changes["description"] = data.description


        # проверка наличия изменений

        if not changes:

            return RedirectResponse(
                topics_page_url(
                    subject_id=subject_id,
                    notice="unchanged"
                ),
                status_code=303
            )


        # обновление темы

        await api_request(
            "PATCH",
            f"/journal/topics/{topic_id}",
            token=token,
            json=changes
        )

    except ValidationError:

        return await render_topics_page(
            request=request,
            user=user,
            subject_id=subject_id,
            form_error=(
                "Проверьте наименование "
                "и описание темы."
            ),
            form_data=form_data,
            edit_topic_id=topic_id,
            status_code=422
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        if topic is None or error.status_code == 404:

            return await render_topics_page(
                request=request,
                user=user,
                subject_id=subject_id,
                error_message=get_error_message(error),
                status_code=error.status_code
            )

        return await render_topics_page(
            request=request,
            user=user,
            subject_id=subject_id,
            form_error=get_error_message(error),
            form_data=form_data,
            edit_topic_id=topic_id,
            status_code=error.status_code
        )

    return RedirectResponse(
        topics_page_url(
            subject_id=subject_id,
            notice="updated"
        ),
        status_code=303
    )


# изменение последовательности тем

@router.post("/{subject_id}/{topic_id}/move")
async def move_topic(
    request: Request,

    subject_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    topic_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    user: dict = Depends(require_admin)
):
    form = await get_form_data(request)

    token = get_token(request)

    direction = get_text_field(
        form,
        "direction"
    )

    try:

        # проверка направления перемещения

        if direction not in ("up", "down"):

            raise HTTPException(
                status_code=400,
                detail="Некорректное направление перемещения"
            )


        # получение полного списка тем

        topics = await get_topics(
            token,
            subject_id
        )

        if len(topics) > MAX_REORDER_TOPICS:

            raise HTTPException(
                status_code=400,
                detail=(
                    "Превышено допустимое количество "
                    "тем для изменения последовательности"
                )
            )


        # формирование списка идентификаторов

        topic_ids = [
            topic["id"]
            for topic in topics
        ]


        # получение текущей позиции темы

        if topic_id not in topic_ids:

            raise HTTPException(
                status_code=404,
                detail="Тема не найдена"
            )

        current_index = topic_ids.index(
            topic_id
        )


        # определение новой позиции

        new_index = (
            current_index - 1
            if direction == "up"
            else current_index + 1
        )


        # проверка границ списка

        if not 0 <= new_index < len(topic_ids):

            return RedirectResponse(
                topics_page_url(
                    subject_id=subject_id
                ),
                status_code=303
            )


        # изменение последовательности

        topic_ids[current_index], topic_ids[new_index] = (
            topic_ids[new_index],
            topic_ids[current_index]
        )


        # сохранение нового порядка

        await api_request(
            "PATCH",
            "/journal/topics/reorder",
            token=token,
            json={
                "subject_id": subject_id,
                "topic_ids": topic_ids
            }
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_topics_page(
            request=request,
            user=user,
            subject_id=subject_id,
            error_message=get_error_message(error),
            status_code=error.status_code
        )

    return RedirectResponse(
        topics_page_url(
            subject_id=subject_id,
            notice="reordered"
        ),
        status_code=303
    )


# удаление темы

@router.post("/{subject_id}/{topic_id}/delete")
async def delete_topic(
    request: Request,

    subject_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    topic_id: int = Path(
        gt=0,
        le=18446744073709551615
    ),

    user: dict = Depends(require_admin)
):
    await get_form_data(request)

    token = get_token(request)

    try:

        # получение информации о теме

        topic = await get_topic(
            token,
            subject_id,
            topic_id
        )


        # проверка наличия оценок

        if topic["grades_count"] > 0:

            raise HTTPException(
                status_code=409,
                detail=(
                    "Невозможно удалить тему, "
                    "по которой уже выставлены оценки."
                )
            )


        # удаление темы

        await api_request(
            "DELETE",
            f"/journal/topics/{topic_id}",
            token=token
        )

    except HTTPException as error:

        redirect = get_authorization_redirect(error)

        if redirect is not None:
            return redirect

        return await render_topics_page(
            request=request,
            user=user,
            subject_id=subject_id,
            error_message=get_error_message(error),
            status_code=error.status_code
        )

    return RedirectResponse(
        topics_page_url(
            subject_id=subject_id,
            notice="deleted"
        ),
        status_code=303
    )