# AlphaMate API 文档

本文档详细描述 AlphaMate 后端提供的所有 API 接口。

## 基础信息

| 项目 | 值 |
|------|-----|
| Base URL | `http://localhost:8000` |
| API 文档 (Swagger) | `http://localhost:8000/docs` |
| API 文档 (ReDoc) | `http://localhost:8000/redoc` |
| WebSocket | `ws://localhost:8000/ws/realtime` |
| 内容类型 | `application/json` |

## API 端点总览

### 系统端点
| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/` | 应用信息 |
| GET | `/health` | 健康检查 |

### 认证 API 🔐
| 方法 | 端点 | 说明 | 认证 |
|------|------|------|------|
| POST | `/api/auth/register` | 用户注册 | 否 |
| POST | `/api/auth/login` | 用户登录 | 否 |
| GET | `/api/auth/me` | 获取当前用户 | 是 |
| POST | `/api/auth/logout` | 用户登出 | 是 |

### 自选股 API 🔐
| 方法 | 端点 | 说明 | 认证 |
|------|------|------|------|
| GET | `/api/watchlist` | 获取自选列表 | 是 |
| POST | `/api/watchlist` | 添加自选股 | 是 |
| PUT | `/api/watchlist/{ticker}` | 更新自选股 | 是 |
| DELETE | `/api/watchlist/{ticker}` | 删除自选股 | 是 |

### 投资组合 API
| 方法 | 端点 | 说明 | 认证 |
|------|------|------|------|
| GET | `/api/portfolio` | 获取投资组合 | 可选 |
| GET | `/api/portfolio/history` | 获取历史曲线 | 可选 |

### 交易 API
| 方法 | 端点 | 说明 | 认证 |
|------|------|------|------|
| GET | `/api/trades` | 获取交易列表 | 可选 |
| GET | `/api/trades/{id}` | 获取交易详情 | 可选 |
| POST | `/api/trades` | 创建交易 | 可选 |

### 决策 API
| 方法 | 端点 | 说明 | 认证 |
|------|------|------|------|
| GET | `/api/decisions` | 获取决策列表 | 可选 |
| GET | `/api/decisions/{id}` | 获取决策详情 | 可选 |
| POST | `/api/decisions/analyze` | 触发 AI 分析 | 可选 |
| POST | `/api/decisions/{id}/approve` | 批准决策 | 可选 |
| POST | `/api/decisions/{id}/reject` | 拒绝决策 | 可选 |

### 行情 API
| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/api/quotes/{ticker}` | 获取单只行情 |
| GET | `/api/quotes/{ticker}/klines` | 获取 K 线数据 |
| POST | `/api/quotes/batch` | 批量获取行情 |

### WebSocket API
| 方法 | 端点 | 说明 |
|------|------|------|
| WS | `/ws/realtime` | 实时推送连接 |
| GET | `/ws/realtime/status` | 连接状态 |
| GET | `/ws/realtime/event-types` | 事件类型列表 |

> **认证说明**:
> - 🔐 标记的 API 需要认证
> - "可选" 表示支持认证但非必须，认证后返回用户专属数据
> - 未认证时使用全局模拟器数据 (Phase 1 兼容)

---

## 系统端点

### GET / - 应用信息

获取应用基本信息。

**请求示例:**
```bash
curl http://localhost:8000/
```

**响应示例:**
```json
{
    "name": "AlphaMate",
    "version": "0.1.0",
    "description": "AI Trading Assistant for China A-shares",
    "docs": "/docs"
}
```

---

### GET /health - 健康检查

检查服务健康状态。

**请求示例:**
```bash
curl http://localhost:8000/health
```

**响应示例:**
```json
{
    "status": "healthy"
}
```

---

## 认证 API 🔐

认证使用 JWT (JSON Web Token) Bearer Token 方式。登录成功后获取 token，后续请求在 Header 中携带 `Authorization: Bearer <token>`。

### POST /api/auth/register - 用户注册

注册新用户账号。

**请求体:**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| username | string | 是 | 用户名 (唯一) |
| email | string | 是 | 邮箱 (唯一) |
| password | string | 是 | 密码 (最少6位) |

**请求示例:**
```bash
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "username": "trader1",
    "email": "trader1@example.com",
    "password": "secure123"
  }'
```

