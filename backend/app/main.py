import asyncio
import mimetypes
from contextlib import asynccontextmanager

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .config import ROOT, settings
from . import scheduler
from .routers import auth, data, diag, inbox, news, notify, pulse, semesters, update


@asynccontextmanager
async def lifespan(_: FastAPI):
    # при каждом старте накатываем миграции базы
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "alembic"))
    command.upgrade(cfg, "head")
    task = asyncio.create_task(scheduler.run()) if settings.scheduler else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="БРС", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(auth.admin)
app.include_router(data.router)
app.include_router(notify.router)
app.include_router(diag.router)
app.include_router(news.router)
app.include_router(update.router)
app.include_router(pulse.router)
app.include_router(inbox.router)
app.include_router(semesters.router)

mimetypes.add_type("application/manifest+json", ".webmanifest")  # иначе Chrome может не принять манифест

# собранный фронтенд (npm run build в папке frontend кладёт его сюда)
if settings.static_dir.exists():
    app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="static")
