# CLAUDE.md

This file provides guidance to Claude Code when working with code in this repository.

## Project Overview

**AlphaMate** 是一个面向中国A股市场的个人AI交易助手系统。采用多Agent协作架构，结合DeepSeek大模型实现智能化股票分析与交易决策。

### 核心特点
- 前端：Next.js 14 + TypeScript
- 后端：Python FastAPI + LangGraph
- AI：DeepSeek API (R1推理 + V3快速)
- 数据：AkShare + SQLite + Redis

## Project Structure

```
AlphaMate/
├── frontend/                 # Next.js 前端 (待创建)
│   └── src/
│       ├── app/              # App Router 页面
│       ├── components/       # React 组件
│       └── stores/           # Zustand 状态管理
│
├── backend/                  # Python 后端 (待创建)
│   └── app/
│       ├── api/              # FastAPI 路由
│       ├── agents/           # LangGraph 多Agent
│       └── services/         # 业务服务
│
├── data/                     # 数据目录 (待创建)
│   └── alphamate.db          # SQLite 数据库
│
└── docs/                     # 文档
    ├── project.md            # 项目说明
    ├── architecture-plan.md  # 架构设计
    └── reference.md          # 参考资料
```

## Key Documentation

- `docs/project.md` - 完整项目说明，包含功能设计、技术栈、实施计划
- `docs/architecture-plan.md` - 架构详图，包含Agent设计、API设计、数据模型
- `docs/reference.md` - A股Alpha Agent技术参考资料

## Development Guidelines

### A股特殊规则
- **T+1交易**：当日买入次日才能卖出，需维护可卖/冻结持仓状态
- **涨跌停板**：主板±10%，科创板/创业板±20%，需拦截无效交易
- **交易成本**：印花税(卖出0.05%) + 佣金(双向0.025%)

### Agent架构
```
Researcher (DeepSeek-R1) → Risk Manager (DeepSeek-V3) → Executor (规则引擎)
```

### 触发机制
- 定时触发：每5分钟常规扫描
- 事件触发：量能突增、价格急动、逼近涨跌停等

## Current Phase

**Phase 1: 基础框架（模拟盘）** - 待开始
- 搭建前后端项目骨架
- 接入AkShare获取行情数据
- 实现单Agent决策流程
- Dashboard基础展示

## TODO

- [ ] 事件触发机制阈值持续优化
- [ ] Agent Prompt根据实战效果迭代
- [ ] 情绪因子模型优化

## Reference
- api端点的详细内容被记录在 @docs/API.md
- 涉及到相关三级缓存请参考 /docs/unicache-design.md