**成功响应 (HTTP 201):**
```json
{
    "id": 1,
    "username": "trader1",
    "email": "trader1@example.com",
    "full_name": null,
    "is_active": true,
    "initial_capital": 100000.0,
    "cash": 100000.0,
    "created_at": "2026-01-22T10:00:00.000000"
}
```

**错误响应 (HTTP 400):**
```json
{
    "detail": "Username already registered"
}
```

```json
{
    "detail": "Email already registered"
}
```

**错误响应 (HTTP 422 - 密码太短):**
```json
{
    "detail": [
        {
            "type": "value_error",
            "loc": ["body", "password"],
            "msg": "Value error, Password must be at least 6 characters"
        }
    ]
}
```

---

### POST /api/auth/login - 用户登录

用户登录获取访问令牌。使用 OAuth2 密码流 (表单数据)。

**请求体 (form-data):**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| username | string | 是 | 用户名 |
| password | string | 是 | 密码 |

**请求示例:**
```bash
curl -X POST http://localhost:8000/api/auth/login \
  -d "username=trader1&password=secure123"
```

**成功响应:**
```json
{
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "token_type": "bearer",
    "user": {
        "id": 1,
        "username": "trader1",
        "email": "trader1@example.com",
        "full_name": "张三",
        "is_active": true,
        "initial_capital": 100000.0,
        "cash": 100000.0,
        "created_at": "2026-01-22T10:00:00.000000"
    }
}
```

**错误响应 (HTTP 401):**
```json
{
    "detail": "Incorrect username or password"
}
```

**错误响应 (HTTP 403):**
```json
{
    "detail": "User account is disabled"
}
```

---

### GET /api/auth/me - 获取当前用户

获取当前登录用户信息。

**请求头:**
```
Authorization: Bearer <access_token>
```

**请求示例:**
```bash
curl http://localhost:8000/api/auth/me \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
```

**成功响应:**
```json
{
    "id": 1,
    "username": "trader1",
    "email": "trader1@example.com",
    "full_name": "张三",
    "is_active": true,
    "initial_capital": 100000.0,
    "cash": 95000.0,
    "created_at": "2026-01-22T10:00:00.000000"
}
```

**错误响应 (HTTP 401):**
```json
{
    "detail": "Could not validate credentials"
}
```

---

### POST /api/auth/logout - 用户登出

用户登出 (客户端需自行删除 token)。

**请求头:**
```
Authorization: Bearer <access_token>
```

**请求示例:**
```bash
curl -X POST http://localhost:8000/api/auth/logout \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
```

**成功响应:**
```json
{
    "message": "Successfully logged out"
}
```

---

## 自选股 API 🔐

自选股 (Watchlist) API 用于管理用户关注的股票列表。所有端点需要认证。

自选股列表中的股票将作为 AI 决策分析的股票池，当调用 `/api/decisions/analyze` 时不指定 ticker，系统将分析用户自选股中的所有股票。

### GET /api/watchlist - 获取自选列表

获取当前用户的自选股列表。

**请求头:**
```
Authorization: Bearer <access_token>
```

**请求示例:**
```bash
curl http://localhost:8000/api/watchlist \
  -H "Authorization: Bearer <token>"
```

**响应字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| items | array | 自选股列表 |
| total | int | 总数量 |

**自选股项字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 自选股ID |
| ticker | string | 股票代码 |
| name | string | 股票名称 |
| notes | string | 用户备注 |
| alert_enabled | bool | 是否启用价格提醒 |
| alert_price_upper | float | 价格上限提醒 |
| alert_price_lower | float | 价格下限提醒 |
| price | float | 当前价格 (可选) |
| change_pct | float | 涨跌幅 (可选) |

**响应示例:**
```json
{
    "items": [
        {
            "id": 1,
            "ticker": "000001.SZ",
            "name": "平安银行",
            "notes": "银行龙头，长期持有",
            "alert_enabled": true,
            "alert_price_upper": 12.0,
            "alert_price_lower": 9.0,
            "price": 10.50,
            "change_pct": 1.45
        },
        {
            "id": 2,
            "ticker": "600519.SH",
            "name": "贵州茅台",
            "notes": null,
            "alert_enabled": false,
            "alert_price_upper": null,
            "alert_price_lower": null,
            "price": 1850.0,
            "change_pct": -0.32
        }
    ],
    "total": 2
}
```

