import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from src.config import settings
from src.database import engine
from src.docs import render_swagger_ui
from src.routers import admin, auth, events, tickets, users
from src.services.confirmation_service import run_publisher


@asynccontextmanager
async def lifespan(app: FastAPI):
    publisher = asyncio.create_task(run_publisher())
    yield
    publisher.cancel()
    with suppress(asyncio.CancelledError):
        await publisher
    await engine.dispose()


app = FastAPI(title="EventScale API", lifespan=lifespan, docs_url=None, redoc_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/auth", tags=["Autenticación"])
app.include_router(users.router, prefix="/users", tags=["Usuarios"])
app.include_router(events.router, prefix="/events", tags=["Eventos"])
app.include_router(tickets.router, prefix="/tickets", tags=["Tickets"])
app.include_router(admin.router, prefix="/admin", tags=["Administración"])


@app.get("/", include_in_schema=False)
def root():
    return {"message": "EventScale API is running"}


@app.get("/docs", include_in_schema=False)
def docs() -> HTMLResponse:
    return render_swagger_ui(app)
