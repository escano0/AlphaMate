# AlphaMate Phase 1: 核心闭环实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 实现数据→决策→交易→展示的完整闭环（模拟盘）

**Architecture:**
- 后端：FastAPI + SQLite + Redis + AkShare + DeepSeek-R1
- 前端：Next.js 14 + TypeScript + Zustand + Recharts
- 单Agent决策流程，后续Phase 1.5升级为Bull/Bear辩论机制

**Tech Stack:** Python 3.11+, FastAPI, SQLite, Redis, AkShare, Next.js 14, TypeScript, Zustand, Recharts, WebSocket

---

## 任务概览

| 步骤 | 任务 | 预计文件数 |
|------|------|-----------|
| 1 | 项目基础设施 | 8 |
| 2 | 数据层 - 数据模型与仓库 | 6 |
| 3 | 数据层 - AkShare集成 | 4 |
| 4 | 交易引擎 - 模拟交易 | 5 |
| 5 | 工作记忆 - Redis | 3 |
| 6 | 单Agent决策 | 5 |
| 7 | API层 | 4 |
| 8 | WebSocket实时推送 | 2 |
| 9 | 前端基础设施 | 10 |
| 10 | 前端 - 持仓与盈亏模块 | 4 |
| 11 | 前端 - AI决策模块 | 3 |
| 12 | 前端 - 实时行情模块 | 3 |
| 13 | 前端 - 交易记录模块 | 2 |
| 14 | 前端 - 新闻列表模块 | 2 |
| 15 | 前端 - 风控状态模块 | 2 |
| 16 | 集成测试与验收 | 3 |

---

## Task 1: 项目基础设施

**Files:**
- Create: `backend/tests/__init__.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/app/core/__init__.py`
- Create: `backend/app/core/config.py`
- Create: `backend/app/core/database.py`
- Create: `backend/app/models/__init__.py`
- Modify: `backend/pyproject.toml`
- Create: `data/.gitkeep`

### Step 1: 创建测试目录结构

```bash
mkdir -p /Users/uc/Documents/AlphaMate/backend/tests
mkdir -p /Users/uc/Documents/AlphaMate/backend/app/core
mkdir -p /Users/uc/Documents/AlphaMate/backend/app/models
mkdir -p /Users/uc/Documents/AlphaMate/data
```

### Step 2: 创建 tests/__init__.py

```python
# backend/tests/__init__.py
"""AlphaMate Backend Tests"""
```

### Step 3: 创建 tests/conftest.py

```python
# backend/tests/conftest.py
"""Pytest fixtures for AlphaMate tests"""

import asyncio
import os
import tempfile
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

# 设置测试环境
os.environ["ALPHAMATE_ENV"] = "test"


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create event loop for async tests"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
def temp_db_path() -> Generator[str, None, None]:
    """Create temporary database file"""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        yield f.name
    os.unlink(f.name)


@pytest_asyncio.fixture
async def db_session(temp_db_path: str) -> AsyncGenerator[AsyncSession, None]:
    """Create async database session for tests"""
    from app.core.database import Base

    engine = create_async_engine(
        f"sqlite+aiosqlite:///{temp_db_path}",
        echo=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    async with async_session() as session:
        yield session

    await engine.dispose()
```

### Step 4: 创建 core/__init__.py

```python
# backend/app/core/__init__.py
"""Core module - configuration and database"""

from .config import settings
from .database import Base, get_db

__all__ = ["settings", "Base", "get_db"]
```

### Step 5: 创建 core/config.py

```python
# backend/app/core/config.py
"""Application configuration"""

import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings"""

    # Environment
    env: str = Field(default="development", alias="ALPHAMATE_ENV")

    # Paths
    base_dir: Path = Path(__file__).resolve().parent.parent.parent.parent
    data_dir: Path = Field(default=None)
    config_dir: Path = Field(default=None)

    # Database
    database_url: str = Field(default=None, alias="DATABASE_URL")

    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    # DeepSeek API
    deepseek_api_key: str = Field(default="", alias="DEEPSEEK_API_KEY")
    deepseek_base_url: str = Field(
        default="https://api.deepseek.com/v1", alias="DEEPSEEK_BASE_URL"
    )

    # Trading settings
    initial_capital: float = Field(default=100000.0)
    trading_mode: str = Field(default="manual")  # auto | manual

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

    def model_post_init(self, __context) -> None:
        """Initialize computed fields"""
        if self.data_dir is None:
            self.data_dir = self.base_dir / "data"
        if self.config_dir is None:
            self.config_dir = self.base_dir / "config"
        if self.database_url is None:
            self.database_url = f"sqlite+aiosqlite:///{self.data_dir}/alphamate.db"

        # Ensure directories exist
        self.data_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


settings = get_settings()
```

### Step 6: 创建 core/database.py

```python
# backend/app/core/database.py
"""Database configuration and session management"""

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    """Base class for all models"""

    pass


# Create async engine
engine = create_async_engine(
    settings.database_url,
    echo=settings.env == "development",
    future=True,
)

# Create async session factory
async_session_factory = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for getting async database session"""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db() -> None:
    """Initialize database tables"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    """Close database connections"""
    await engine.dispose()
```

### Step 7: 创建 models/__init__.py

```python
# backend/app/models/__init__.py
"""SQLAlchemy models"""

# Models will be imported here as they are created
```

### Step 8: 更新 pyproject.toml 添加新依赖

```toml
[project]
name = "alphamate-backend"
version = "0.1.0"
description = "AlphaMate - AI Trading Assistant for China A-shares"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.109.0",
    "uvicorn>=0.27.0",
    "pydantic>=2.5.0",
    "pydantic-settings>=2.1.0",
    "redis>=5.0.0",
    "pyyaml>=6.0.0",
    "python-multipart>=0.0.6",
    "websockets>=12.0",
    "httpx>=0.26.0",
    "akshare>=1.12.0",
    "langgraph>=0.0.30",
    "openai>=1.10.0",
    "sqlalchemy>=2.0.0",
    "aiosqlite>=0.19.0",
    "pandas>=2.0.0",
    "numpy>=1.24.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.23.0",
    "pytest-cov>=4.1.0",
    "ruff>=0.2.0",
    "mypy>=1.8.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "W"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

### Step 9: 创建 data/.gitkeep

```bash
touch /Users/uc/Documents/AlphaMate/data/.gitkeep
```

### Step 10: 运行测试验证设置

Run: `cd /Users/uc/Documents/AlphaMate/backend && python -c "from app.core.config import settings; print(settings.database_url)"`
Expected: `sqlite+aiosqlite:///...data/alphamate.db`

### Step 11: Commit

```bash
git add backend/tests/ backend/app/core/ backend/app/models/ data/ backend/pyproject.toml
git commit -m "feat: add project infrastructure - config, database, tests setup"
```

---

## Task 2: 数据层 - 数据模型与仓库

**Files:**
- Create: `backend/app/models/market.py`
- Create: `backend/app/models/position.py`
- Create: `backend/app/models/trade.py`
- Create: `backend/app/models/decision.py`
- Create: `backend/app/repositories/__init__.py`
- Create: `backend/app/repositories/base.py`
- Create: `backend/tests/test_models.py`
- Modify: `backend/app/models/__init__.py`

### Step 1: 创建测试文件 test_models.py

```python
# backend/tests/test_models.py
"""Tests for database models"""

import pytest
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.market import Market
from app.models.position import Position
from app.models.trade import Trade, TradeDirection, TradeStatus
from app.models.decision import Decision, DecisionAction, RiskDecision


@pytest.mark.asyncio
async def test_create_market(db_session: AsyncSession):
    """Test creating a market record"""
    market = Market(
        id="CN_SH",
        name="A股-上海",
        currency="CNY",
        settlement="T+1",
        has_price_limit=True,
        price_limit_pct=0.10,
        min_lot_size=100,
    )
    db_session.add(market)
    await db_session.commit()

    result = await db_session.execute(select(Market).where(Market.id == "CN_SH"))
    saved_market = result.scalar_one()

    assert saved_market.name == "A股-上海"
    assert saved_market.settlement == "T+1"
    assert saved_market.has_price_limit is True


@pytest.mark.asyncio
async def test_create_position(db_session: AsyncSession):
    """Test creating a position record"""
    # First create market
    market = Market(id="CN_SH", name="A股-上海", currency="CNY", settlement="T+1")
    db_session.add(market)
    await db_session.commit()

    position = Position(
        market_id="CN_SH",
        ticker="600519",
        name="贵州茅台",
        quantity=100,
        available_quantity=100,
        cost_price=1750.00,
        current_price=1800.00,
    )
    db_session.add(position)
    await db_session.commit()

    result = await db_session.execute(
        select(Position).where(Position.ticker == "600519")
    )
    saved_position = result.scalar_one()

    assert saved_position.name == "贵州茅台"
    assert saved_position.profit_loss == pytest.approx(5000.0, rel=0.01)
    assert saved_position.profit_loss_pct == pytest.approx(0.0286, rel=0.01)


@pytest.mark.asyncio
async def test_create_trade(db_session: AsyncSession):
    """Test creating a trade record"""
    market = Market(id="CN_SH", name="A股-上海", currency="CNY", settlement="T+1")
    db_session.add(market)
    await db_session.commit()

    trade = Trade(
        market_id="CN_SH",
        ticker="600519",
        direction=TradeDirection.BUY,
        quantity=100,
        price=1750.00,
        status=TradeStatus.FILLED,
    )
    db_session.add(trade)
    await db_session.commit()

    result = await db_session.execute(select(Trade).where(Trade.ticker == "600519"))
    saved_trade = result.scalar_one()

    assert saved_trade.direction == TradeDirection.BUY
    assert saved_trade.amount == 175000.0


@pytest.mark.asyncio
async def test_create_decision(db_session: AsyncSession):
    """Test creating a decision record"""
    market = Market(id="CN_SH", name="A股-上海", currency="CNY", settlement="T+1")
    db_session.add(market)
    await db_session.commit()

    decision = Decision(
        market_id="CN_SH",
        ticker="600519",
        action=DecisionAction.BUY,
        confidence=0.85,
        reasoning={"steps": ["step1", "step2"]},
        risk_decision=RiskDecision.APPROVED,
    )
    db_session.add(decision)
    await db_session.commit()

    result = await db_session.execute(
        select(Decision).where(Decision.ticker == "600519")
    )
    saved_decision = result.scalar_one()

    assert saved_decision.action == DecisionAction.BUY
    assert saved_decision.confidence == 0.85
    assert saved_decision.risk_decision == RiskDecision.APPROVED
```