---

### POST /api/watchlist - 添加自选股

添加股票到自选列表。

**请求头:**
```
Authorization: Bearer <access_token>
```

**请求体:**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| ticker | string | 是 | 股票代码 |
| notes | string | 否 | 用户备注 |

**请求示例:**
```bash
curl -X POST http://localhost:8000/api/watchlist \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "ticker": "000001.SZ",
    "notes": "银行龙头，长期持有"
  }'
```

**成功响应 (HTTP 201):**
```json
{
    "id": 1,
    "ticker": "000001.SZ",
    "name": null,
    "notes": "银行龙头，长期持有",
    "alert_enabled": false,
    "alert_price_upper": null,
    "alert_price_lower": null,
    "price": null,
    "change_pct": null
}
```

**错误响应 (HTTP 400):**
```json
{
    "detail": "Stock 000001.SZ already in watchlist"
}
```

---

### PUT /api/watchlist/{ticker} - 更新自选股

更新自选股的备注或价格提醒设置。

**路径参数:**

| 参数 | 类型 | 说明 |
|------|------|------|
| ticker | string | 股票代码 |

**请求头:**
```
Authorization: Bearer <access_token>
```

**请求体:**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| notes | string | 否 | 用户备注 |
| alert_enabled | bool | 否 | 是否启用价格提醒 |
| alert_price_upper | float | 否 | 价格上限提醒 |
| alert_price_lower | float | 否 | 价格下限提醒 |

**请求示例:**
```bash
curl -X PUT http://localhost:8000/api/watchlist/000001.SZ \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "notes": "等待突破",
    "alert_enabled": true,
    "alert_price_upper": 12.0,
    "alert_price_lower": 9.0
  }'
```

**成功响应:**
```json
{
    "id": 1,
    "ticker": "000001.SZ",
    "name": null,
    "notes": "等待突破",
    "alert_enabled": true,
    "alert_price_upper": 12.0,
    "alert_price_lower": 9.0,
    "price": null,
    "change_pct": null
}
```

**错误响应 (HTTP 404):**
```json
{
    "detail": "Stock 000001.SZ not in watchlist"
}
```

---

### DELETE /api/watchlist/{ticker} - 删除自选股

从自选列表中移除股票。

**路径参数:**

| 参数 | 类型 | 说明 |
|------|------|------|
| ticker | string | 股票代码 |

**请求头:**
```
Authorization: Bearer <access_token>
```

**请求示例:**
```bash
curl -X DELETE http://localhost:8000/api/watchlist/000001.SZ \
  -H "Authorization: Bearer <token>"
```

**成功响应:**
```json
{
    "message": "Removed 000001.SZ from watchlist"
}
```

**错误响应 (HTTP 404):**
```json
{
    "detail": "Stock 000001.SZ not in watchlist"
}
```

---

## 投资组合 API

> **认证说明**: 支持可选认证。认证后返回用户专属持仓数据，未认证返回全局模拟器数据。

### GET /api/portfolio - 获取投资组合

获取当前投资组合摘要和持仓列表。

**请求头 (可选):**
```
Authorization: Bearer <access_token>
```

**请求示例:**
```bash
# 未认证 - 返回全局模拟器数据
curl http://localhost:8000/api/portfolio

# 已认证 - 返回用户专属数据
curl http://localhost:8000/api/portfolio \
  -H "Authorization: Bearer <token>"
```

**响应字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| cash | float | 可用现金 |
| total_assets | float | 总资产 |
| total_profit_loss | float | 总盈亏金额 |
| total_profit_loss_pct | float | 总盈亏百分比 |
| position_count | int | 持仓数量 |
| positions | array | 持仓列表 |

**持仓字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| ticker | string | 股票代码 |
| name | string | 股票名称 |
| quantity | int | 持有数量 |
| available_quantity | int | 可卖数量 (T+1) |
| cost_price | float | 成本价 |
| current_price | float | 当前价 |
| cost_amount | float | 成本金额 |
| market_value | float | 市值 |
| profit_loss | float | 盈亏金额 |
| profit_loss_pct | float | 盈亏百分比 |

