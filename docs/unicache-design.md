# UniCache 三级缓存架构设计

## 概述

UniCache 是 AlphaMate 的统一缓存抽象层，采用三级缓存架构来优化股票数据的访问性能和可靠性。

## 架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                      UniCache 抽象层                             │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │  get(key) → L1 → L2 → L3 → API                            │  │
│  │  set(key, value) → Write-through to all tiers             │  │
│  │  refresh(key) → Force API fetch, update all tiers         │  │
│  └───────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                    │              │              │
                    ▼              ▼              ▼
             ┌──────────┐   ┌──────────┐   ┌──────────┐
             │ L1 Memory│   │ L2 Redis │   │ L3 SQLite│
             │ TTL: 10m │   │ TTL: 1h  │   │  永久    │
             └──────────┘   └──────────┘   └──────────┘
```

## 缓存层级

### L1: 内存缓存 (Memory)

| 属性 | 值 |
|------|-----|
| 存储方式 | Python dict (类级别共享) |
| TTL | 10 分钟 (交易时间 30 秒) |
| 特点 | 最快访问速度，进程内共享 |
| 失效策略 | TTL 过期自动失效 |

### L2: Redis 缓存

| 属性 | 值 |
|------|-----|
| 存储方式 | Redis String/Hash |
| TTL | 1 小时 |
| Key 格式 | `alphamate:{type}:{key}` |
| 特点 | 分布式共享，多进程/实例可用 |

### L3: SQLite 持久化

| 属性 | 值 |
|------|-----|
| 存储方式 | SQLite 表 |
| TTL | 永久存储 |
| 表名 | `stock_quotes`, `stock_info`, `stock_klines` |
| 特点 | 重启后数据仍然可用，作为最终 fallback |

## 数据类型

### 1. 实时行情 (QuoteData)

```python
@dataclass
class QuoteData:
    ticker: str           # 股票代码
    name: str | None      # 股票名称
    price: float          # 最新价
    open: float           # 开盘价
    high: float           # 最高价
    low: float            # 最低价
    pre_close: float      # 昨收价
    volume: float         # 成交量
    amount: float         # 成交额
    change_pct: float     # 涨跌幅
    change_amount: float  # 涨跌额
    turnover_rate: float | None  # 换手率
    limit_up: float       # 涨停价
    limit_down: float     # 跌停价
    pe_ratio: float | None       # 市盈率
    pb_ratio: float | None       # 市净率
    market_cap: float | None     # 总市值
    timestamp: datetime   # 数据时间
```

**缓存策略：**
- 交易时间: L1 TTL=30s, 优先 API
- 非交易时间: L1 TTL=10min, 优先 L3

### 2. K线数据 (KlineData)

```python
@dataclass
class KlineData:
    ticker: str      # 股票代码
    period: str      # 周期 (daily/weekly/monthly)
    date: str        # 日期 YYYY-MM-DD
    open: float      # 开盘价
    close: float     # 收盘价
    high: float      # 最高价
    low: float       # 最低价
    volume: float    # 成交量
    amount: float    # 成交额
    change_pct: float  # 涨跌幅
```

**缓存策略：**
- L1 TTL: 1 小时
- L2 TTL: 24 小时
- 始终优先 L3 (历史数据很少变化)

### 3. 股票基本信息 (StockInfoData)

```python
@dataclass
class StockInfoData:
    ticker: str           # 股票代码
    name: str             # 股票名称
    industry: str | None  # 所属行业
    updated_at: datetime  # 更新时间
```

**缓存策略：**
- L1 TTL: 24 小时
- L2 TTL: 1 周
- 始终优先 L3 (静态数据)

## 交易时间感知

### A股交易时间

| 时段 | 时间 |
|------|------|
| 上午 | 09:30 - 11:30 |
| 下午 | 13:00 - 15:00 |
| 休市 | 周末及法定节假日 |

### 缓存行为差异

| 场景 | 查询顺序 | L1 TTL | 刷新间隔 |
|------|---------|--------|---------|
| 交易时间 | L1 → L2 → API → L3(fallback) | 30秒 | 30秒 |
| 非交易时间 | L1 → L2 → **L3** → API | 10分钟 | 10分钟 |

## 核心接口

### UniCache 抽象类

```python
class UniCache(ABC, Generic[T]):
    """三级缓存抽象基类"""

    L1_TTL_SECONDS: int = 600   # 10分钟
    L2_TTL_SECONDS: int = 3600  # 1小时

    @abstractmethod
    async def get(self, key: str) -> Optional[CacheEntry[T]]:
        """获取缓存值，按 L1→L2→L3→API 顺序查找"""
        pass

    @abstractmethod
    async def get_batch(self, keys: list[str]) -> dict[str, CacheEntry[T]]:
        """批量获取，优化多个 key 的查询"""
        pass

    @abstractmethod
    async def set(self, key: str, value: T, write_through: bool = True) -> None:
        """设置缓存值，write_through=True 时写入所有层级"""
        pass

    @abstractmethod
    async def refresh(self, key: str) -> Optional[CacheEntry[T]]:
        """强制刷新，跳过缓存直接从 API 获取"""
        pass

    @abstractmethod
    async def invalidate(self, key: str) -> None:
        """失效指定 key 的所有层级缓存"""
        pass
