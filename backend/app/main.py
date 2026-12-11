from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import admin, dashboard, execution, health, market_data, observer, operations, readiness, signal
from app.db import models  # noqa: F401
from app.db.session import Base, engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="FTMO Local ML Auto Trader", version="2.0.0", lifespan=lifespan)
app.include_router(health.router)
app.include_router(signal.router)
app.include_router(execution.router)
app.include_router(dashboard.router)
app.include_router(market_data.router)
app.include_router(admin.router)
app.include_router(readiness.router)
app.include_router(observer.router)
app.include_router(operations.router)