**响应示例:**
```json
{
    "cash": 98994.99,
    "total_assets": 99994.99,
    "total_profit_loss": -5.01,
    "total_profit_loss_pct": -0.01,
    "position_count": 1,
    "positions": [
        {
            "ticker": "000001.SZ",
            "name": "",
            "quantity": 100,
            "available_quantity": 0,
            "cost_price": 10.05,
            "current_price": 10.0,
            "cost_amount": 1005.01,
            "market_value": 1000.0,
            "profit_loss": -5.01,
            "profit_loss_pct": -0.5
        }
    ]
}
```

---

### GET /api/portfolio/history - 获取历史曲线

获取投资组合历史净值数据。

**请求参数:**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| days | int | 否 | 30 | 历史天数 |

**请求示例:**
```bash
# 默认30天
curl http://localhost:8000/api/portfolio/history

# 指定天数
curl http://localhost:8000/api/portfolio/history?days=7
```

**响应字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| history | array | 历史数据点列表 |

**历史数据点字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| date | string | 日期 (YYYY-MM-DD) |
| total_assets | float | 当日总资产 |
| profit_loss | float | 当日盈亏 |
| profit_loss_pct | float | 当日盈亏百分比 |

**响应示例:**
```json
{
    "history": [
        {
            "date": "2026-01-20",
            "total_assets": 96000,
            "profit_loss": -4000,
            "profit_loss_pct": -4.0
        },
        {
            "date": "2026-01-21",
            "total_assets": 99994.99,
            "profit_loss": -5.01,
            "profit_loss_pct": -0.01
        }
    ]
}
```

---

## 交易 API

> **认证说明**: 支持可选认证。认证后返回用户专属交易记录，未认证返回全局模拟器数据。

### GET /api/trades - 获取交易列表

获取交易记录列表。

**请求头 (可选):**
```
Authorization: Bearer <access_token>
```

**请求参数:**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| limit | int | 否 | 50 | 返回数量限制 |

**请求示例:**
```bash
curl http://localhost:8000/api/trades
curl http://localhost:8000/api/trades?limit=10
```

**响应字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| trades | array | 交易记录列表 |

**交易记录字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 交易ID |
| ticker | string | 股票代码 |
| direction | string | 方向: BUY/SELL |
| quantity | int | 交易数量 |
| price | float | 成交价格 |
| amount | float | 成交金额 |
| commission | float | 佣金 |
| stamp_duty | float | 印花税 (仅卖出) |
| total_cost | float | 总成本 |
| trade_date | string | 交易日期 |
| created_at | string | 创建时间 |

**响应示例:**
```json
{
    "trades": [
        {
            "id": 1,
            "ticker": "000001.SZ",
            "direction": "BUY",
            "quantity": 100,
            "price": 10.0,
            "amount": 1000.0,
            "commission": 5.0,
            "stamp_duty": 0.0,
            "total_cost": 5.01,
            "trade_date": "2026-01-21",
            "created_at": "2026-01-21T14:54:21.032452"
        }
    ]
}
```

---

### GET /api/trades/{id} - 获取交易详情

获取单条交易记录详情。

**路径参数:**

| 参数 | 类型 | 说明 |
|------|------|------|
| id | int | 交易ID |

**请求示例:**
```bash
curl http://localhost:8000/api/trades/1
```

**响应示例:**
```json
{
    "id": 1,
    "ticker": "000001.SZ",
    "direction": "BUY",
    "quantity": 100,
    "price": 10.0,
    "amount": 1000.0,
    "commission": 5.0,
    "stamp_duty": 0.0,
    "total_cost": 5.01,
    "trade_date": "2026-01-21",
    "created_at": "2026-01-21T14:54:21.032452"
}
```

**错误响应:**
```json
{
    "detail": "Trade 999 not found"
}
```

---

### POST /api/trades - 创建交易

创建新的交易订单。系统会自动进行风控检查。

**请求体:**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| ticker | string | 是 | 股票代码 |
| direction | string | 是 | 方向: BUY/SELL |
| quantity | int | 是 | 交易数量 (必须为100的倍数) |
| price | float | 是 | 交易价格 |

**请求示例:**
```bash
curl -X POST http://localhost:8000/api/trades \
  -H "Content-Type: application/json" \
  -d '{
    "ticker": "000001.SZ",
    "direction": "BUY",
    "quantity": 100,
    "price": 10.0
  }'
```

