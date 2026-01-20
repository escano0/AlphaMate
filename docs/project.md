# AlphaMate 项目说明

## 项目概述

AlphaMate 是一个面向中国A股市场的个人AI交易助手系统。采用多Agent协作架构，结合DeepSeek大模型实现智能化股票分析与交易决策。

### 核心特点
- **个人专属**: 非公开平台，专为个人投资者设计
- **智能决策**: Bull/Bear辩论机制，模拟专业投研团队决策流程
- **全功能Dashboard**: 实时展示持仓、决策、行情、风控等全维度信息
- **可扩展架构**: 预留多市场支持接口（港股、美股）

### 参考项目
- [nof1.ai Alpha Arena](https://nof1.ai/) - AI交易竞赛平台，多LLM实时交易对决

---

## 技术栈

| 层级 | 技术选型 |
|------|----------|
| 前端框架 | Next.js 14 (App Router) |
| 前端语言 | TypeScript |
| 状态管理 | Zustand |
| 图表库 | Recharts / Lightweight Charts |
| 后端框架 | FastAPI |
| Agent框架 | LangGraph (主交易) / Claude SDK (策略优化) |
| LLM | DeepSeek API (R1 + V3) |
| 数据源 | AkShare |
| 数据库 | SQLite |
| 缓存/消息 | Redis |
| 定时任务 | APScheduler |

---

## 核心功能

### 1. 交易模式
- **全自动模式**: AI分析后直接执行交易
- **人工确认模式**: AI生成建议，人工审核后执行
- **模式可切换**: 支持运行时动态切换

### 2. 多Agent协作架构

采用 Bull/Bear 辩论机制，通过多视角分析提升决策质量：

- **Bull Researcher** (DeepSeek-R1): 看多视角分析，发现上涨机会
- **Bear Researcher** (DeepSeek-R1): 看空视角分析，识别风险信号
- **Debate Coordinator**: 汇总双方论点，输出统一提案
- **Risk Manager** (DeepSeek-V3): 审核提案，检查风控规则
- **Executor**: 执行已批准订单

**辩论机制优势**: 避免单一Agent的系统性偏见，强制考虑反面论点，提升决策鲁棒性。

**紧急事件快速通道**: 逼近涨跌停、持仓急跌等紧急情况直接进入Risk Manager，跳过辩论流程。

> 详细设计见 [architecture-plan.md](./architecture-plan.md#多agent协作架构)

### 3. 工作记忆系统

使用 Redis 存储当日交易上下文：
- 当前持仓状态
- 今日交易记录
- 活跃告警列表
- 市场情绪值

> 情景记忆（历史案例检索）和语义记忆（抽象规则）作为未来增强功能，见 [future-enhancements.md](./future-enhancements.md)

### 4. Financial CoT推理框架

强制LLM按5步结构化分析：市场环境评估 → 个股基本面 → 技术面分析 → 情绪面分析 → 综合决策

> 详细模板见 [architecture-plan.md](./architecture-plan.md#financial-cot推理框架)

### 5. 双触发决策机制

**定时触发**: 每5分钟常规扫描、开盘前预分析、日终复盘

**事件触发**: 量能突增、价格急动、逼近涨跌停、大单异动、板块联动

> 详细阈值配置见 [architecture-plan.md](./architecture-plan.md#触发机制设计)

### 6. Dashboard 模块

| 模块 | 功能 | Phase |
|------|------|-------|
| 持仓与盈亏 | 总资产、持仓明细、浮盈浮亏、收益曲线 | 1 |
| AI决策过程 | 推理链展示、置信度、人工确认操作 | 1 |
| 实时行情 | 关注股票K线、盘口、资金流向 | 1 |
| 交易记录 | 历史订单、成交明细 | 1 |
| 新闻舆情 | 实时新闻流（Phase 2 加入AI情绪评分） | 1 |
| 风控状态 | 仓位比例、回撤预警、熔断状态 | 1 |
| 策略健康度 | Sharpe/MDD指标、Agent准确率 | 2 |

### 7. 风控机制

硬编码熔断规则（不可被Agent绕过）：单日亏损限额、单笔交易上限、下单频率锁、仓位上限等。

**LLM异常回退**: 解析失败时自动回退为 HOLD 决策。

> 详细规则见 [architecture-plan.md](./architecture-plan.md#风控机制)

### 8. 回测系统 (Phase 2)

支持A股T+1规则和交易成本模型，计算 Sharpe Ratio、Max Drawdown、Win Rate 等指标。

### 9. 审计日志 (Phase 2)

完整的决策追踪链路：决策ID → 触发事件 → Agent推理链 → 风控审核 → 执行结果 → 实际盈亏

### 10. 新闻NLP管道 (Phase 2)

使用DeepSeek-V3进行新闻情感分析，输出情绪分数和关键要点。

### 11. 策略优化Agent (Phase 2)

基于 Claude Agent SDK 的对话式策略优化工具，通过多轮对话引导用户优化风控规则和Agent Prompt。

> 详细设计见 [architecture-plan.md](./architecture-plan.md#策略优化agent-strategy-optimizer)

---

## 项目结构

```
AlphaMate/
├── frontend/                     # Next.js 前端
│   └── src/
│       ├── app/                  # App Router 页面
│       ├── components/           # React 组件
│       ├── hooks/                # 自定义Hooks
│       ├── lib/                  # 工具函数
│       └── stores/               # Zustand 状态管理
│
├── backend/                      # Python 后端
│   └── app/
│       ├── api/                  # FastAPI 路由
│       ├── agents/               # LangGraph 多Agent
│       │   └── strategy_optimizer/  # Claude SDK 策略优化
│       ├── memory/               # 工作记忆 (Redis)
│       └── services/             # 业务服务
│   └── backtesting/              # 回测系统 (Phase 2)
│
├── data/                         # 数据目录
│   └── alphamate.db              # SQLite 数据库
│
├── config/                       # 配置文件
│   ├── risk_rules.yaml           # 风控参数
│   ├── agent_mode.yaml           # Agent模式配置
│   ├── markets.yaml              # 市场配置
│   └── prompts/                  # Agent Prompt模板
│
└── docs/                         # 文档
    ├── project.md                # 项目说明 (本文件)
    ├── architecture-plan.md      # 架构详细设计
    ├── future-enhancements.md    # 未来增强功能
    └── plans/                    # 设计文档
```

---

## 分阶段实施计划

### Phase 1: 核心闭环（模拟盘）

> **核心原则**: 先跑通 数据→决策→交易→展示 的完整闭环。

**步骤1: 数据层**
- AkShare 连接 + SQLite 存储
- 验收: 能稳定获取分钟K线

**步骤2: 单Agent决策**
- DeepSeek-R1 接入
- 简单均线策略作为对比基准
- 验收: Agent能输出决策

**步骤3: 模拟交易引擎**
- 买入→持有→卖出全流程
- T+1 规则正确
- 验收: 完整交易流程

**步骤4: Dashboard基础版**
- 6个核心模块（持仓、决策、行情、交易、新闻列表、风控）
- WebSocket实时更新
- 验收: 能看到持仓和行情实时变化

### Phase 1.5: Bull/Bear辩论机制（必经）

- Bull/Bear Researcher 拆分
- Debate Coordinator 实现
- 支持 single/debate 模式配置切换
- 验收: 决策包含多空双方论点

### Phase 2: 增强功能

- 回测系统（完整版，含交易成本模型）
- 审计日志（决策追踪链路）
- 新闻NLP情感分析
- Strategy Optimizer（Claude SDK）
- 策略健康度模块
- 验收: 回测报告完整，决策可追溯

### Phase 3: 优化迭代

- 阈值和Prompt调优
- 情景记忆（向量检索）
- 性能监控告警

### Phase 4: 实盘对接

- QMT接口集成
- 实盘风控加固
- 监控告警（短信/微信）

---

## A股特殊规则

| 规则项 | 说明 |
|--------|------|
| 交收制度 | T+1（当日买入次日才能卖出）|
| 涨跌停 | 主板±10%，科创板/创业板±20% |
| 交易时间 | 09:30-11:30, 13:00-15:00 |
| 最小交易单位 | 100股（1手）|
| 交易成本 | 印花税(卖出0.05%) + 佣金(双向~0.025%) |

### 合规要求
- 遵守2024年《证券市场程序化交易管理规定(试行)》
- 低频交易，远离高频红线（每秒300笔/日20000笔）
- 使用券商官方量化接口（QMT）

---

## 待持续优化项 (TODO)

| 模块 | 优化方向 |
|------|----------|
| 事件触发机制 | 基于波动率的动态阈值 |
| Agent Prompt | 根据实战效果迭代 |
| 风控规则 | 根据回测和实盘经验完善 |
| 多市场支持 | 港股/美股API适配 |
