"""
AlphaMate Backend Application
AlphaMate 后端应用入口
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import optimizer
from .websockets import optimizer_ws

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
    yield
    # 关闭时
    logger.info("AlphaMate backend shutting down...")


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
app.include_router(optimizer.router)
app.include_router(optimizer_ws.router)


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