**成功响应:**
```json
{
    "success": true,
    "trade_id": 1,
    "ticker": "000001.SZ",
    "direction": "BUY",
    "quantity": 100,
    "price": 10.0,
    "amount": 1000.0,
    "cost": 5.01,
    "cash_after": 98994.99,
    "pnl": null
}
```

**风控拒绝响应 (HTTP 400):**
```json
{
    "detail": {
        "error": "Risk control rejected",
        "reason": "Single trade exceeds 5% limit"
    }
}
```

**风控规则:**

| 规则 | 阈值 | 说明 |
|------|------|------|
| 单笔交易上限 | 总资产 5% | 单笔交易金额不得超过总资产的5% |
| 单只股票仓位 | 30% | 单只股票持仓不得超过总资产的30% |
| 总仓位上限 | 90% | 总持仓不得超过总资产的90% |
| 单日亏损限额 | 净值回撤 2% | 触发强制平仓 |

---

## 决策 API

> **认证说明**: 支持可选认证。认证后返回用户专属决策记录，未认证返回全局模拟器数据。
>
> **自选股集成**: 认证后调用 `/api/decisions/analyze` 时不指定 ticker，系统将分析用户自选股列表中的所有股票。

### GET /api/decisions - 获取决策列表

获取 AI 决策历史记录。

**请求头 (可选):**
```
Authorization: Bearer <access_token>
```

**请求参数:**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| limit | int | 否 | 50 | 返回数量限制 |

**请求示例:**
```bash
curl http://localhost:8000/api/decisions
curl http://localhost:8000/api/decisions?limit=10
```

**响应字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| decisions | array | 决策记录列表 |

**决策记录字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 决策ID |
| ticker | string | 股票代码 |
| action | string | 建议操作: BUY/SELL/HOLD |
| confidence | float | 置信度 (0-1) |
| reasoning | string | 决策理由 |
| analysis | object | 详细分析 |
| proposal | object | 交易提案 (可为null) |
| risk_review | object | 风控审核结果 |
| status | string | 状态: pending/approved/rejected |
| created_at | string | 创建时间 |

**响应示例:**
```json
{
    "decisions": [
        {
            "id": 1,
            "ticker": "000001.SZ",
            "action": "BUY",
            "confidence": 0.75,
            "reasoning": "技术指标显示超卖，估值处于合理区间",
            "analysis": {
                "technical": "RSI 处于超卖区域",
                "fundamental": "PE 估值低于行业平均"
            },
            "proposal": {
                "ticker": "000001.SZ",
                "action": "BUY",
                "quantity": 100,
                "price": 10.0
            },
            "risk_review": {
                "decision": "APPROVED",
                "reason": "符合风控要求"
            },
            "status": "pending",
            "created_at": "2026-01-21T15:30:00.000000"
        }
    ]
}
```

---

### GET /api/decisions/{id} - 获取决策详情

获取单条决策记录的完整详情。

**路径参数:**

| 参数 | 类型 | 说明 |
|------|------|------|
| id | int | 决策ID |

**请求示例:**
```bash
curl http://localhost:8000/api/decisions/1
```

**响应示例:**
```json
{
    "id": 1,
    "ticker": "000001.SZ",
    "action": "BUY",
    "confidence": 0.75,
    "reasoning": "技术指标显示超卖，估值处于合理区间",
    "analysis": {
        "technical": "RSI 处于超卖区域",
        "fundamental": "PE 估值低于行业平均"
    },
    "proposal": {
        "ticker": "000001.SZ",
        "action": "BUY",
        "quantity": 100,
        "price": 10.0
    },
    "risk_review": {
        "decision": "APPROVED",
        "reason": "符合风控要求"
    },
    "status": "pending",
    "market_data": {
        "price": 10.0,
        "change_pct": 1.5
    },
    "created_at": "2026-01-21T15:30:00.000000"
}
```

**错误响应:**
```json
{
    "detail": "Decision 999 not found"
}
```

---

### POST /api/decisions/analyze - 触发 AI 分析

触发对指定股票或自选股列表的 AI 分析，生成交易建议。

**请求头 (可选):**
```
Authorization: Bearer <access_token>
```

**请求参数:**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| ticker | string | 可选 | 股票代码 (Query参数)，不指定时分析自选股 |

