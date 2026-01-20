# AlphaMate 运维手册

本文档提供系统运维操作指南，包括故障处理、降级操作、日常维护等。

---

## 目录

1. [系统状态检查](#系统状态检查)
2. [常见故障处理](#常见故障处理)
3. [降级操作](#降级操作)
4. [数据备份与恢复](#数据备份与恢复)
5. [日常维护](#日常维护)
6. [紧急联系](#紧急联系)

---

## 系统状态检查

### 快速健康检查

```bash
# 检查后端服务
curl http://localhost:8000/health

# 检查前端服务
curl http://localhost:3000

# 检查Redis连接
redis-cli ping

# 检查数据库
sqlite3 data/alphamate.db "SELECT COUNT(*) FROM positions;"
```

### 服务状态

| 服务 | 端口 | 健康检查端点 |
|------|------|-------------|
| Backend | 8000 | `/health` |
| Frontend | 3000 | `/` |
| Redis | 6379 | `PING` |

### 日志位置

```
backend/logs/
├── app.log          # 应用日志
├── trade.log        # 交易日志 (重要)
├── decision.log     # 决策日志
└── error.log        # 错误日志
```

---

## 常见故障处理

### 故障1: AkShare数据获取失败

**症状**: 行情数据不更新，日志显示 `AkShareError`

**排查步骤**:
```bash
# 1. 检查网络连接
ping akshare.akfamily.xyz

# 2. 测试AkShare API
python -c "import akshare as ak; print(ak.stock_zh_a_spot_em())"

# 3. 检查是否被限流
grep "rate limit" backend/logs/error.log
```

**处理方案**:

| 情况 | 处理 |
|------|------|
| 网络问题 | 检查网络/VPN |
| 被限流 | 等待5分钟后重试，或切换备用数据源 |
| API变更 | 更新akshare版本 |

**切换备用数据源**:
```python
# 修改 config/settings.py
DATA_SOURCE = "eastmoney"  # 切换到东方财富API
```

---

### 故障2: DeepSeek API不可用

**症状**: AI决策停止，日志显示 `LLMUnavailableError`

**排查步骤**:
```bash
# 1. 检查API连通性
curl -X POST https://api.deepseek.com/v1/chat/completions \
  -H "Authorization: Bearer $DEEPSEEK_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"deepseek-chat","messages":[{"role":"user","content":"test"}]}'

# 2. 检查API Key是否有效
grep "401\|403" backend/logs/error.log

# 3. 检查连续失败次数
grep "llm_failure_count" backend/logs/app.log | tail -5
```

**处理方案**:

系统会自动降级到规则兜底策略（连续3次失败后）。如需手动干预：

```bash
# 强制启用规则兜底模式
curl -X POST http://localhost:8000/api/mode \
  -H "Content-Type: application/json" \
  -d '{"mode": "rule_fallback"}'
```

**规则兜底行为**:
- 只执行止损操作 (亏损 > 5%)
- 不开新仓
- 不执行买入操作

---

### 故障3: 订单执行失败

**症状**: 决策通过但订单未成交

**排查步骤**:
```bash
# 1. 检查订单状态
sqlite3 data/alphamate.db "SELECT * FROM trades WHERE status='PENDING' ORDER BY created_at DESC LIMIT 10;"

# 2. 检查券商API日志
grep "order\|trade" backend/logs/trade.log | tail -20

# 3. 检查是否触及风控
grep "risk_reject\|blocked" backend/logs/app.log | tail -10
```

**常见原因及处理**:

| 原因 | 处理 |
|------|------|
| 涨跌停无法成交 | 等待或取消订单 |
| 资金不足 | 检查账户余额 |
| T+1限制 | 当日买入无法卖出 |
| 券商API超时 | 手动查询订单状态，避免重复下单 |

**重要**: 订单超时后必须先查询状态再决定是否重试！

```bash
# 查询券商订单状态 (以QMT为例)
python -c "from app.services.trade_service import query_order; print(query_order('ORDER_ID'))"
```

---

### 故障4: 风控熔断触发

**症状**: 系统停止交易，日志显示 `CircuitBreakerTriggered`

**排查步骤**:
```bash
# 检查熔断原因
grep "circuit_breaker\|drawdown\|force_liquidation" backend/logs/app.log | tail -10
```

**熔断类型及处理**:

| 熔断类型 | 阈值 | 恢复方式 |
|----------|------|----------|
| 单日回撤 | > 2% | 次日自动恢复 |
| 连续亏损 | 3笔 | 1小时后自动恢复 |
| API异常 | 3次 | 修复问题后手动恢复 |

**手动恢复系统**:
```bash
# 确认问题已修复后，重置熔断状态
curl -X POST http://localhost:8000/api/system/reset-circuit-breaker \
  -H "Content-Type: application/json" \
  -d '{"confirm": true}'
```

---

## 降级操作

### 降级级别

| 级别 | 状态 | 行为 |
|------|------|------|
| L0 | 正常 | 全功能运行 |
| L1 | LLM降级 | 规则兜底，只止损 |
| L2 | 数据降级 | 切换备用数据源 |
| L3 | 只读模式 | 停止所有交易 |
| L4 | 维护模式 | 完全停止服务 |

### 手动切换降级级别

```bash
# 切换到L1 (规则兜底)
curl -X POST http://localhost:8000/api/system/degrade \
  -H "Content-Type: application/json" \
  -d '{"level": "L1"}'

# 切换到L3 (只读模式)
curl -X POST http://localhost:8000/api/system/degrade \
  -H "Content-Type: application/json" \
  -d '{"level": "L3"}'

# 恢复正常
curl -X POST http://localhost:8000/api/system/degrade \
  -H "Content-Type: application/json" \
  -d '{"level": "L0"}'
```

### 紧急停止所有交易

```bash
# 紧急停止 (立即生效)
curl -X POST http://localhost:8000/api/emergency-stop

# 或直接停止后端服务
sudo systemctl stop alphamate-backend
```

---

## 数据备份与恢复

### 自动备份

系统每日自动备份数据库到 `data/backups/`

```bash
# 查看备份文件
ls -la data/backups/

# 备份文件命名格式
# alphamate_YYYYMMDD_HHMMSS.db
```

### 手动备份

```bash
# 备份数据库
cp data/alphamate.db data/backups/alphamate_manual_$(date +%Y%m%d_%H%M%S).db

# 备份配置文件
tar -czvf config_backup_$(date +%Y%m%d).tar.gz config/
```

### 数据恢复

```bash
# 1. 停止服务
sudo systemctl stop alphamate-backend

# 2. 备份当前数据库
mv data/alphamate.db data/alphamate.db.broken

# 3. 恢复备份
cp data/backups/alphamate_YYYYMMDD_HHMMSS.db data/alphamate.db

# 4. 重启服务
sudo systemctl start alphamate-backend
```

---

## 日常维护

### 每日检查清单

- [ ] 检查系统健康状态
- [ ] 查看前一日交易记录
- [ ] 检查是否有未成交订单
- [ ] 查看风控状态
- [ ] 检查磁盘空间

```bash
# 一键日常检查
./scripts/daily_check.sh
```

### 日志清理

```bash
# 清理30天前的日志
find backend/logs/ -name "*.log" -mtime +30 -delete

# 清理60天前的备份
find data/backups/ -name "*.db" -mtime +60 -delete
```

### 数据库维护

```bash
# 优化数据库 (每周执行)
sqlite3 data/alphamate.db "VACUUM;"

# 检查数据量
sqlite3 data/alphamate.db "
SELECT 'positions' as tbl, COUNT(*) FROM positions
UNION ALL
SELECT 'trades', COUNT(*) FROM trades
UNION ALL
SELECT 'decisions', COUNT(*) FROM decisions;
"
```

### 版本更新

```bash
# 1. 备份数据
./scripts/backup.sh

# 2. 拉取新代码
git pull origin main

# 3. 更新依赖
cd backend && pip install -r requirements.txt
cd frontend && npm install

# 4. 数据库迁移 (如有)
cd backend && alembic upgrade head

# 5. 重启服务
sudo systemctl restart alphamate-backend alphamate-frontend
```

---

## 紧急联系

### 问题升级流程

1. **L1/L2问题**: 自行处理，记录日志
2. **L3问题**: 通知相关人员
3. **L4问题**: 立即停止服务，评估损失

### 重要提醒

- **交易时段 (9:30-15:00)** 谨慎操作
- **重要操作前** 先备份数据
- **不确定时** 宁可停止服务

---

## 附录: 常用命令速查

```bash
# 服务管理
sudo systemctl start/stop/restart alphamate-backend
sudo systemctl status alphamate-backend

# 日志查看
tail -f backend/logs/app.log
tail -f backend/logs/trade.log | grep -E "BUY|SELL"

# 数据库查询
sqlite3 data/alphamate.db ".tables"
sqlite3 data/alphamate.db "SELECT * FROM positions;"

# API测试
curl http://localhost:8000/api/portfolio
curl http://localhost:8000/api/decisions | jq

# 紧急操作
curl -X POST http://localhost:8000/api/emergency-stop
```
