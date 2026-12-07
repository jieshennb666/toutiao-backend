import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from routers import news, users, favorite, history
from utils.exception_handers import register_exception_handlers

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

# CORS 白名单：默认 "*" 方便本地调试；生产用 ALLOW_ORIGINS 环境变量写死域名
ALLOW_ORIGINS = [o.strip() for o in os.getenv("ALLOW_ORIGINS", "*").split(",") if o.strip()]

# docs_url=None: 关闭默认 /docs(依赖 jsdelivr CDN, 国内打不开), 改用本地静态资源
app = FastAPI(title="头条项目 API", docs_url=None, redoc_url=None)

register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOW_ORIGINS,
    # 通配 "*" 与 allow_credentials=True 同时开启会被浏览器按 CORS 规范拒绝，
    # 所以通配时自动关掉凭证
    allow_credentials="*" not in ALLOW_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

app.include_router(news.router)
app.include_router(users.router)
app.include_router(favorite.router)
app.include_router(history.router)

@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui():
    return FileResponse(STATIC_DIR / "swagger-ui" / "index.html")


@app.get("/")
async def root():
    return {"message": "正常"}