> **注意**: 认证后不指定 ticker 参数时，系统将分析用户自选股列表中的所有股票。

**请求示例:**
```bash
# 分析指定股票
curl -X POST "http://localhost:8000/api/decisions/analyze?ticker=000001.SZ"

# 分析自选股列表 (需认证)
curl -X POST "http://localhost:8000/api/decisions/analyze" \
  -H "Authorization: Bearer <token>"
```

**处理流程:**
1. 确定分析股票: 指定 ticker 或用户自选股列表
2. 获取股票实时行情
3. 获取当前持仓上下文
4. 调用 ResearcherAgent 进行分析
5. 风控审核
6. 保存决策记录 (认证后关联用户)

**响应字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| decision_id | int | 决策ID |
| ticker | string | 股票代码 |
| action | string | 建议操作 |
| confidence | float | 置信度 |
| reasoning | string | 决策理由 |
| proposal | object | 交易提案 |
| risk_review | object | 风控审核结果 |
| status | string | 决策状态 |

**响应示例:**
```json
{
    "decision_id": 1,
    "ticker": "000001.SZ",
    "action": "BUY",
    "confidence": 0.75,
    "reasoning": "技术指标显示超卖，估值处于合理区间",
    "proposal": {
        "ticker": "000001.SZ",
        "action": "BUY",
        "quantity": 100,
        "price": 10.0
    },
    "risk_review": {
        "decision": "APPROVED",
        "reason": "符合风控要求"
    },
    "status": "pending"
}
```

**错误响应:**
```json
{
    "detail": "Failed to fetch quote for INVALID"
}
```

---

### POST /api/decisions/{id}/approve - 批准决策

手动批准并执行 AI 决策。

**路径参数:**

| 参数 | 类型 | 说明 |
|------|------|------|
| id | int | 决策ID |

**请求示例:**
```bash
curl -X POST http://localhost:8000/api/decisions/1/approve
```

**成功响应:**
```json
{
    "success": true,
    "decision_id": 1,
    "trade_id": 2,
    "result": {
        "success": true,
        "trade_id": 2,
        "ticker": "000001.SZ",
        "direction": "BUY",
        "quantity": 100,
        "price": 10.0,
        "amount": 1000.0,
        "cost": 5.01,
        "cash_after": 97989.98
    }
}
```

**错误响应:**

决策不存在:
```json
{
    "detail": "Decision 999 not found"
}
```

决策已处理:
```json
{
    "detail": "Decision already approved"
}
```

执行失败:
```json
{
    "detail": {
        "error": "Execution failed",
        "reason": "Insufficient cash"
    }
}
```

---

### POST /api/decisions/{id}/reject - 拒绝决策

手动拒绝 AI 决策。

**路径参数:**

| 参数 | 类型 | 说明 |
|------|------|------|
| id | int | 决策ID |

**请求示例:**
```bash
curl -X POST http://localhost:8000/api/decisions/1/reject
```

**成功响应:**
```json
{
    "success": true,
    "decision_id": 1,
    "status": "rejected"
}
```

**错误响应:**

决策不存在:
```json
{
    "detail": "Decision 999 not found"
}
```

决策已处理:
```json
{
    "detail": "Decision already rejected"
}
```

---

## 行情 API

### GET /api/quotes/{ticker} - 获取单只行情

获取指定股票的实时行情。

**路径参数:**

| 参数 | 类型 | 说明 |
|------|------|------|
| ticker | string | 股票代码 |

**请求示例:**
```bash
curl http://localhost:8000/api/quotes/000001.SZ
```

**响应字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| ticker | string | 股票代码 |
| name | string | 股票名称 |
| price | float | 最新价 |
| open | float | 开盘价 |
| high | float | 最高价 |
| low | float | 最低价 |
| close | float | 昨收价 |
| volume | int | 成交量 (股) |
| amount | float | 成交额 (元) |
| change | float | 涨跌额 |
| change_pct | float | 涨跌幅 (%) |
| limit_up | float | 涨停价 |
| limit_down | float | 跌停价 |
| timestamp | string | 行情时间 |

