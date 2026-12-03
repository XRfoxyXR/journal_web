import math
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request, Query

from services.api import api_request
from routers.users import get_token


router = APIRouter(
    prefix="/statistics",
    tags=["Статистика"]
)


# получение общей статистики главной страницы
@router.get("/dashboard")
async def get_dashboard(
    request: Request,
    years_id: int | None = Query(default=None, gt=0),
    group_id: int | None = Query(default=None, gt=0),
    is_active: bool | None = None,
    only_my_assessments: bool = False
):
    params = {
        "years_id": years_id,
        "group_id": group_id,
        "is_active": is_active,
        "only_my_assessments": only_my_assessments
    }

    return await api_request(
        "GET", "/journal/statistics/dashboard",
        token=get_token(request),
        params={key: value for key, value in params.items() if value is not None}
    )


# получение статистики учебных журналов
@router.get("/journals")
async def get_journals_statistics(
    request: Request,
    years_id: int | None = Query(default=None, gt=0),
    group_id: int | None = Query(default=None, gt=0),
    is_active: bool | None = None
):
    params = {
        "years_id": years_id,
        "group_id": group_id,
        "is_active": is_active
    }

    return await api_request(
        "GET", "/journal/statistics/journals",
        token=get_token(request),
        params={key: value for key, value in params.items() if value is not None}
    )


# форматирование значений для Jinja2

def valid_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def format_number(value):
    if not valid_number(value):
        return "—"

    if isinstance(value, int):
        return f"{value:,}".replace(",", "\u00a0")

    return f"{value:,.2f}".rstrip("0").rstrip(".").replace(",", "\u00a0").replace(".", ",")


def format_percent(value):
    return f"{format_number(value)}%" if valid_number(value) else "—"


def progress_value(value):
    return min(100, max(0, value)) if valid_number(value) else 0


# получение данных для серверного рендеринга главной страницы
async def get_dashboard_context(request: Request, years_id: str = ""):
    context = {
        "years": [],
        "selected_year": years_id,
        "journals": {},
        "assessments": {},
        "can_view_assessments": False,
        "dashboard_error": None,
        "updated_at": None,
        "format_number": format_number,
        "format_percent": format_percent,
        "progress_value": progress_value
    }

    try:
        data = await get_journals_statistics(
            request, years_id=None, group_id=None, is_active=None
        )

        if not isinstance(data, dict) or not isinstance(data.get("journals"), list):
            raise HTTPException(502, "Некорректный список учебных журналов")

        years = {}
        for journal in data["journals"]:
            if not isinstance(journal, dict):
                continue
            year_id = journal.get("years_id")
            name = journal.get("year_name")
            if type(year_id) is int and year_id > 0 and isinstance(name, str):
                years[str(year_id)] = name

        context["years"] = sorted(years.items(), key=lambda item: item[1], reverse=True)

        if years_id and years_id not in years:
            context["selected_year"] = ""
            context["dashboard_error"] = "Выбранный учебный год недоступен. Выберите другой год или обновите страницу."
            return context

        data = await get_dashboard(
            request,
            years_id=int(years_id) if years_id else None,
            group_id=None,
            is_active=None,
            only_my_assessments=False
        )

        if not isinstance(data, dict) or not isinstance(data.get("journals"), dict):
            raise HTTPException(502, "Некорректный ответ статистики")

        context["journals"] = data["journals"]

        permissions = data.get("permissions")
        assessments = data.get("assessments")

        if (
            isinstance(permissions, dict)
            and permissions.get("can_view_assessment_statistics") is True
            and isinstance(assessments, dict)
        ):
            context["assessments"] = assessments
            context["can_view_assessments"] = True

        context["updated_at"] = datetime.now(timezone.utc).isoformat()

    except HTTPException as error:
        if error.status_code == 401:
            raise

        context["dashboard_error"] = (
            "Не удалось загрузить статистику. Попробуйте обновить данные."
        )

    return context
