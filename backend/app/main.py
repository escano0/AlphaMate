"""
AlphaMate Backend Application
AlphaMate 后端应用入口
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import auth, decisions, news, optimizer, portfolio, quotes, trades, watchlist
from .core.config import settings
from .core.database import get_session_factory, init_db
from .services.cache import get_cache_manager
from .services.event_bus import get_event_bus
from .websockets import optimizer_ws, realtime
from .websockets.realtime import setup_event_bus_integration, teardown_event_bus_integration

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    logger.info("AlphaMate backend starting...")

    # 初始化数据库（包括缓存表）
    await init_db()
    logger.info("Database initialized")

    # 初始化缓存管理器
    cache_manager = get_cache_manager()
    await cache_manager.initialize(
        redis_url=settings.redis_url,
        db_session_factory=get_session_factory(),
    )
    logger.info("CacheManager initialized")

    # 启动事件总线
    event_bus = get_event_bus()
    await event_bus.start()
    logger.info("EventBus started")

    # 设置 WebSocket 与事件总线的集成
    setup_event_bus_integration()
    logger.info("Realtime WebSocket integrated with EventBus")

    yield

    # 关闭时
    logger.info("AlphaMate backend shutting down...")

    # 清理事件总线集成
    teardown_event_bus_integration()

    # 停止事件总线
    await event_bus.stop()
    logger.info("EventBus stopped")

    # 关闭缓存管理器
    await cache_manager.close()
    logger.info("CacheManager closed")


# 创建 FastAPI 应用
app = FastAPI(
    title="AlphaMate",
    description="AI Trading Assistant for China A-shares",
    version="0.1.0",
    lifespan=lifespan,
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应配置具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth.router)
app.include_router(optimizer.router)
app.include_router(optimizer_ws.router)
app.include_router(realtime.router)
app.include_router(portfolio.router)
app.include_router(trades.router)
app.include_router(decisions.router)
app.include_router(quotes.router)
app.include_router(news.router)
app.include_router(watchlist.router)


@app.get("/")
async def root():
    """根路径"""
    return {
        "name": "AlphaMate",
        "version": "0.1.0",
        "description": "AI Trading Assistant for China A-shares",
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