```

### CacheEntry 数据结构

```python
@dataclass
class CacheEntry(Generic[T]):
    key: str           # 缓存键
    value: T           # 缓存值
    created_at: datetime   # 创建时间
    updated_at: datetime   # 更新时间
    ttl_seconds: int   # TTL 秒数
    source: str        # 数据来源: 'l1', 'l2', 'l3', 'api'
```

## 数据库模型

### stock_quotes 表

```sql
CREATE TABLE stock_quotes (
    ticker VARCHAR(20) PRIMARY KEY,
    name VARCHAR(100),
    price FLOAT NOT NULL,
    open FLOAT NOT NULL,
    high FLOAT NOT NULL,
    low FLOAT NOT NULL,
    pre_close FLOAT NOT NULL,
    volume FLOAT DEFAULT 0,
    amount FLOAT DEFAULT 0,
    change_pct FLOAT DEFAULT 0,
    change_amount FLOAT DEFAULT 0,
    turnover_rate FLOAT,
    limit_up FLOAT NOT NULL,
    limit_down FLOAT NOT NULL,
    pe_ratio FLOAT,
    pb_ratio FLOAT,
    market_cap FLOAT,
    quote_time DATETIME NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

### stock_info 表

```sql
CREATE TABLE stock_info (
    ticker VARCHAR(20) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    industry VARCHAR(100),
    extra_data JSON,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

### stock_klines 表

```sql
CREATE TABLE stock_klines (
    ticker VARCHAR(20) NOT NULL,
    period VARCHAR(10) NOT NULL,  -- daily/weekly/monthly
    date VARCHAR(10) NOT NULL,    -- YYYY-MM-DD
    open FLOAT NOT NULL,
    close FLOAT NOT NULL,
    high FLOAT NOT NULL,
    low FLOAT NOT NULL,
    volume FLOAT NOT NULL,
    amount FLOAT NOT NULL,
    change_pct FLOAT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (ticker, period, date)
);

CREATE INDEX ix_klines_ticker_period ON stock_klines(ticker, period);
CREATE INDEX ix_klines_ticker_date ON stock_klines(ticker, date);
```

## 文件结构

```
backend/app/services/cache/
├── __init__.py              # 模块导出
├── unicache.py              # UniCache 抽象类 + CacheEntry
├── trading_time.py          # ATradingTimeChecker 交易时间检查
├── quote_cache.py           # QuoteCache 实时行情缓存
├── kline_cache.py           # KlineCache K线数据缓存
├── stock_info_cache.py      # StockInfoCache 基本信息缓存
├── cache_manager.py         # CacheManager 单例管理器
└── watchlist_refresher.py   # WatchlistRefresher 定时刷新
```

## 使用示例

### 获取单只股票行情

```python
from app.services.cache.cache_manager import get_cache_manager

cache_manager = get_cache_manager()
entry = await cache_manager.quote_cache.get("000001.SZ")

if entry:
    print(f"股票: {entry.value.name}")
    print(f"价格: {entry.value.price}")
    print(f"来源: {entry.source}")  # 'l1', 'l2', 'l3', 'api'
```

### 批量获取行情

```python
tickers = ["000001.SZ", "600519.SH", "300750.SZ"]
entries = await cache_manager.quote_cache.get_batch(tickers)

for ticker, entry in entries.items():
    if entry:
        print(f"{ticker}: {entry.value.price}")
```

### 强制刷新

```python
# 跳过缓存，强制从 API 获取最新数据
entry = await cache_manager.quote_cache.refresh("000001.SZ")
```

## 性能指标

| 操作 | L1 命中 | L2 命中 | L3 命中 | API 调用 |
|------|---------|---------|---------|----------|
| 延迟 | <1ms | ~5ms | ~10ms | ~500ms-5s |
| 命中率目标 | 80% | 15% | 4% | 1% |

## 监控指标

建议监控以下指标：

- `cache_hit_total{tier="l1|l2|l3"}` - 各层级命中次数
- `cache_miss_total` - 缓存未命中次数
- `api_fetch_duration_seconds` - API 调用耗时
- `cache_size{tier="l1|l2"}` - 缓存大小
- `cache_eviction_total` - 缓存淘汰次数
