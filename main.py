"""FastAPI приложение для поиска организаций ЕГРЮЛ."""

from fastapi import FastAPI

from app.api.endpoints import router as api_router
from app.config import APP_TITLE, APP_VERSION, DOCS_URL, OPENAPI_URL

app = FastAPI(
    title=APP_TITLE,
    version=APP_VERSION,
    docs_url=DOCS_URL,
    openapi_url=OPENAPI_URL,
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/", tags=["root"])
def root():
    """Корневой endpoint — редирект на документацию."""
    return {
        "service": APP_TITLE,
        "version": APP_VERSION,
        "docs": "/docs",
        "endpoints": {
            "health": "/api/v1/health",
            "search": "/api/v1/search",
            "search_by_inn": "/api/v1/search/by-inn",
            "search_by_name": "/api/v1/search/by-name",
            "cache": "/api/v1/cache/{query_value}",
        },
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
