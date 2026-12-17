from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db
from app.routers import admin, public


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # 启动时确保 SQLite/PostgreSQL 表已创建（幂等）
    init_db()
    yield


app = FastAPI(
    title="DeltaBrief API",
    description="《三角洲行动》结构化更新公告与影响预测平台（v0.1）",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(public.router)
app.include_router(admin.router)