**响应示例:**
```json
{
    "ticker": "000001.SZ",
    "name": "平安银行",
    "price": 10.50,
    "open": 10.30,
    "high": 10.60,
    "low": 10.20,
    "close": 10.35,
    "volume": 50000000,
    "amount": 520000000.0,
    "change": 0.15,
    "change_pct": 1.45,
    "limit_up": 11.39,
    "limit_down": 9.32,
    "timestamp": "2026-01-21T15:00:00"
}
```

**错误响应:**
```json
{
    "detail": "Failed to fetch quote for INVALID"
}
```

---

### GET /api/quotes/{ticker}/klines - 获取 K 线数据

获取指定股票的 K 线历史数据。

**路径参数:**

| 参数 | 类型 | 说明 |
|------|------|------|
| ticker | string | 股票代码 |

**请求参数:**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| period | string | 否 | daily | K线周期: daily/weekly/monthly |
| limit | int | 否 | 100 | 返回数量限制 |

**请求示例:**
```bash
curl "http://localhost:8000/api/quotes/000001.SZ/klines"
curl "http://localhost:8000/api/quotes/000001.SZ/klines?period=weekly&limit=50"
```

**响应字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| ticker | string | 股票代码 |
| period | string | K线周期 |
| klines | array | K线数据列表 |

**K线数据字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| date | string | 日期 |
| open | float | 开盘价 |
| high | float | 最高价 |
| low | float | 最低价 |
| close | float | 收盘价 |
| volume | int | 成交量 |
| amount | float | 成交额 |

**响应示例:**
```json
{
    "ticker": "000001.SZ",
    "period": "daily",
    "klines": [
        {
            "date": "2026-01-20",
            "open": 10.20,
            "high": 10.50,
            "low": 10.10,
            "close": 10.35,
            "volume": 45000000,
            "amount": 460000000.0
        },
        {
            "date": "2026-01-21",
            "open": 10.30,
            "high": 10.60,
            "low": 10.20,
            "close": 10.50,
            "volume": 50000000,
            "amount": 520000000.0
        }
    ]
}
```

---

### POST /api/quotes/batch - 批量获取行情

批量获取多只股票的实时行情。

**请求体:**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| tickers | array | 是 | 股票代码列表 |

**请求示例:**
```bash
curl -X POST http://localhost:8000/api/quotes/batch \
  -H "Content-Type: application/json" \
  -d '{
    "tickers": ["000001.SZ", "600000.SH", "000002.SZ"]
  }'
```

**响应字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| quotes | object | 成功获取的行情 (ticker -> quote) |
| failed | array | 获取失败的股票代码列表 |

**响应示例:**
```json
{
    "quotes": {
        "000001.SZ": {
            "ticker": "000001.SZ",
            "name": "平安银行",
            "price": 10.50,
            "change": 0.15,
            "change_pct": 1.45
        },
        "600000.SH": {
            "ticker": "600000.SH",
            "name": "浦发银行",
            "price": 8.20,
            "change": -0.05,
            "change_pct": -0.61
        }
    },
    "failed": ["000002.SZ"]
}
```

---

## WebSocket API

### WS /ws/realtime - 实时推送连接

建立 WebSocket 连接以接收实时事件推送。

**连接地址:**
```
ws://localhost:8000/ws/realtime
```

**JavaScript 连接示例:**
```javascript
const ws = new WebSocket('ws://localhost:8000/ws/realtime');

ws.onopen = () => {
    console.log('Connected');
    // 订阅所有事件类型
    ws.send(JSON.stringify({
        action: 'subscribe',
        event_types: ['quote', 'decision', 'trade', 'alert']
    }));
};

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    console.log('Received:', data);
};

ws.onclose = () => {
    console.log('Disconnected');
};
```

**订阅消息格式:**
```json
{
    "action": "subscribe",
    "event_types": ["quote", "decision", "trade", "alert"]
}
```

**取消订阅消息格式:**
```json
{
    "action": "unsubscribe",
    "event_types": ["quote"]
}
```

**事件推送格式:**
```json
{
    "type": "quote",
    "data": {
        "ticker": "000001.SZ",
        "price": 10.50,
        "change_pct": 1.45
    },
    "timestamp": "2026-01-21T15:00:00.000000"
}
```

---

### GET /ws/realtime/status - 连接状态

获取 WebSocket 服务器当前连接状态。

**请求示例:**
```bash
curl http://localhost:8000/ws/realtime/status
```

