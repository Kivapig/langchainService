from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import config
from app.logger import logger
from app.routers import hello, chat
from app.agent import init_agent

STATIC_DIR = Path(__file__).parent.parent / "static"

app_cfg = config.get("app", {})
cors_cfg = config.get("cors", {})

# ── 创建 FastAPI 实例 ─────────────────────────────────────────
app = FastAPI(
    title=app_cfg.get("title", "LangChain Service"),
    description=app_cfg.get("description", ""),
    version=app_cfg.get("version", "1.0.0"),
    docs_url=app_cfg.get("docs_url", "/docs"),
    redoc_url=app_cfg.get("redoc_url", "/redoc"),
)

# ── CORS 中间件 ───────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_cfg.get("allow_origins", ["*"]),
    allow_credentials=True,
    allow_methods=cors_cfg.get("allow_methods", ["*"]),
    allow_headers=cors_cfg.get("allow_headers", ["*"]),
)

# ── 注册路由 ──────────────────────────────────────────────────
app.include_router(hello.router)
app.include_router(chat.router)

# ── 静态文件 & 前端页面 ───────────────────────────────────────
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# ── 生命周期事件 ──────────────────────────────────────────────
@app.on_event("startup")
async def on_startup():
    server_cfg = config.get("server", {})
    logger.info(
        "服务启动 → http://%s:%s | docs: %s",
        server_cfg.get("host", "0.0.0.0"),
        server_cfg.get("port", 8000),
        app_cfg.get("docs_url", "/docs"),
    )
    # 预初始化 Agent（加载 skill + 连接 LLM）
    try:
        init_agent()
    except Exception as exc:
        logger.error("Agent 初始化失败（服务仍可运行）：%s", exc)


@app.on_event("shutdown")
async def on_shutdown():
    logger.info("服务已关闭")


# ── 根路径 → 返回前端页面 ─────────────────────────────────────
@app.get("/", tags=["Root"])
async def root():
    return FileResponse(STATIC_DIR / "index.html")