### Step 2: 运行测试确认失败

Run: `cd /Users/uc/Documents/AlphaMate/backend && python -m pytest tests/test_models.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'app.models.market'"

### Step 3: 创建 models/market.py

```python
# backend/app/models/market.py
"""Market model - 市场配置"""

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, Float, Integer, String, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Market(Base):
    """市场配置表"""

    __tablename__ = "markets"

    id: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="CNY")
    settlement: Mapped[str] = mapped_column(String(10), nullable=False, default="T+1")
    has_price_limit: Mapped[bool] = mapped_column(Boolean, default=True)
    price_limit_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    trading_hours: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    min_lot_size: Mapped[int] = mapped_column(Integer, default=100)
    stamp_duty_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    commission_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    data_source: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    broker_api: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
```

### Step 4: 创建 models/position.py

```python
# backend/app/models/position.py
"""Position model - 持仓"""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Position(Base):
    """持仓表"""

    __tablename__ = "positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    market_id: Mapped[str] = mapped_column(
        String(10), ForeignKey("markets.id"), nullable=False
    )
    ticker: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    name: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    available_quantity: Mapped[int] = mapped_column(Integer, default=0)
    cost_price: Mapped[float] = mapped_column(Float, default=0.0)
    current_price: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    @property
    def cost_amount(self) -> float:
        """总成本"""
        return self.quantity * self.cost_price

    @property
    def market_value(self) -> float:
        """市值"""
        return self.quantity * self.current_price

    @property
    def profit_loss(self) -> float:
        """浮盈浮亏金额"""
        return self.market_value - self.cost_amount

    @property
    def profit_loss_pct(self) -> float:
        """浮盈浮亏比例"""
        if self.cost_amount == 0:
            return 0.0
        return self.profit_loss / self.cost_amount
```

### Step 5: 创建 models/trade.py

```python
# backend/app/models/trade.py
"""Trade model - 交易记录"""

from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class TradeDirection(str, Enum):
    """交易方向"""

    BUY = "BUY"
    SELL = "SELL"


class TradeStatus(str, Enum):
    """交易状态"""

    PENDING = "PENDING"
    FILLED = "FILLED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


class Trade(Base):
    """交易记录表"""

    __tablename__ = "trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    market_id: Mapped[str] = mapped_column(
        String(10), ForeignKey("markets.id"), nullable=False
    )
    ticker: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    direction: Mapped[TradeDirection] = mapped_column(String(10), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    filled_quantity: Mapped[int] = mapped_column(Integer, default=0)
    filled_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    commission: Mapped[float] = mapped_column(Float, default=0.0)
    stamp_duty: Mapped[float] = mapped_column(Float, default=0.0)
    other_fees: Mapped[float] = mapped_column(Float, default=0.0)
    decision_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("decisions.id"), nullable=True
    )
    status: Mapped[TradeStatus] = mapped_column(
        String(20), default=TradeStatus.PENDING
    )
    order_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    filled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    @property
    def amount(self) -> float:
        """交易金额"""
        return self.quantity * self.price

    @property
    def total_fees(self) -> float:
        """总费用"""
        return self.commission + self.stamp_duty + self.other_fees
```

### Step 6: 创建 models/decision.py

```python
# backend/app/models/decision.py
"""Decision model - AI决策记录"""

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class DecisionAction(str, Enum):
    """决策动作"""

    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class RiskDecision(str, Enum):
    """风控决策"""

    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    MODIFIED = "MODIFIED"
    PENDING = "PENDING"


class TriggerType(str, Enum):
    """触发类型"""

    SCHEDULED = "SCHEDULED"
    EVENT = "EVENT"
    MANUAL = "MANUAL"


class TradingMode(str, Enum):
    """交易模式"""

    AUTO = "AUTO"
    MANUAL = "MANUAL"