**响应字段:**

| 字段 | 类型 | 说明 |
|------|------|------|
| active_connections | int | 活跃连接数 |
| clients | array | 客户端列表 |

**响应示例:**
```json
{
    "active_connections": 3,
    "clients": [
        {
            "client_id": "client_abc123_1705827600",
            "subscriptions": ["quote", "decision", "trade", "alert"]
        },
        {
            "client_id": "client_def456_1705827650",
            "subscriptions": ["quote"]
        }
    ]
}
```

---

### GET /ws/realtime/event-types - 事件类型列表

获取所有支持的 WebSocket 事件类型。

**请求示例:**
```bash
curl http://localhost:8000/ws/realtime/event-types
```

**响应示例:**
```json
{
    "event_types": [
        {"value": "quote", "name": "QUOTE_UPDATE"},
        {"value": "decision", "name": "DECISION_NEW"},
        {"value": "decision_approved", "name": "DECISION_APPROVED"},
        {"value": "decision_rejected", "name": "DECISION_REJECTED"},
        {"value": "trade", "name": "TRADE_EXECUTED"},
        {"value": "trade_pending", "name": "TRADE_PENDING"},
        {"value": "trade_failed", "name": "TRADE_FAILED"},
        {"value": "alert", "name": "ALERT"},
        {"value": "alert_resolved", "name": "ALERT_RESOLVED"},
        {"value": "system_status", "name": "SYSTEM_STATUS"},
        {"value": "heartbeat", "name": "HEARTBEAT"}
    ]
}
```

**事件类型说明:**

| 事件类型 | 说明 |
|----------|------|
| quote | 行情更新 |
| decision | 新决策生成 |
| decision_approved | 决策被批准 |
| decision_rejected | 决策被拒绝 |
| trade | 交易执行成功 |
| trade_pending | 交易待处理 |
| trade_failed | 交易失败 |
| alert | 风控告警 |
| alert_resolved | 告警解除 |
| system_status | 系统状态变更 |
| heartbeat | 心跳检测 |

---

## 错误响应

所有 API 在发生错误时会返回标准格式的错误响应。

**HTTP 状态码:**

| 状态码 | 说明 |
|--------|------|
| 200 | 成功 |
| 201 | 创建成功 |
| 400 | 请求错误 (参数无效、风控拒绝、重复数据等) |
| 401 | 未授权 (未登录或 token 无效) |
| 403 | 禁止访问 (账号被禁用) |
| 404 | 资源不存在 |
| 422 | 验证错误 |
| 500 | 服务器内部错误 |

**错误响应格式:**
```json
{
    "detail": "错误描述"
}
```

或复杂错误:
```json
{
    "detail": {
        "error": "错误类型",
        "reason": "详细原因"
    }
}
```

**认证相关错误:**
```json
{
    "detail": "Could not validate credentials"
}
```

```json
{
    "detail": "User account is disabled"
}
```

---

## 股票代码格式

A股股票代码格式: `{6位数字}.{交易所后缀}`

| 交易所 | 后缀 | 示例 |
|--------|------|------|
| 上海证券交易所 | .SH | 600000.SH |
| 深圳证券交易所 | .SZ | 000001.SZ |

**常见股票代码:**
- `000001.SZ` - 平安银行
- `600000.SH` - 浦发银行
- `000002.SZ` - 万科A
- `600519.SH` - 贵州茅台

---

## 交易成本

| 费用项目 | 费率 | 说明 |
|----------|------|------|
| 佣金 | 0.025% | 买卖双向收取，最低5元 |
| 印花税 | 0.05% | 仅卖出收取 |

---

## 注意事项

1. **T+1 规则**: 当日买入的股票次日才能卖出，`available_quantity` 表示可卖数量
2. **涨跌停**: 主板 ±10%，科创板/创业板 ±20%
3. **交易数量**: 必须为 100 股的整数倍 (1手 = 100股)
4. **模拟盘**: 当前为 Phase 1 模拟盘模式，不涉及真实交易
5. **多用户支持**: 系统支持多用户，每个用户有独立的持仓、交易记录和自选股列表
6. **认证机制**: 使用 JWT Bearer Token 认证，token 有效期 7 天
7. **自选股与决策**: 用户自选股列表与 AI 决策分析集成，支持批量分析自选股
