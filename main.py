from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi import FastAPI, Request, HTTPException

from services.security import (set_security_headers, disable_cache)

from routers.users import get_current_user, router as users_router
from routers.auth import (router as auth_router, render_login_page)
from routers.statistics import (router as statistics_router, get_dashboard_context)
from routers.admin import router as admin_router
from routers.specializations import router as specializations_router
from routers.groups import router as groups_router
from routers.students import router as students_router
from routers.years import router as years_router
from routers.subjects import router as subjects_router
from routers.topics import router as topics_router
from routers.journals import router as journals_router
from routers.access import router as access_router
from routers.user_journals import router as user_journals_router
from routers.attendance import router as attendance_router
from routers.grades import router as grades_router


app = FastAPI(
    docs_url=None,
    redoc_url=None,
    openapi_url=None
)


# заголовки безопасности
@app.middleware("http")
async def security_middleware(request: Request, call_next):
    response = await call_next(request)

    set_security_headers(response)

    if not request.url.path.startswith(
        ("/css/", "/js/", "/file/")
    ):
        disable_cache(response)

    return response


# маршруты
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(statistics_router)
app.include_router(admin_router)
app.include_router(specializations_router)
app.include_router(groups_router)
app.include_router(students_router)
app.include_router(years_router)
app.include_router(subjects_router)
app.include_router(topics_router)
app.include_router(journals_router)
app.include_router(access_router)
app.include_router(user_journals_router)
app.include_router(attendance_router)
app.include_router(grades_router)

# подключение статических файлов: CSS, JavaScript и Files
app.mount("/css", StaticFiles(directory="css"), name="css")
app.mount("/js", StaticFiles(directory="js"), name="js")
app.mount("/file", StaticFiles(directory="file"), name="file")


# подключение каталогов с HTML страницами
templates = Jinja2Templates(directory="html")


# проверка роли администратора
def is_admin(user):
    if not user:
        return False

    return "admin" in user.get("roles", [])


# главная страница
@app.get("/")
async def index(
    request: Request,
    years_id: str = ""
):
    user = await get_current_user(request)

    if not user:
        return RedirectResponse("/login")

    try:
        dashboard = await get_dashboard_context(
            request,
            years_id=years_id
        )

    except HTTPException as error:
        if error.status_code == 401:
            return RedirectResponse(
                "/login",
                status_code=303
            )

        raise

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "user": user,
            "is_admin": is_admin(user),
            **dashboard
        }
    )


# профиль
@app.get("/profile")
async def profile(request: Request):
    user = await get_current_user(request)

    if not user:
        return RedirectResponse("/login")

    return templates.TemplateResponse(
        request=request,
        name="profile.html",
        context={
            "user": user,
            "is_admin": is_admin(user)
        }
    )


# админ панель
@app.get("/admin")
async def admin(request: Request):
    user = await get_current_user(request)

    if not user:
        return RedirectResponse("/login")

    if not is_admin(user):
        return RedirectResponse("/")

    return templates.TemplateResponse(
        request=request,
        name="admin/admin.html",
        context={
            "user": user,
            "is_admin": True
        }
    )


# логин
@app.get("/login")
async def login(request: Request):
    user = await get_current_user(request)

    if user:
        return RedirectResponse("/")

    return render_login_page(request)


# обработка HTTP-ошибок
@app.exception_handler(StarletteHTTPException)
async def error404(request: Request, exc: StarletteHTTPException):

    accept = request.headers.get("Accept", "")

    # обработка перенаправлений
    if exc.status_code in (301, 302, 303, 307, 308):
        location = (exc.headers or {}).get("Location")

        if location:
            return RedirectResponse(
                url=location,
                status_code=exc.status_code,
                headers=exc.headers
            )

    # отображение страницы 404
    if (
        exc.status_code == 404
        and request.method in ("GET", "HEAD")
        and "text/html" in accept
        and "application/json" not in accept
        and not request.url.path.startswith(
            (
                "/css/",
                "/js/",
                "/file/",
                "/auth/",
                "/users/",
                "/statistics/"
            )
        )
    ):
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            context={},
            status_code=404,
            headers=exc.headers
        )

    # возврат JSON для программных запросов
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=exc.headers
    )