class Decision(Base):
    """AI决策记录表"""

    __tablename__ = "decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    market_id: Mapped[str] = mapped_column(
        String(10), ForeignKey("markets.id"), nullable=False
    )
    ticker: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    action: Mapped[DecisionAction] = mapped_column(String(10), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    reasoning: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    proposal: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    risk_decision: Mapped[RiskDecision] = mapped_column(
        String(20), default=RiskDecision.PENDING
    )
    risk_comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    trigger_type: Mapped[TriggerType] = mapped_column(
        String(20), default=TriggerType.SCHEDULED
    )
    trigger_event: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    mode: Mapped[TradingMode] = mapped_column(String(10), default=TradingMode.MANUAL)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
```

### Step 7: 更新 models/__init__.py

```python
# backend/app/models/__init__.py
"""SQLAlchemy models"""

from .decision import Decision, DecisionAction, RiskDecision, TriggerType, TradingMode
from .market import Market
from .position import Position
from .trade import Trade, TradeDirection, TradeStatus

__all__ = [
    "Market",
    "Position",
    "Trade",
    "TradeDirection",
    "TradeStatus",
    "Decision",
    "DecisionAction",
    "RiskDecision",
    "TriggerType",
    "TradingMode",
]
```

### Step 8: 创建 repositories/__init__.py

```python
# backend/app/repositories/__init__.py
"""Data repositories"""

from .base import BaseRepository

__all__ = ["BaseRepository"]
```

### Step 9: 创建 repositories/base.py

```python
# backend/app/repositories/base.py
"""Base repository with common CRUD operations"""

from typing import Any, Generic, Optional, Sequence, Type, TypeVar

from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """Base repository with common CRUD operations"""

    def __init__(self, model: Type[ModelType], session: AsyncSession):
        self.model = model
        self.session = session

    async def get(self, id: Any) -> Optional[ModelType]:
        """Get by primary key"""
        return await self.session.get(self.model, id)

    async def get_all(self, skip: int = 0, limit: int = 100) -> Sequence[ModelType]:
        """Get all records with pagination"""
        result = await self.session.execute(
            select(self.model).offset(skip).limit(limit)
        )
        return result.scalars().all()

    async def create(self, obj_in: dict[str, Any]) -> ModelType:
        """Create a new record"""
        db_obj = self.model(**obj_in)
        self.session.add(db_obj)
        await self.session.flush()
        await self.session.refresh(db_obj)
        return db_obj

    async def update(self, id: Any, obj_in: dict[str, Any]) -> Optional[ModelType]:
        """Update a record"""
        await self.session.execute(
            update(self.model)
            .where(self.model.id == id)
            .values(**obj_in)
        )
        return await self.get(id)

    async def delete(self, id: Any) -> bool:
        """Delete a record"""
        result = await self.session.execute(
            delete(self.model).where(self.model.id == id)
        )
        return result.rowcount > 0

    async def exists(self, id: Any) -> bool:
        """Check if record exists"""
        result = await self.session.get(self.model, id)
        return result is not None
```

### Step 10: 运行测试验证通过

Run: `cd /Users/uc/Documents/AlphaMate/backend && python -m pytest tests/test_models.py -v`
Expected: All tests PASS

### Step 11: Commit

```bash
git add backend/app/models/ backend/app/repositories/ backend/tests/test_models.py
git commit -m "feat: add database models - Market, Position, Trade, Decision"
```

---

## Task 3: 数据层 - AkShare集成

**Files:**
- Create: `backend/app/services/data/__init__.py`
- Create: `backend/app/services/data/akshare_client.py`
- Create: `backend/app/services/data/quote_service.py`
- Create: `backend/tests/test_akshare_client.py`

### Step 1: 创建测试文件

```python
# backend/tests/test_akshare_client.py
"""Tests for AkShare client"""

import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime

from app.services.data.akshare_client import AkShareClient
from app.services.data.quote_service import QuoteService


class TestAkShareClient:
    """Tests for AkShareClient"""

    @pytest.fixture
    def client(self):
        return AkShareClient()

    def test_normalize_ticker_sh(self, client):
        """Test ticker normalization for Shanghai"""
        assert client._normalize_ticker("600519") == "sh600519"
        assert client._normalize_ticker("600519.SH") == "sh600519"

    def test_normalize_ticker_sz(self, client):
        """Test ticker normalization for Shenzhen"""
        assert client._normalize_ticker("000001") == "sz000001"
        assert client._normalize_ticker("000001.SZ") == "sz000001"
        assert client._normalize_ticker("300750") == "sz300750"

    @patch("app.services.data.akshare_client.ak")
    def test_get_realtime_quote(self, mock_ak, client):
        """Test getting realtime quote"""
        # Mock akshare response
        mock_df = MagicMock()
        mock_df.empty = False
        mock_df.iloc.__getitem__ = MagicMock(return_value={
            "代码": "600519",
            "名称": "贵州茅台",
            "最新价": 1800.0,
            "开盘价": 1780.0,
            "最高价": 1820.0,
            "最低价": 1770.0,
            "昨收": 1750.0,
            "成交量": 1000000,
            "成交额": 1800000000,
            "涨跌幅": 2.86,
        })
        mock_ak.stock_zh_a_spot_em.return_value = mock_df

        quote = client.get_realtime_quote("600519")

        assert quote is not None
        assert quote["ticker"] == "600519"
        assert quote["price"] == 1800.0

    @patch("app.services.data.akshare_client.ak")
    def test_get_klines(self, mock_ak, client):
        """Test getting K-line data"""
        import pandas as pd

        mock_df = pd.DataFrame({
            "日期": ["2025-01-15", "2025-01-16"],
            "开盘": [1750.0, 1780.0],
            "收盘": [1780.0, 1800.0],
            "最高": [1790.0, 1820.0],
            "最低": [1740.0, 1770.0],
            "成交量": [500000, 600000],
            "成交额": [890000000, 1080000000],
        })
        mock_ak.stock_zh_a_hist.return_value = mock_df

        klines = client.get_klines("600519", period="daily", limit=5)

        assert len(klines) == 2
        assert klines[0]["close"] == 1780.0


class TestQuoteService:
    """Tests for QuoteService"""

    @pytest.fixture
    def service(self):
        return QuoteService()

    def test_is_trading_time_during_morning(self, service):
        """Test trading time check during morning session"""
        # 10:00 AM on a weekday
        dt = datetime(2025, 1, 16, 10, 0, 0)
        with patch("app.services.data.quote_service.datetime") as mock_dt:
            mock_dt.now.return_value = dt
            mock_dt.side_effect = lambda *args, **kwargs: datetime(*args, **kwargs)
            # Note: This would need proper weekday mocking
            assert service._is_within_hours(dt.hour, dt.minute) is True

    def test_is_trading_time_during_lunch(self, service):
        """Test trading time check during lunch break"""
        dt = datetime(2025, 1, 16, 12, 30, 0)
        assert service._is_within_hours(dt.hour, dt.minute) is False
```

### Step 2: 运行测试确认失败

Run: `cd /Users/uc/Documents/AlphaMate/backend && python -m pytest tests/test_akshare_client.py -v`
Expected: FAIL with "ModuleNotFoundError"

### Step 3: 创建 services/data/__init__.py

```python
# backend/app/services/data/__init__.py
"""Data services - market data fetching"""

from .akshare_client import AkShareClient
from .quote_service import QuoteService

__all__ = ["AkShareClient", "QuoteService"]
```

### Step 4: 创建 services/data/akshare_client.py

```python
# backend/app/services/data/akshare_client.py
"""AkShare client for fetching A-share market data"""

import logging
from datetime import datetime, timedelta
from typing import Any, Optional

import akshare as ak
import pandas as pd

logger = logging.getLogger(__name__)


class AkShareClient:
    """AkShare数据客户端"""

    def __init__(self):
        self._quote_cache: dict[str, tuple[datetime, dict]] = {}
        self._cache_ttl = 5  # seconds

    def _normalize_ticker(self, ticker: str) -> str:
        """
        标准化股票代码

        Args:
            ticker: 股票代码 (600519 or 600519.SH)

        Returns:
            AkShare格式的代码 (sh600519 or sz000001)
        """
        # Remove suffix if present
        code = ticker.split(".")[0]

        # Determine exchange
        if code.startswith("6"):
            return f"sh{code}"
        elif code.startswith(("0", "3")):
            return f"sz{code}"
        elif code.startswith(("8", "4")):  # 北交所
            return f"bj{code}"
        else:
            return f"sh{code}"  # Default to Shanghai

    def _parse_ticker(self, ticker: str) -> str:
        """Extract pure ticker code"""
        return ticker.split(".")[0].replace("sh", "").replace("sz", "").replace("bj", "")

    def get_realtime_quote(self, ticker: str) -> Optional[dict[str, Any]]:
        """
        获取实时行情

        Args:
            ticker: 股票代码

        Returns:
            行情数据字典
        """
        code = self._parse_ticker(ticker)

        # Check cache
        if code in self._quote_cache:
            cached_time, cached_data = self._quote_cache[code]
            if datetime.now() - cached_time < timedelta(seconds=self._cache_ttl):
                return cached_data

        try:
            # 使用东方财富实时行情接口
            df = ak.stock_zh_a_spot_em()
            if df.empty:
                return None

            # Find the stock
            row = df[df["代码"] == code]
            if row.empty:
                logger.warning(f"Ticker not found: {ticker}")
                return None

            row = row.iloc[0]

            quote = {
                "ticker": code,
                "name": row.get("名称", ""),
                "price": float(row.get("最新价", 0)),
                "open": float(row.get("开盘价", 0)),
                "high": float(row.get("最高价", 0)),
                "low": float(row.get("最低价", 0)),
                "pre_close": float(row.get("昨收", 0)),
                "volume": int(row.get("成交量", 0)),
                "amount": float(row.get("成交额", 0)),
                "change_pct": float(row.get("涨跌幅", 0)) / 100,
                "change_amount": float(row.get("涨跌额", 0)),
                "turnover_rate": float(row.get("换手率", 0)) / 100,
                "timestamp": datetime.now().isoformat(),
            }

            # Calculate limit prices (10% for main board)
            pre_close = quote["pre_close"]
            if pre_close > 0:
                quote["limit_up"] = round(pre_close * 1.10, 2)
                quote["limit_down"] = round(pre_close * 0.90, 2)
            else:
                quote["limit_up"] = None
                quote["limit_down"] = None

            # Update cache
            self._quote_cache[code] = (datetime.now(), quote)

            return quote

        except Exception as e:
            logger.error(f"Error fetching quote for {ticker}: {e}")
            return None

    def get_klines(
        self,
        ticker: str,
        period: str = "daily",
        limit: int = 100,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """
        获取K线数据

        Args:
            ticker: 股票代码
            period: 周期 (daily, weekly, monthly)
            limit: 数量限制
            start_date: 开始日期 (YYYYMMDD)
            end_date: 结束日期 (YYYYMMDD)

        Returns:
            K线数据列表
        """
        code = self._parse_ticker(ticker)

        # Calculate date range
        if end_date is None:
            end_date = datetime.now().strftime("%Y%m%d")
        if start_date is None:
            start_dt = datetime.now() - timedelta(days=limit * 2)  # Rough estimate
            start_date = start_dt.strftime("%Y%m%d")

        try:
            # 使用东方财富历史数据接口
            df = ak.stock_zh_a_hist(
                symbol=code,
                period=period,
                start_date=start_date,
                end_date=end_date,
                adjust="qfq",  # 前复权
            )

            if df.empty:
                return []

            # Limit results
            df = df.tail(limit)

            klines = []
            for _, row in df.iterrows():
                kline = {
                    "date": str(row["日期"]),
                    "open": float(row["开盘"]),
                    "close": float(row["收盘"]),
                    "high": float(row["最高"]),
                    "low": float(row["最低"]),
                    "volume": int(row["成交量"]),
                    "amount": float(row["成交额"]),
                    "change_pct": float(row.get("涨跌幅", 0)) / 100,
                }
                klines.append(kline)

            return klines

        except Exception as e:
            logger.error(f"Error fetching klines for {ticker}: {e}")
            return []

    def get_stock_info(self, ticker: str) -> Optional[dict[str, Any]]:
        """
        获取股票基本信息

        Args:
            ticker: 股票代码

        Returns:
            股票信息字典
        """
        code = self._parse_ticker(ticker)

        try:
            df = ak.stock_individual_info_em(symbol=code)
            if df.empty:
                return None

            info = {}
            for _, row in df.iterrows():
                key = row["item"]
                value = row["value"]
                info[key] = value

            return {
                "ticker": code,
                "name": info.get("股票简称", ""),
                "industry": info.get("行业", ""),
                "total_shares": info.get("总股本", ""),
                "float_shares": info.get("流通股", ""),
                "pe_ratio": info.get("市盈率(动态)", ""),
                "pb_ratio": info.get("市净率", ""),
            }

        except Exception as e:
            logger.error(f"Error fetching stock info for {ticker}: {e}")
            return None

    def get_news(self, ticker: str, limit: int = 10) -> list[dict[str, Any]]:
        """
        获取股票相关新闻

        Args:
            ticker: 股票代码
            limit: 新闻数量限制

        Returns:
            新闻列表
        """
        code = self._parse_ticker(ticker)

        try:
            df = ak.stock_news_em(symbol=code)
            if df.empty:
                return []

            df = df.head(limit)

            news = []
            for _, row in df.iterrows():
                news.append({
                    "title": row.get("新闻标题", ""),
                    "url": row.get("新闻链接", ""),
                    "source": row.get("新闻来源", ""),
                    "published_at": str(row.get("发布时间", "")),
                })

            return news

        except Exception as e:
            logger.error(f"Error fetching news for {ticker}: {e}")
            return []
```

### Step 5: 创建 services/data/quote_service.py

```python
# backend/app/services/data/quote_service.py
"""Quote service - higher level abstraction for market data"""

import logging
from datetime import datetime
from typing import Any, Optional

from .akshare_client import AkShareClient

logger = logging.getLogger(__name__)


class QuoteService:
    """行情服务 - 提供行情数据的高层抽象"""

    def __init__(self, client: Optional[AkShareClient] = None):
        self.client = client or AkShareClient()

        # A股交易时间
        self.trading_hours = [
            (9, 30, 11, 30),   # 上午 9:30 - 11:30
            (13, 0, 15, 0),    # 下午 13:00 - 15:00
        ]

    def _is_within_hours(self, hour: int, minute: int) -> bool:
        """检查是否在交易时间内"""
        current_minutes = hour * 60 + minute

        for start_h, start_m, end_h, end_m in self.trading_hours:
            start_minutes = start_h * 60 + start_m
            end_minutes = end_h * 60 + end_m
            if start_minutes <= current_minutes <= end_minutes:
                return True

        return False

    def is_trading_time(self) -> bool:
        """
        判断当前是否为交易时间

        Returns:
            是否在交易时间内
        """
        now = datetime.now()

        # 周末不交易
        if now.weekday() >= 5:
            return False

        return self._is_within_hours(now.hour, now.minute)

    def get_quote(self, ticker: str) -> Optional[dict[str, Any]]:
        """
        获取股票行情

        Args:
            ticker: 股票代码

        Returns:
            行情数据
        """
        return self.client.get_realtime_quote(ticker)

    def get_batch_quotes(self, tickers: list[str]) -> dict[str, dict[str, Any]]:
        """
        批量获取股票行情

        Args:
            tickers: 股票代码列表

        Returns:
            {ticker: quote} 字典
        """
        quotes = {}
        for ticker in tickers:
            quote = self.get_quote(ticker)
            if quote:
                quotes[ticker] = quote
        return quotes

    def get_klines(
        self,
        ticker: str,
        period: str = "daily",
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """
        获取K线数据

        Args:
            ticker: 股票代码
            period: 周期
            limit: 数量限制

        Returns:
            K线数据列表
        """
        return self.client.get_klines(ticker, period, limit)

    def get_stock_info(self, ticker: str) -> Optional[dict[str, Any]]:
        """获取股票信息"""
        return self.client.get_stock_info(ticker)

    def get_news(self, ticker: str, limit: int = 10) -> list[dict[str, Any]]:
        """获取股票新闻"""
        return self.client.get_news(ticker, limit)

    def calculate_position_ratio(
        self,
        ticker: str,
        quantity: int,
        total_assets: float,
    ) -> float:
        """
        计算持仓占比

        Args:
            ticker: 股票代码
            quantity: 持仓数量
            total_assets: 总资产

        Returns:
            持仓占比 (0-1)
        """
        quote = self.get_quote(ticker)
        if not quote or total_assets <= 0:
            return 0.0

        market_value = quote["price"] * quantity
        return market_value / total_assets

    def check_near_limit(
        self,
        ticker: str,
        threshold: float = 0.01,
    ) -> dict[str, Any]:
        """
        检查是否逼近涨跌停

        Args:
            ticker: 股票代码
            threshold: 阈值 (默认1%)

        Returns:
            检查结果 {near_limit_up, near_limit_down, distance}
        """
        quote = self.get_quote(ticker)
        if not quote or not quote.get("limit_up"):
            return {"near_limit_up": False, "near_limit_down": False, "distance": None}

        price = quote["price"]
        limit_up = quote["limit_up"]
        limit_down = quote["limit_down"]

        distance_to_up = (limit_up - price) / price if price > 0 else 1
        distance_to_down = (price - limit_down) / price if price > 0 else 1

        return {
            "near_limit_up": distance_to_up < threshold,
            "near_limit_down": distance_to_down < threshold,
            "distance_to_up": distance_to_up,
            "distance_to_down": distance_to_down,
        }
```

### Step 6: 运行测试验证通过

Run: `cd /Users/uc/Documents/AlphaMate/backend && python -m pytest tests/test_akshare_client.py -v`
Expected: All tests PASS

### Step 7: Commit

```bash
git add backend/app/services/data/ backend/tests/test_akshare_client.py
git commit -m "feat: add AkShare integration for market data"
```

---

## Task 4: 交易引擎 - 模拟交易

**Files:**
- Create: `backend/app/services/trading/__init__.py`
- Create: `backend/app/services/trading/simulator.py`
- Create: `backend/app/services/trading/t_plus_one.py`
- Create: `backend/app/services/trading/cost_calculator.py`
- Create: `backend/tests/test_trading.py`

### Step 1: 创建测试文件

```python
# backend/tests/test_trading.py
"""Tests for trading engine"""

import pytest
from datetime import date, datetime

from app.services.trading.t_plus_one import TPlusOneTracker
from app.services.trading.cost_calculator import CNStockCostCalculator
from app.services.trading.simulator import TradingSimulator


class TestTPlusOneTracker:
    """Tests for T+1 tracker"""

    @pytest.fixture
    def tracker(self):
        return TPlusOneTracker()

    def test_buy_creates_pending_position(self, tracker):
        """Test that buy creates pending (frozen) position"""
        tracker.buy("600519", 100, date(2025, 1, 16))

        holding = tracker.get_holding("600519")
        assert holding["total"] == 100
        assert holding["available"] == 0  # Not available same day

    def test_sell_only_available(self, tracker):
        """Test that can only sell available quantity"""
        tracker.buy("600519", 100, date(2025, 1, 16))

        # Cannot sell same day
        success = tracker.sell("600519", 50)
        assert success is False

    def test_next_day_makes_available(self, tracker):
        """Test that next day makes shares available"""
        buy_date = date(2025, 1, 16)
        tracker.buy("600519", 100, buy_date)

        # Next trading day
        next_day = date(2025, 1, 17)
        tracker.next_day(next_day)

        holding = tracker.get_holding("600519")
        assert holding["total"] == 100
        assert holding["available"] == 100

    def test_partial_sell(self, tracker):
        """Test partial sell"""
        tracker.buy("600519", 100, date(2025, 1, 16))
        tracker.next_day(date(2025, 1, 17))

        success = tracker.sell("600519", 50)
        assert success is True

        holding = tracker.get_holding("600519")
        assert holding["total"] == 50
        assert holding["available"] == 50


class TestCostCalculator:
    """Tests for cost calculator"""

    @pytest.fixture
    def calculator(self):
        return CNStockCostCalculator()

    def test_buy_cost(self, calculator):
        """Test buy transaction cost"""
        cost = calculator.calculate(
            quantity=100,
            price=1800.0,
            direction="BUY",
        )

        # Amount = 180000
        # Commission = max(180000 * 0.00025, 5) = 45
        # Stamp duty = 0 (buy)
        # Transfer fee = 180000 * 0.00001 = 1.8
        expected = 45 + 1.8
        assert cost["total"] == pytest.approx(expected, rel=0.01)

    def test_sell_cost(self, calculator):
        """Test sell transaction cost (includes stamp duty)"""
        cost = calculator.calculate(
            quantity=100,
            price=1800.0,
            direction="SELL",
        )

        # Amount = 180000
        # Commission = max(180000 * 0.00025, 5) = 45
        # Stamp duty = 180000 * 0.0005 = 90
        # Transfer fee = 180000 * 0.00001 = 1.8
        expected = 45 + 90 + 1.8
        assert cost["total"] == pytest.approx(expected, rel=0.01)

    def test_min_commission(self, calculator):
        """Test minimum commission applies"""
        cost = calculator.calculate(
            quantity=10,
            price=10.0,
            direction="BUY",
        )

        # Amount = 100
        # Commission should be min 5
        assert cost["commission"] == 5.0


class TestTradingSimulator:
    """Tests for trading simulator"""

    @pytest.fixture
    def simulator(self):
        return TradingSimulator(initial_capital=100000.0)

    def test_initial_state(self, simulator):
        """Test initial state"""
        assert simulator.cash == 100000.0
        assert simulator.total_assets == 100000.0
        assert len(simulator.positions) == 0

    def test_buy_order(self, simulator):
        """Test buy order execution"""
        result = simulator.execute_order(
            ticker="600519",
            direction="BUY",
            quantity=100,
            price=100.0,
            trade_date=date(2025, 1, 16),
        )

        assert result["success"] is True
        assert simulator.cash < 100000.0  # Cash reduced
        assert "600519" in simulator.positions

    def test_insufficient_funds(self, simulator):
        """Test insufficient funds rejection"""
        result = simulator.execute_order(
            ticker="600519",
            direction="BUY",
            quantity=10000,
            price=100.0,
            trade_date=date(2025, 1, 16),
        )

        assert result["success"] is False
        assert "insufficient" in result["reason"].lower()

    def test_sell_t_plus_one(self, simulator):
        """Test T+1 sell restriction"""
        # Buy first
        simulator.execute_order(
            ticker="600519",
            direction="BUY",
            quantity=100,
            price=100.0,
            trade_date=date(2025, 1, 16),
        )

        # Try to sell same day
        result = simulator.execute_order(
            ticker="600519",
            direction="SELL",
            quantity=100,
            price=100.0,
            trade_date=date(2025, 1, 16),
        )

        assert result["success"] is False
        assert "t+1" in result["reason"].lower() or "available" in result["reason"].lower()
```

### Step 2: 运行测试确认失败

Run: `cd /Users/uc/Documents/AlphaMate/backend && python -m pytest tests/test_trading.py -v`
Expected: FAIL with "ModuleNotFoundError"

### Step 3: 创建 services/trading/__init__.py

```python
# backend/app/services/trading/__init__.py
"""Trading services"""

from .cost_calculator import CNStockCostCalculator
from .simulator import TradingSimulator
from .t_plus_one import TPlusOneTracker

__all__ = ["CNStockCostCalculator", "TradingSimulator", "TPlusOneTracker"]
```

### Step 4: 创建 services/trading/t_plus_one.py

```python
# backend/app/services/trading/t_plus_one.py
"""T+1 settlement tracking for A-shares"""

from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass
class PendingPosition:
    """待交收的持仓"""

    quantity: int
    buy_date: date


@dataclass
class Holding:
    """持仓信息"""

    total: int = 0
    available: int = 0
    pending: list[PendingPosition] = field(default_factory=list)


class TPlusOneTracker:
    """
    T+1持仓追踪器

    追踪A股T+1交收规则下的可卖/冻结持仓
    """

    def __init__(self):
        self.holdings: dict[str, Holding] = {}

    def get_holding(self, ticker: str) -> dict:
        """获取持仓信息"""
        if ticker not in self.holdings:
            return {"total": 0, "available": 0, "pending": []}

        h = self.holdings[ticker]
        return {
            "total": h.total,
            "available": h.available,
            "pending": [{"quantity": p.quantity, "date": p.buy_date.isoformat()}
                       for p in h.pending],
        }

    def buy(self, ticker: str, quantity: int, trade_date: date) -> None:
        """
        买入 - 当日不可卖

        Args:
            ticker: 股票代码
            quantity: 买入数量
            trade_date: 交易日期
        """
        if ticker not in self.holdings:
            self.holdings[ticker] = Holding()

        h = self.holdings[ticker]
        h.total += quantity
        h.pending.append(PendingPosition(quantity=quantity, buy_date=trade_date))

    def sell(self, ticker: str, quantity: int) -> bool:
        """
        卖出 - 只能卖可用数量

        Args:
            ticker: 股票代码
            quantity: 卖出数量

        Returns:
            是否成功
        """
        if ticker not in self.holdings:
            return False

        h = self.holdings[ticker]
        if h.available < quantity:
            return False

        h.available -= quantity
        h.total -= quantity
        return True

    def next_day(self, current_date: date) -> None:
        """
        跨日处理 - 昨日买入变为可用

        Args:
            current_date: 当前日期
        """
        for ticker in self.holdings:
            h = self.holdings[ticker]
            remaining_pending = []

            for p in h.pending:
                if p.buy_date < current_date:
                    # 已过交收日，变为可用
                    h.available += p.quantity
                else:
                    # 仍在冻结期
                    remaining_pending.append(p)

            h.pending = remaining_pending

    def get_available_quantity(self, ticker: str) -> int:
        """获取可卖数量"""
        if ticker not in self.holdings:
            return 0
        return self.holdings[ticker].available

    def get_total_quantity(self, ticker: str) -> int:
        """获取总持仓数量"""
        if ticker not in self.holdings:
            return 0
        return self.holdings[ticker].total

    def clear(self) -> None:
        """清空所有持仓"""
        self.holdings.clear()
```

### Step 5: 创建 services/trading/cost_calculator.py

```python
# backend/app/services/trading/cost_calculator.py
"""Transaction cost calculator for A-shares"""

from dataclasses import dataclass
from typing import Literal


@dataclass
class TransactionCost:
    """交易成本"""

    commission: float
    stamp_duty: float
    transfer_fee: float
    total: float


class CNStockCostCalculator:
    """
    A股交易成本计算器

    费用说明:
    - 佣金: 双向收取，一般为成交金额的0.025%，最低5元
    - 印花税: 仅卖出收取，成交金额的0.05%
    - 过户费: 双向收取，成交金额的0.001%
    """

    def __init__(
        self,
        commission_rate: float = 0.00025,  # 0.025%
        min_commission: float = 5.0,
        stamp_duty_rate: float = 0.0005,  # 0.05%
        transfer_fee_rate: float = 0.00001,  # 0.001%
    ):
        self.commission_rate = commission_rate
        self.min_commission = min_commission
        self.stamp_duty_rate = stamp_duty_rate
        self.transfer_fee_rate = transfer_fee_rate

    def calculate(
        self,
        quantity: int,
        price: float,
        direction: Literal["BUY", "SELL"],
    ) -> dict:
        """
        计算交易成本

        Args:
            quantity: 交易数量
            price: 交易价格
            direction: 交易方向 (BUY/SELL)

        Returns:
            成本明细字典
        """
        amount = abs(quantity) * price

        # 佣金 (双向)
        commission = max(amount * self.commission_rate, self.min_commission)

        # 印花税 (仅卖出)
        stamp_duty = amount * self.stamp_duty_rate if direction == "SELL" else 0.0

        # 过户费 (双向)
        transfer_fee = amount * self.transfer_fee_rate

        total = commission + stamp_duty + transfer_fee

        return {
            "commission": round(commission, 2),
            "stamp_duty": round(stamp_duty, 2),
            "transfer_fee": round(transfer_fee, 2),
            "total": round(total, 2),
            "amount": round(amount, 2),
        }
```

### Step 6: 创建 services/trading/simulator.py

```python
# backend/app/services/trading/simulator.py
"""Trading simulator for paper trading"""

import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal, Optional

from .cost_calculator import CNStockCostCalculator
from .t_plus_one import TPlusOneTracker

logger = logging.getLogger(__name__)


@dataclass
class SimulatedPosition:
    """模拟持仓"""

    ticker: str
    name: str = ""
    quantity: int = 0
    available_quantity: int = 0
    cost_price: float = 0.0
    current_price: float = 0.0

    @property
    def cost_amount(self) -> float:
        return self.quantity * self.cost_price

    @property
    def market_value(self) -> float:
        return self.quantity * self.current_price

    @property
    def profit_loss(self) -> float:
        return self.market_value - self.cost_amount

    @property
    def profit_loss_pct(self) -> float:
        if self.cost_amount == 0:
            return 0.0
        return self.profit_loss / self.cost_amount


@dataclass
class TradeRecord:
    """交易记录"""

    id: int
    ticker: str
    direction: str
    quantity: int
    price: float
    amount: float
    commission: float
    stamp_duty: float
    total_cost: float
    trade_date: date
    created_at: datetime = field(default_factory=datetime.now)


class TradingSimulator:
    """
    模拟交易引擎

    实现A股模拟交易，包含:
    - T+1规则
    - 交易成本计算
    - 持仓管理
    - 资金管理
    """

    def __init__(
        self,
        initial_capital: float = 100000.0,
        cost_calculator: Optional[CNStockCostCalculator] = None,
    ):
        self.initial_capital = initial_capital
        self.cash = initial_capital
        self.cost_calculator = cost_calculator or CNStockCostCalculator()
        self.t_plus_one = TPlusOneTracker()
        self.positions: dict[str, SimulatedPosition] = {}
        self.trades: list[TradeRecord] = []
        self._trade_counter = 0
        self._current_date: Optional[date] = None

    @property
    def total_assets(self) -> float:
        """总资产 = 现金 + 持仓市值"""
        market_value = sum(p.market_value for p in self.positions.values())
        return self.cash + market_value

    @property
    def total_profit_loss(self) -> float:
        """总盈亏"""
        return self.total_assets - self.initial_capital

    @property
    def total_profit_loss_pct(self) -> float:
        """总盈亏比例"""
        if self.initial_capital == 0:
            return 0.0
        return self.total_profit_loss / self.initial_capital

    def set_current_date(self, d: date) -> None:
        """设置当前日期"""
        if self._current_date is not None and d > self._current_date:
            # 跨日，更新T+1
            self.t_plus_one.next_day(d)
            # 同步持仓可用数量
            for ticker, pos in self.positions.items():
                pos.available_quantity = self.t_plus_one.get_available_quantity(ticker)

        self._current_date = d

    def update_price(self, ticker: str, price: float) -> None:
        """更新股票价格"""
        if ticker in self.positions:
            self.positions[ticker].current_price = price

    def execute_order(
        self,
        ticker: str,
        direction: Literal["BUY", "SELL"],
        quantity: int,
        price: float,
        trade_date: date,
        name: str = "",
    ) -> dict[str, Any]:
        """
        执行交易

        Args:
            ticker: 股票代码
            direction: 交易方向
            quantity: 数量
            price: 价格
            trade_date: 交易日期
            name: 股票名称

        Returns:
            执行结果
        """
        # 更新当前日期
        self.set_current_date(trade_date)

        # 计算交易成本
        cost = self.cost_calculator.calculate(quantity, price, direction)
        amount = cost["amount"]
        total_cost = cost["total"]

        if direction == "BUY":
            return self._execute_buy(
                ticker, quantity, price, amount, cost, trade_date, name
            )
        else:
            return self._execute_sell(
                ticker, quantity, price, amount, cost, trade_date
            )

    def _execute_buy(
        self,
        ticker: str,
        quantity: int,
        price: float,
        amount: float,
        cost: dict,
        trade_date: date,
        name: str,
    ) -> dict[str, Any]:
        """执行买入"""
        total_required = amount + cost["total"]

        # 检查资金
        if total_required > self.cash:
            return {
                "success": False,
                "reason": f"Insufficient funds. Required: {total_required:.2f}, Available: {self.cash:.2f}",
            }

        # 检查最小交易单位
        if quantity % 100 != 0:
            return {
                "success": False,
                "reason": f"Quantity must be multiple of 100, got {quantity}",
            }

        # 扣除资金
        self.cash -= total_required

        # 更新或创建持仓
        if ticker in self.positions:
            pos = self.positions[ticker]
            # 计算新的成本价
            old_cost = pos.cost_amount
            new_cost = old_cost + amount
            pos.quantity += quantity
            pos.cost_price = new_cost / pos.quantity if pos.quantity > 0 else 0
            pos.current_price = price
        else:
            self.positions[ticker] = SimulatedPosition(
                ticker=ticker,
                name=name,
                quantity=quantity,
                available_quantity=0,  # T+1: not available today
                cost_price=price,
                current_price=price,
            )

        # T+1追踪
        self.t_plus_one.buy(ticker, quantity, trade_date)

        # 记录交易
        self._trade_counter += 1
        self.trades.append(TradeRecord(
            id=self._trade_counter,
            ticker=ticker,
            direction="BUY",
            quantity=quantity,
            price=price,
            amount=amount,
            commission=cost["commission"],
            stamp_duty=cost["stamp_duty"],
            total_cost=cost["total"],
            trade_date=trade_date,
        ))

        return {
            "success": True,
            "trade_id": self._trade_counter,
            "amount": amount,
            "cost": cost["total"],
            "cash_after": self.cash,
        }

    def _execute_sell(
        self,
        ticker: str,
        quantity: int,
        price: float,
        amount: float,
        cost: dict,
        trade_date: date,
    ) -> dict[str, Any]:
        """执行卖出"""
        # 检查持仓
        if ticker not in self.positions:
            return {
                "success": False,
                "reason": f"No position for {ticker}",
            }

        pos = self.positions[ticker]

        # 检查可卖数量 (T+1)
        available = self.t_plus_one.get_available_quantity(ticker)
        if available < quantity:
            return {
                "success": False,
                "reason": f"Insufficient available quantity (T+1). Available: {available}, Requested: {quantity}",
            }

        # 执行卖出
        proceeds = amount - cost["total"]
        self.cash += proceeds

        # 计算盈亏
        cost_basis = pos.cost_price * quantity
        pnl = amount - cost_basis - cost["total"]

        # 更新持仓
        pos.quantity -= quantity
        self.t_plus_one.sell(ticker, quantity)
        pos.available_quantity = self.t_plus_one.get_available_quantity(ticker)
        pos.current_price = price

        # 如果持仓清空，移除
        if pos.quantity <= 0:
            del self.positions[ticker]

        # 记录交易
        self._trade_counter += 1
        self.trades.append(TradeRecord(
            id=self._trade_counter,
            ticker=ticker,
            direction="SELL",
            quantity=quantity,
            price=price,
            amount=amount,
            commission=cost["commission"],
            stamp_duty=cost["stamp_duty"],
            total_cost=cost["total"],
            trade_date=trade_date,
        ))

        return {
            "success": True,
            "trade_id": self._trade_counter,
            "amount": amount,
            "cost": cost["total"],
            "proceeds": proceeds,
            "pnl": pnl,
            "cash_after": self.cash,
        }

    def get_portfolio_summary(self) -> dict[str, Any]:
        """获取组合摘要"""
        positions_list = []
        total_market_value = 0.0
        total_cost = 0.0
        total_pnl = 0.0

        for ticker, pos in self.positions.items():
            positions_list.append({
                "ticker": ticker,
                "name": pos.name,
                "quantity": pos.quantity,
                "available_quantity": pos.available_quantity,
                "cost_price": pos.cost_price,
                "current_price": pos.current_price,
                "cost_amount": pos.cost_amount,
                "market_value": pos.market_value,
                "profit_loss": pos.profit_loss,
                "profit_loss_pct": pos.profit_loss_pct,
            })
            total_market_value += pos.market_value
            total_cost += pos.cost_amount
            total_pnl += pos.profit_loss

        return {
            "cash": self.cash,
            "total_market_value": total_market_value,
            "total_assets": self.total_assets,
            "total_cost": total_cost,
            "total_profit_loss": total_pnl,
            "total_profit_loss_pct": self.total_profit_loss_pct,
            "position_count": len(self.positions),
            "positions": positions_list,
        }

    def get_trades(self, limit: int = 50) -> list[dict]:
        """获取交易记录"""
        return [
            {
                "id": t.id,
                "ticker": t.ticker,
                "direction": t.direction,
                "quantity": t.quantity,
                "price": t.price,
                "amount": t.amount,
                "commission": t.commission,
                "stamp_duty": t.stamp_duty,
                "total_cost": t.total_cost,
                "trade_date": t.trade_date.isoformat(),
                "created_at": t.created_at.isoformat(),
            }
            for t in self.trades[-limit:]
        ]
```

### Step 7: 运行测试验证通过

Run: `cd /Users/uc/Documents/AlphaMate/backend && python -m pytest tests/test_trading.py -v`
Expected: All tests PASS

### Step 8: Commit

```bash
git add backend/app/services/trading/ backend/tests/test_trading.py
git commit -m "feat: add trading simulator with T+1 and cost calculation"
```

---

## Task 5: 工作记忆 - Redis

**Files:**
- Create: `backend/app/memory/__init__.py`
- Create: `backend/app/memory/working_memory.py`
- Create: `backend/tests/test_memory.py`

### Step 1: 创建测试文件

```python
# backend/tests/test_memory.py
"""Tests for working memory"""

import pytest
from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

from app.memory.working_memory import WorkingMemory, WorkingMemoryStore


class TestWorkingMemory:
    """Tests for WorkingMemory"""

    def test_get_context(self):
        """Test getting context for prompt injection"""
        memory = WorkingMemory(
            current_positions=[
                {"ticker": "600519", "quantity": 100, "profit_loss_pct": 0.05}
            ],
            today_trades=[
                {"ticker": "600519", "direction": "BUY", "quantity": 100}
            ],
            market_sentiment=0.3,
            active_alerts=[],
        )

        context = memory.get_context()

        assert "positions_summary" in context
        assert "today_pnl" in context
        assert "market_sentiment" in context
        assert context["market_sentiment"] == 0.3


@pytest.mark.asyncio
class TestWorkingMemoryStore:
    """Tests for WorkingMemoryStore"""

    @pytest.fixture
    def mock_redis(self):
        redis = MagicMock()
        redis.hset = AsyncMock()
        redis.hgetall = AsyncMock(return_value={})
        redis.rpush = AsyncMock()
        redis.lrange = AsyncMock(return_value=[])
        redis.set = AsyncMock()
        redis.get = AsyncMock(return_value=None)
        redis.delete = AsyncMock()
        return redis

    @pytest.fixture
    def store(self, mock_redis):
        return WorkingMemoryStore(mock_redis)

    async def test_save_position(self, store, mock_redis):
        """Test saving position to Redis"""
        await store.save_position(
            date="2025-01-16",
            ticker="600519",
            position_data={"quantity": 100, "cost_price": 1750.0},
        )

        mock_redis.hset.assert_called_once()

    async def test_save_trade(self, store, mock_redis):
        """Test saving trade to Redis"""
        await store.save_trade(
            date="2025-01-16",
            trade_data={"ticker": "600519", "direction": "BUY"},
        )

        mock_redis.rpush.assert_called_once()

    async def test_save_sentiment(self, store, mock_redis):
        """Test saving sentiment to Redis"""
        await store.save_sentiment(date="2025-01-16", sentiment=0.5)

        mock_redis.set.assert_called_once()

    async def test_load_memory(self, store, mock_redis):
        """Test loading memory from Redis"""
        mock_redis.hgetall.return_value = {
            b"600519": b'{"quantity": 100}'
        }
        mock_redis.lrange.return_value = [b'{"ticker": "600519"}']
        mock_redis.get.return_value = b"0.3"

        memory = await store.load(date="2025-01-16")

        assert memory is not None
        assert memory.market_sentiment == 0.3
```

### Step 2: 运行测试确认失败

Run: `cd /Users/uc/Documents/AlphaMate/backend && python -m pytest tests/test_memory.py -v`
Expected: FAIL with "ModuleNotFoundError"

### Step 3: 创建 memory/__init__.py

```python
# backend/app/memory/__init__.py
"""Working memory module"""

from .working_memory import WorkingMemory, WorkingMemoryStore

__all__ = ["WorkingMemory", "WorkingMemoryStore"]
```

### Step 4: 创建 memory/working_memory.py

```python
# backend/app/memory/working_memory.py
"""
Working Memory - 工作记忆

存储当日交易上下文，用于注入Agent Prompt
"""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class WorkingMemory:
    """
    工作记忆 - 当日交易上下文

    存储在Redis中，每日清空或归档
    """

    current_positions: list[dict[str, Any]] = field(default_factory=list)
    today_trades: list[dict[str, Any]] = field(default_factory=list)
    market_sentiment: float = 0.0  # -1 到 1
    active_alerts: list[dict[str, Any]] = field(default_factory=list)
    last_updated: datetime = field(default_factory=datetime.now)

    def get_context(self) -> dict[str, Any]:
        """
        获取Prompt注入的上下文

        Returns:
            上下文字典，用于注入Agent Prompt
        """
        return {
            "positions_summary": self._summarize_positions(),
            "today_pnl": self._calc_today_pnl(),
            "today_trade_count": len(self.today_trades),
            "active_alerts": self.active_alerts,
            "market_sentiment": self.market_sentiment,
            "last_updated": self.last_updated.isoformat(),
        }

    def _summarize_positions(self) -> str:
        """生成持仓摘要"""
        if not self.current_positions:
            return "当前无持仓"

        summaries = []
        for p in self.current_positions:
            ticker = p.get("ticker", "")
            quantity = p.get("quantity", 0)
            pnl_pct = p.get("profit_loss_pct", 0)
            summaries.append(f"{ticker}: {quantity}股, 盈亏{pnl_pct:.1%}")

        return "; ".join(summaries)

    def _calc_today_pnl(self) -> float:
        """计算今日盈亏"""
        return sum(p.get("profit_loss", 0) for p in self.current_positions)

    def add_position(self, position: dict[str, Any]) -> None:
        """添加或更新持仓"""
        ticker = position.get("ticker")
        for i, p in enumerate(self.current_positions):
            if p.get("ticker") == ticker:
                self.current_positions[i] = position
                return
        self.current_positions.append(position)

    def remove_position(self, ticker: str) -> None:
        """移除持仓"""
        self.current_positions = [
            p for p in self.current_positions if p.get("ticker") != ticker
        ]

    def add_trade(self, trade: dict[str, Any]) -> None:
        """添加交易记录"""
        self.today_trades.append(trade)

    def add_alert(self, alert: dict[str, Any]) -> None:
        """添加告警"""
        self.active_alerts.append(alert)

    def clear_alerts(self) -> None:
        """清除告警"""
        self.active_alerts.clear()

    def update_sentiment(self, sentiment: float) -> None:
        """更新市场情绪"""
        self.market_sentiment = max(-1.0, min(1.0, sentiment))


class WorkingMemoryStore:
    """
    工作记忆Redis存储

    Key结构:
    - alphamate:working:{date}:positions    # Hash - 当日持仓
    - alphamate:working:{date}:trades       # List - 当日交易记录
    - alphamate:working:{date}:alerts       # List - 活跃告警
    - alphamate:working:{date}:sentiment    # String - 市场情绪值
    """

    KEY_PREFIX = "alphamate:working"

    def __init__(self, redis_client):
        """
        初始化存储

        Args:
            redis_client: Redis客户端 (redis.asyncio.Redis)
        """
        self.redis = redis_client

    def _key(self, date: str, suffix: str) -> str:
        """生成Redis key"""
        return f"{self.KEY_PREFIX}:{date}:{suffix}"

    async def save_position(
        self,
        date: str,
        ticker: str,
        position_data: dict[str, Any],
    ) -> None:
        """保存持仓"""
        key = self._key(date, "positions")
        await self.redis.hset(key, ticker, json.dumps(position_data))

    async def save_trade(self, date: str, trade_data: dict[str, Any]) -> None:
        """保存交易"""
        key = self._key(date, "trades")
        await self.redis.rpush(key, json.dumps(trade_data))

    async def save_alert(self, date: str, alert_data: dict[str, Any]) -> None:
        """保存告警"""
        key = self._key(date, "alerts")
        await self.redis.rpush(key, json.dumps(alert_data))

    async def save_sentiment(self, date: str, sentiment: float) -> None:
        """保存市场情绪"""
        key = self._key(date, "sentiment")
        await self.redis.set(key, str(sentiment))

    async def load(self, date: str) -> Optional[WorkingMemory]:
        """
        从Redis加载工作记忆

        Args:
            date: 日期字符串 (YYYY-MM-DD)

        Returns:
            WorkingMemory实例
        """
        try:
            # 加载持仓
            positions_key = self._key(date, "positions")
            positions_raw = await self.redis.hgetall(positions_key)
            positions = []
            for ticker, data in positions_raw.items():
                if isinstance(ticker, bytes):
                    ticker = ticker.decode()
                if isinstance(data, bytes):
                    data = data.decode()
                pos = json.loads(data)
                pos["ticker"] = ticker
                positions.append(pos)

            # 加载交易
            trades_key = self._key(date, "trades")
            trades_raw = await self.redis.lrange(trades_key, 0, -1)
            trades = []
            for data in trades_raw:
                if isinstance(data, bytes):
                    data = data.decode()
                trades.append(json.loads(data))

            # 加载告警
            alerts_key = self._key(date, "alerts")
            alerts_raw = await self.redis.lrange(alerts_key, 0, -1)
            alerts = []
            for data in alerts_raw:
                if isinstance(data, bytes):
                    data = data.decode()
                alerts.append(json.loads(data))

            # 加载情绪
            sentiment_key = self._key(date, "sentiment")
            sentiment_raw = await self.redis.get(sentiment_key)
            sentiment = 0.0
            if sentiment_raw:
                if isinstance(sentiment_raw, bytes):
                    sentiment_raw = sentiment_raw.decode()
                sentiment = float(sentiment_raw)

            return WorkingMemory(
                current_positions=positions,
                today_trades=trades,
                market_sentiment=sentiment,
                active_alerts=alerts,
                last_updated=datetime.now(),
            )

        except Exception as e:
            logger.error(f"Error loading working memory: {e}")
            return None

    async def clear(self, date: str) -> None:
        """清除指定日期的工作记忆"""
        keys = [
            self._key(date, "positions"),
            self._key(date, "trades"),
            self._key(date, "alerts"),
            self._key(date, "sentiment"),
        ]
        for key in keys:
            await self.redis.delete(key)

    async def save_memory(self, date: str, memory: WorkingMemory) -> None:
        """保存完整的工作记忆"""
        # 清除旧数据
        await self.clear(date)

        # 保存持仓
        for pos in memory.current_positions:
            ticker = pos.get("ticker", "")
            if ticker:
                await self.save_position(date, ticker, pos)

        # 保存交易
        for trade in memory.today_trades:
            await self.save_trade(date, trade)

        # 保存告警
        for alert in memory.active_alerts:
            await self.save_alert(date, alert)

        # 保存情绪
        await self.save_sentiment(date, memory.market_sentiment)
```

### Step 5: 运行测试验证通过

Run: `cd /Users/uc/Documents/AlphaMate/backend && python -m pytest tests/test_memory.py -v`
Expected: All tests PASS

### Step 6: Commit

```bash
git add backend/app/memory/ backend/tests/test_memory.py
git commit -m "feat: add working memory with Redis storage"
```

---

## Task 6: 单Agent决策

**Files:**
- Create: `backend/app/agents/researcher/__init__.py`
- Create: `backend/app/agents/researcher/agent.py`
- Create: `backend/app/agents/researcher/prompts.py`
- Create: `backend/app/agents/risk_manager.py`
- Create: `backend/tests/test_agents.py`

### Step 1: 创建测试文件

```python
# backend/tests/test_agents.py
"""Tests for trading agents"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.agents.researcher.agent import ResearcherAgent
from app.agents.risk_manager import RiskManager
from app.models.decision import DecisionAction


class TestResearcherAgent:
    """Tests for ResearcherAgent"""

    @pytest.fixture
    def mock_llm_client(self):
        client = MagicMock()
        client.chat = AsyncMock(return_value={
            "choices": [{
                "message": {
                    "content": '{"action": "BUY", "confidence": 0.75, "reasoning": ["test"]}'
                }
            }]
        })
        return client

    @pytest.fixture
    def agent(self, mock_llm_client):
        return ResearcherAgent(llm_client=mock_llm_client)

    @pytest.mark.asyncio
    async def test_analyze_returns_decision(self, agent):
        """Test that analyze returns a valid decision"""
        context = {
            "ticker": "600519",
            "market_data": {"price": 1800.0},
            "news_summary": "利好消息",
        }

        decision = await agent.analyze(context)

        assert decision is not None
        assert decision["action"] in ["BUY", "SELL", "HOLD"]
        assert 0 <= decision["confidence"] <= 1

    @pytest.mark.asyncio
    async def test_fallback_on_error(self, agent, mock_llm_client):
        """Test fallback to HOLD on error"""
        mock_llm_client.chat = AsyncMock(side_effect=Exception("API Error"))

        context = {"ticker": "600519", "market_data": {}}
        decision = await agent.analyze(context)

        assert decision["action"] == "HOLD"
        assert decision["confidence"] == 0


class TestRiskManager:
    """Tests for RiskManager"""

    @pytest.fixture
    def risk_manager(self):
        return RiskManager()

    def test_approve_valid_proposal(self, risk_manager):
        """Test approving a valid proposal"""
        proposal = {
            "ticker": "600519",
            "action": "BUY",
            "quantity": 100,
            "price": 100.0,
        }
        portfolio = {
            "cash": 50000.0,
            "total_assets": 100000.0,
            "positions": {},
        }

        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "APPROVED"

    def test_reject_insufficient_funds(self, risk_manager):
        """Test rejecting due to insufficient funds"""
        proposal = {
            "ticker": "600519",
            "action": "BUY",
            "quantity": 1000,
            "price": 100.0,
        }
        portfolio = {
            "cash": 5000.0,  # Not enough
            "total_assets": 100000.0,
            "positions": {},
        }

        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "REJECTED"

    def test_reject_single_stock_limit(self, risk_manager):
        """Test rejecting due to single stock position limit"""
        proposal = {
            "ticker": "600519",
            "action": "BUY",
            "quantity": 5000,  # 500000 value = 50% of assets
            "price": 100.0,
        }
        portfolio = {
            "cash": 600000.0,
            "total_assets": 1000000.0,
            "positions": {},
        }

        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "REJECTED"
        assert "position" in result["reason"].lower() or "30%" in result["reason"]

    def test_reject_daily_drawdown(self, risk_manager):
        """Test rejecting when daily drawdown exceeded"""
        proposal = {
            "ticker": "600519",
            "action": "BUY",
            "quantity": 100,
            "price": 100.0,
        }
        portfolio = {
            "cash": 50000.0,
            "total_assets": 98000.0,  # -2% from initial
            "initial_capital": 100000.0,
            "positions": {},
        }

        result = risk_manager.review(proposal, portfolio)

        assert result["decision"] == "REJECTED"
        assert "drawdown" in result["reason"].lower()
```

### Step 2: 运行测试确认失败

Run: `cd /Users/uc/Documents/AlphaMate/backend && python -m pytest tests/test_agents.py -v`
Expected: FAIL with "ModuleNotFoundError"

### Step 3: 创建 agents/researcher/__init__.py

```python
# backend/app/agents/researcher/__init__.py
"""Researcher agent module"""

from .agent import ResearcherAgent

__all__ = ["ResearcherAgent"]
```

### Step 4: 创建 agents/researcher/prompts.py

```python
# backend/app/agents/researcher/prompts.py
"""Prompts for Researcher Agent"""

FINANCIAL_COT_TEMPLATE = """你是一位专业的A股分析师。请严格按以下5个步骤进行分析：

## Step 1: 市场环境评估
分析当前大盘状态和板块轮动情况。
- 大盘趋势: 上涨/震荡/下跌
- 整体风险偏好: 激进/中性/保守

## Step 2: 个股基本面
评估目标股票的估值水平。
- 估值水平: PE/PB与行业对比
- 基本判断: 低估/合理/高估

## Step 3: 技术面分析
分析趋势和关键支撑阻力位。
- 趋势判断: 上涨/震荡/下跌
- 关键价位: 支撑位/阻力位

## Step 4: 情绪面分析
评估新闻情绪和资金动向。
- 新闻情绪: 正面/负面/中性
- 资金流向: 流入/流出/均衡

## Step 5: 综合决策
权衡多空因素，输出最终决策。
- 看多理由: (列出主要理由)
- 看空理由: (列出主要理由)
- 最终判断: BUY/SELL/HOLD
- 置信度: 0-1之间的数值

请以JSON格式输出你的分析结果：
```json
{{
  "action": "BUY" | "SELL" | "HOLD",
  "confidence": 0.0-1.0,
  "reasoning": ["理由1", "理由2", "理由3"],
  "analysis": {{
    "market_trend": "上涨/震荡/下跌",
    "fundamental": "低估/合理/高估",
    "technical": "看涨/看跌/中性",
    "sentiment": "正面/负面/中性"
  }}
}}
```
"""

RESEARCHER_SYSTEM_PROMPT = """你是AlphaMate的股票分析Agent，负责分析A股市场并给出交易建议。

你的职责是：
1. 分析提供的市场数据和新闻
2. 按照Financial CoT框架进行结构化分析
3. 输出明确的交易建议和置信度

重要规则：
- 必须以JSON格式输出结果
- 置信度必须在0-1之间
- 推理链至少包含2个步骤
- 如果信息不足，倾向于HOLD决策

{financial_cot}
"""


def build_researcher_prompt(
    ticker: str,
    market_data: dict,
    news_summary: str = "",
    position_context: str = "",
) -> str:
    """
    构建Researcher的完整Prompt

    Args:
        ticker: 股票代码
        market_data: 行情数据
        news_summary: 新闻摘要
        position_context: 持仓上下文

    Returns:
        完整的prompt字符串
    """
    user_prompt = f"""请分析股票 {ticker} 并给出交易建议。

## 当前行情数据
- 代码: {ticker}
- 最新价: {market_data.get('price', 'N/A')}
- 涨跌幅: {market_data.get('change_pct', 'N/A')}
- 成交量: {market_data.get('volume', 'N/A')}
- 最高: {market_data.get('high', 'N/A')}
- 最低: {market_data.get('low', 'N/A')}

## 新闻摘要
{news_summary if news_summary else '暂无新闻'}

## 当前持仓上下文
{position_context if position_context else '无持仓'}

请按照Financial CoT框架进行分析，并输出JSON格式的交易建议。
"""
    return user_prompt
```

### Step 5: 创建 agents/researcher/agent.py

```python
# backend/app/agents/researcher/agent.py
"""Researcher Agent - 股票分析Agent"""

import json
import logging
from typing import Any, Optional

from openai import AsyncOpenAI

from app.core.config import settings

from .prompts import FINANCIAL_COT_TEMPLATE, RESEARCHER_SYSTEM_PROMPT, build_researcher_prompt

logger = logging.getLogger(__name__)


class ResearcherAgent:
    """
    Researcher Agent

    使用DeepSeek-R1进行股票分析，输出交易建议
    """

    def __init__(
        self,
        llm_client: Optional[Any] = None,
        model: str = "deepseek-reasoner",  # DeepSeek-R1
    ):
        """
        初始化Researcher Agent

        Args:
            llm_client: LLM客户端 (用于测试注入)
            model: 模型名称
        """
        if llm_client is not None:
            self.client = llm_client
        else:
            self.client = AsyncOpenAI(
                api_key=settings.deepseek_api_key,
                base_url=settings.deepseek_base_url,
            )
        self.model = model
        self.system_prompt = RESEARCHER_SYSTEM_PROMPT.format(
            financial_cot=FINANCIAL_COT_TEMPLATE
        )

    async def analyze(self, context: dict[str, Any]) -> dict[str, Any]:
        """
        分析股票并返回交易决策

        Args:
            context: 分析上下文
                - ticker: 股票代码
                - market_data: 行情数据
                - news_summary: 新闻摘要 (可选)
                - position_context: 持仓上下文 (可选)

        Returns:
            决策结果:
                - action: BUY/SELL/HOLD
                - confidence: 置信度 (0-1)
                - reasoning: 推理链
                - analysis: 分析详情
        """
        ticker = context.get("ticker", "")
        market_data = context.get("market_data", {})
        news_summary = context.get("news_summary", "")
        position_context = context.get("position_context", "")

        user_prompt = build_researcher_prompt(
            ticker=ticker,
            market_data=market_data,
            news_summary=news_summary,
            position_context=position_context,
        )

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
                max_tokens=2000,
            )

            content = response.choices[0].message.content
            return self._parse_response(content, ticker)

        except Exception as e:
            logger.error(f"Researcher analysis error for {ticker}: {e}")
            return self._fallback_decision(ticker, str(e))

    def _parse_response(self, content: str, ticker: str) -> dict[str, Any]:
        """
        解析LLM响应

        Args:
            content: LLM输出内容
            ticker: 股票代码

        Returns:
            解析后的决策
        """
        try:
            # 尝试提取JSON
            json_start = content.find("{")
            json_end = content.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                json_str = content[json_start:json_end]
                result = json.loads(json_str)

                # 验证必要字段
                action = result.get("action", "HOLD").upper()
                if action not in ["BUY", "SELL", "HOLD"]:
                    action = "HOLD"

                confidence = float(result.get("confidence", 0))
                confidence = max(0, min(1, confidence))

                reasoning = result.get("reasoning", [])
                if not isinstance(reasoning, list):
                    reasoning = [str(reasoning)]
                if len(reasoning) < 2:
                    reasoning.append("基于综合分析得出结论")

                return {
                    "ticker": ticker,
                    "action": action,
                    "confidence": confidence,
                    "reasoning": reasoning,
                    "analysis": result.get("analysis", {}),
                    "raw_response": content,
                }

            # JSON解析失败
            logger.warning(f"Failed to parse JSON from response for {ticker}")
            return self._fallback_decision(ticker, "JSON解析失败")

        except json.JSONDecodeError as e:
            logger.warning(f"JSON decode error for {ticker}: {e}")
            return self._fallback_decision(ticker, f"JSON解析错误: {e}")

    def _fallback_decision(self, ticker: str, reason: str) -> dict[str, Any]:
        """
        回退决策 - LLM失败时返回HOLD

        Args:
            ticker: 股票代码
            reason: 回退原因

        Returns:
            HOLD决策
        """
        return {
            "ticker": ticker,
            "action": "HOLD",
            "confidence": 0,
            "reasoning": ["LLM调用或解析失败", reason, "自动回退HOLD"],
            "analysis": {},
            "is_fallback": True,
        }
```

### Step 6: 创建 agents/risk_manager.py

```python
# backend/app/agents/risk_manager.py
"""Risk Manager - 风控审核"""

import logging
from typing import Any

import yaml

from app.core.config import settings

logger = logging.getLogger(__name__)


class RiskManager:
    """
    风控管理器

    基于规则引擎审核交易提案，实现硬编码熔断规则
    """

    def __init__(self, config_path: str = None):
        """
        初始化风控管理器

        Args:
            config_path: 风控规则配置文件路径
        """
        self.config = self._load_config(config_path)

    def _load_config(self, config_path: str = None) -> dict[str, Any]:
        """加载风控配置"""
        if config_path is None:
            config_path = settings.config_dir / "risk_rules.yaml"

        try:
            with open(config_path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            logger.warning(f"Risk config not found: {config_path}, using defaults")
            return self._default_config()

    def _default_config(self) -> dict[str, Any]:
        """默认风控配置"""
        return {
            "position": {
                "single_stock_max_ratio": 0.30,
                "total_position_max_ratio": 0.90,
            },
            "trade": {
                "single_trade_max_ratio": 0.05,
            },
            "loss": {
                "daily_max_drawdown": 0.02,
            },
        }

    def review(
        self,
        proposal: dict[str, Any],
        portfolio: dict[str, Any],
    ) -> dict[str, Any]:
        """
        审核交易提案

        Args:
            proposal: 交易提案
                - ticker: 股票代码
                - action: BUY/SELL
                - quantity: 数量
                - price: 价格
            portfolio: 组合状态
                - cash: 现金
                - total_assets: 总资产
                - positions: 持仓字典
                - initial_capital: 初始资本 (可选)

        Returns:
            审核结果:
                - decision: APPROVED/REJECTED/MODIFIED
                - reason: 原因
                - modified_proposal: 修改后的提案 (如果是MODIFIED)
        """
        action = proposal.get("action", "").upper()
        quantity = proposal.get("quantity", 0)
        price = proposal.get("price", 0)
        ticker = proposal.get("ticker", "")

        trade_amount = quantity * price
        total_assets = portfolio.get("total_assets", 0)
        cash = portfolio.get("cash", 0)
        initial_capital = portfolio.get("initial_capital", total_assets)

        # 检查每日回撤
        drawdown_check = self._check_daily_drawdown(total_assets, initial_capital)
        if not drawdown_check["passed"]:
            return {
                "decision": "REJECTED",
                "reason": drawdown_check["reason"],
            }

        if action == "BUY":
            return self._review_buy(
                ticker, quantity, price, trade_amount,
                cash, total_assets, portfolio
            )
        elif action == "SELL":
            return self._review_sell(
                ticker, quantity, price, portfolio
            )
        else:
            return {
                "decision": "APPROVED",
                "reason": "HOLD决策，无需执行",
            }

    def _check_daily_drawdown(
        self,
        total_assets: float,
        initial_capital: float,
    ) -> dict[str, Any]:
        """检查每日回撤"""
        max_drawdown = self.config.get("loss", {}).get("daily_max_drawdown", 0.02)

        if initial_capital <= 0:
            return {"passed": True, "reason": ""}

        current_drawdown = (initial_capital - total_assets) / initial_capital

        if current_drawdown >= max_drawdown:
            return {
                "passed": False,
                "reason": f"Daily drawdown limit exceeded: {current_drawdown:.2%} >= {max_drawdown:.2%}",
            }

        return {"passed": True, "reason": ""}

    def _review_buy(
        self,
        ticker: str,
        quantity: int,
        price: float,
        trade_amount: float,
        cash: float,
        total_assets: float,
        portfolio: dict,
    ) -> dict[str, Any]:
        """审核买入"""
        position_config = self.config.get("position", {})
        trade_config = self.config.get("trade", {})

        # 1. 检查资金是否充足
        if trade_amount > cash:
            return {
                "decision": "REJECTED",
                "reason": f"Insufficient funds: need {trade_amount:.2f}, available {cash:.2f}",
            }

        # 2. 检查单笔交易限额
        single_trade_max = trade_config.get("single_trade_max_ratio", 0.05)
        if total_assets > 0 and trade_amount / total_assets > single_trade_max:
            return {
                "decision": "REJECTED",
                "reason": f"Single trade exceeds limit: {trade_amount/total_assets:.2%} > {single_trade_max:.2%}",
            }

        # 3. 检查单股仓位限制
        single_max = position_config.get("single_stock_max_ratio", 0.30)
        existing_value = self._get_position_value(ticker, portfolio)
        new_value = existing_value + trade_amount

        if total_assets > 0 and new_value / total_assets > single_max:
            return {
                "decision": "REJECTED",
                "reason": f"Single stock position would exceed 30% limit: {new_value/total_assets:.2%} > {single_max:.2%}",
            }

        # 4. 检查总仓位限制
        total_max = position_config.get("total_position_max_ratio", 0.90)
        total_position_value = self._get_total_position_value(portfolio) + trade_amount

        if total_assets > 0 and total_position_value / total_assets > total_max:
            return {
                "decision": "REJECTED",
                "reason": f"Total position would exceed 90% limit",
            }

        return {
            "decision": "APPROVED",
            "reason": "All risk checks passed",
        }

    def _review_sell(
        self,
        ticker: str,
        quantity: int,
        price: float,
        portfolio: dict,
    ) -> dict[str, Any]:
        """审核卖出"""
        positions = portfolio.get("positions", {})

        # 检查是否有持仓
        if ticker not in positions:
            return {
                "decision": "REJECTED",
                "reason": f"No position for {ticker}",
            }

        position = positions[ticker]
        available = position.get("available_quantity", position.get("quantity", 0))

        # 检查可卖数量
        if available < quantity:
            return {
                "decision": "REJECTED",
                "reason": f"Insufficient available quantity: {available} < {quantity}",
            }

        return {
            "decision": "APPROVED",
            "reason": "All risk checks passed",
        }

    def _get_position_value(self, ticker: str, portfolio: dict) -> float:
        """获取指定股票的持仓市值"""
        positions = portfolio.get("positions", {})
        if ticker not in positions:
            return 0.0
        pos = positions[ticker]
        return pos.get("market_value", pos.get("quantity", 0) * pos.get("current_price", 0))

    def _get_total_position_value(self, portfolio: dict) -> float:
        """获取总持仓市值"""
        positions = portfolio.get("positions", {})
        total = 0.0
        for pos in positions.values():
            total += pos.get("market_value", pos.get("quantity", 0) * pos.get("current_price", 0))
        return total
```

### Step 7: 运行测试验证通过

Run: `cd /Users/uc/Documents/AlphaMate/backend && python -m pytest tests/test_agents.py -v`
Expected: All tests PASS

### Step 8: Commit

```bash
git add backend/app/agents/researcher/ backend/app/agents/risk_manager.py backend/tests/test_agents.py
git commit -m "feat: add Researcher agent and Risk Manager"
```

---

## Task 7-16: 剩余任务概要

由于篇幅限制，以下任务提供概要结构。每个任务遵循相同的TDD模式：

### Task 7: API层

**Files:**
- `backend/app/api/portfolio.py` - 持仓API
- `backend/app/api/trades.py` - 交易API
- `backend/app/api/decisions.py` - 决策API
- `backend/app/api/quotes.py` - 行情API

**核心端点:**
- `GET /api/portfolio` - 获取持仓
- `GET /api/trades` - 交易记录
- `POST /api/trades` - 下单
- `GET /api/decisions` - 决策历史
- `POST /api/decisions/{id}/approve` - 人工确认

### Task 8: WebSocket实时推送

**Files:**
- `backend/app/websockets/realtime.py` - 实时推送
- `backend/app/services/event_bus.py` - 事件总线

**推送类型:**
- `quote` - 行情更新
- `decision` - 新决策
- `alert` - 风控告警
- `trade` - 成交通知

### Task 9: 前端基础设施

**Files:**
- `frontend/package.json`
- `frontend/src/app/layout.tsx`
- `frontend/src/app/page.tsx`
- `frontend/src/lib/api.ts`
- `frontend/src/lib/websocket.ts`
- `frontend/src/stores/portfolio.ts`
- `frontend/src/stores/decisions.ts`
- `frontend/src/components/ui/` - shadcn/ui组件

### Task 10-15: 前端模块

每个模块包含:
1. Zustand store
2. React组件
3. 与后端API/WebSocket集成

**模块列表:**
- Task 10: 持仓与盈亏
- Task 11: AI决策面板
- Task 12: 实时行情
- Task 13: 交易记录
- Task 14: 新闻列表
- Task 15: 风控状态

### Task 16: 集成测试与验收

**验收标准:**
1. 能稳定获取分钟K线 ✓
2. Agent能输出决策 ✓
3. 完整交易流程 (买入→持有→卖出) ✓
4. T+1规则正确 ✓
5. Dashboard能看到持仓和行情实时变化 ✓

---

## 执行检查点

完成每个Task后，运行以下命令验证:

```bash
# 后端测试
cd /Users/uc/Documents/AlphaMate/backend
python -m pytest tests/ -v --cov=app

# 前端测试 (Task 9+)
cd /Users/uc/Documents/AlphaMate/frontend
npm test

# 启动开发服务器
# 后端
cd /Users/uc/Documents/AlphaMate/backend
uvicorn app.main:app --reload --port 8000

# 前端
cd /Users/uc/Documents/AlphaMate/frontend
npm run dev
```

---

## 依赖关系图

```
Task 1 (基础设施)
    ↓
Task 2 (数据模型) ──→ Task 3 (AkShare)
    ↓                      ↓
Task 4 (交易引擎) ←────────┘
    ↓
Task 5 (工作记忆)
    ↓
Task 6 (Agent决策)
    ↓
Task 7 (API层) ──→ Task 8 (WebSocket)
    ↓                   ↓
Task 9 (前端基础) ←─────┘
    ↓
Tasks 10-15 (前端模块) [可并行]
    ↓
Task 16 (集成测试)
```
