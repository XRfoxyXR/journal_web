import httpx

API_BASE_URL = "https://api.xrfoxyxr.ru"


async def api_request(
    method: str,
    path: str,
    token: str | None = None,
    json: dict | None = None,
    params: dict | None = None,
    headers: dict | None = None
):
    headers = dict(headers or {})

    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.request(
                method=method,
                url=f"{API_BASE_URL}{path}",
                headers=headers,
                json=json,
                params=params
            )

    except httpx.RequestError:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=502,
            detail="Не удалось связаться с Journal API"
        )

    try:
        data = response.json()
    except ValueError:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=502,
            detail="Некорректный ответ Journal API"
        )

    if response.is_error:
        from fastapi import HTTPException

        detail = data.get(
            "detail",
            "Ошибка Journal API"
        ) if isinstance(data, dict) else "Ошибка Journal API"

        error_headers = {}

        for header in (
            "Retry-After",
            "WWW-Authenticate"
        ):
            if header in response.headers:
                error_headers[header] = response.headers[header]

        raise HTTPException(
            status_code=response.status_code,
            detail=detail,
            headers=error_headers
        )

    return data