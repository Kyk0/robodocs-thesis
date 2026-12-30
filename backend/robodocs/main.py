"""The FastAPI app: routers, error handlers, middleware and the start-up that builds the engine."""

from collections.abc import Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles
from starlette.responses import FileResponse

from robodocs import logs as obs
from robodocs.config import Settings, get_settings, use_settings
from robodocs.server.ask import router as ask
from robodocs.server.ask.engine import AnswerEngine
from robodocs.server.auth import router as auth
from robodocs.server.chats import router as chats
from robodocs.server.common import schemas as common
from robodocs.server.common.errors import HANDLERS, ApiError
from robodocs.server.common.middleware import HardeningMiddleware
from robodocs.server.common.state import AccountStore, AppState, ModelServerCheck
from robodocs.server.results import router as results
from robodocs.server.site import router as site
from robodocs.server.site.service import IndexView
from robodocs.server.users import router as users
from robodocs.storage.sql import migrate

TITLE = "RoboDocs API"
VERSION = "1.0.0"
DESCRIPTION = """\
Web API of RoboDocs. Request and reply models are in the `schemas.py` of each `robodocs/server/` part.
"""

ERRORS = {
    "4XX": {"model": common.ErrorResponse, "description": "Client error"},
    "5XX": {"model": common.ErrorResponse, "description": "Server error"},
}

SITE_PATHS = ("api", "assets", "health", "metrics")

ROUTERS = (
    site.system,
    ask.router,
    ask.pages_router,
    site.router,
    results.router,
    auth.router,
    chats.router,
    users.router,
)


def operation_id(route: APIRoute) -> str:
    return route.name


def json_errors(schema: dict) -> dict:
    for operation in (op for path in schema["paths"].values() for op in path.values()):
        for status, reply in operation["responses"].items():
            content = reply.get("content")
            if status in ERRORS and content:
                reply["content"] = {"application/json": next(iter(content.values()))}
            for media in (content or {}).values():
                if "$ref" in media.get("schema", {}):
                    media["schema"] = {"$ref": media["schema"]["$ref"]}
    return schema


def create_app(
    settings: Settings | None = None,
    engine_factory: Callable[[], AnswerEngine] | None = None,
    accounts: AccountStore | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    use_settings(settings)

    metrics = obs.Metrics()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = (engine_factory or _build_engine)()
        store = None
        if settings.auth.auth_mode == "accounts":
            store = accounts or AccountStore(settings)
            with store.engine.connect() as connection:
                migrate.upgrade(connection)
        state = AppState(
            settings=settings,
            engine=engine,
            accounts=store,
            model_server=ModelServerCheck(
                settings.llm.url, settings.llm.api_key.get_secret_value()
            ),
            metrics=metrics,
        )
        app.state.app = state
        app.state.view = IndexView(engine, settings)
        obs.log(
            "server_start",
            settings_from_environment=settings.overridden(),
            auth_mode=settings.auth.auth_mode,
            chunks=len(app.state.view.chunks),
        )
        try:
            yield
        finally:
            engine.close()
            if store is not None:
                store.close()

    app = FastAPI(
        title=TITLE,
        version=VERSION,
        description=DESCRIPTION,
        generate_unique_id_function=operation_id,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    for router in ROUTERS:
        app.include_router(router, responses=ERRORS)
    for error, handler in HANDLERS.items():
        app.add_exception_handler(error, handler)
    _mount_site(app, settings)
    if settings.server.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.server.cors_origins),
            allow_methods=["GET", "POST", "PATCH", "DELETE"],
            allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
            max_age=600,
        )
    app.add_middleware(HardeningMiddleware, settings=settings, metrics=metrics)
    default_openapi = app.openapi

    def openapi() -> dict:
        if app.openapi_schema is None:
            app.openapi_schema = json_errors(default_openapi())
        return app.openapi_schema

    app.openapi = openapi
    return app


def _build_engine() -> AnswerEngine:
    from robodocs.rag.build import build_pipeline

    return build_pipeline()


def _mount_site(app: FastAPI, settings: Settings) -> None:
    site = settings.paths.root / "frontend" / "dist"
    if (site / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=site / "assets"), name="assets")
    index = site / "index.html"

    @app.get("/", include_in_schema=False)
    def site_index():
        return _page(index)

    @app.get("/{page:path}", include_in_schema=False)
    def site_page(page: str):
        if page.split("/", 1)[0] in SITE_PATHS or "." in page.rsplit("/", 1)[-1]:
            raise ApiError(404, "Not Found")
        return _page(index)


def _page(index):
    if not index.is_file():
        raise ApiError(404, "the site is not built (frontend/dist)")
    return FileResponse(index, media_type="text/html; charset=utf-8")
