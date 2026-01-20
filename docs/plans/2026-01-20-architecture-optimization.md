# AlphaMate 架构优化设计

**日期**: 2026-01-20
**状态**: 已确认，执行中

---

## 优化背景

对 `project.md` 和 `architecture-plan.md` 进行全面审查后，识别出以下问题：
1. 两份文档有大量重复内容
2. Phase 1 范围过大，包含了回测、审计等复杂功能
3. 记忆系统设计过于复杂（三层记忆）
4. 港股/美股配置代码冗余（大量 TODO 注释）
5. 缺少从单 Agent 到辩论机制的过渡设计

---

## 优化决策记录

### 1. 技术栈
- **保持现状**：主交易 Agent 用 LangGraph + DeepSeek，Strategy Optimizer 用 Claude SDK
- **理由**：职责分离清晰，高频交易用低成本 DeepSeek，低频优化用高质量 Claude

### 2. Bull/Bear 辩论机制
- **Phase 1.5 必经阶段**（非可选）
- 先用单 Agent 验证基础流程，稳定后立即升级为辩论机制
- 辩论机制是核心差异化功能

### 3. 记忆系统
- **只保留工作记忆**（Redis 存储当日上下文）
- 情景记忆（向量检索）移到 Phase 3
- 语义记忆移到 future-enhancements.md

### 4. 多市场支持
- **保留接口抽象，只实现 A股**
- 删除港股/美股的注释代码
- MarketAdapter 接口保留扩展性

### 5. Phase 1 范围
- **缩小到步骤 1-4**：数据接入 → 单Agent决策 → 模拟交易 → Dashboard
- 回测系统、审计日志移到 Phase 2

### 6. Dashboard 模块
- **Phase 1**：持仓盈亏、AI决策、实时行情、交易记录、新闻列表、风控状态
- **Phase 2**：策略健康度（依赖回测数据）

### 7. LLM 容错
- **Phase 1 简单处理**：失败就 HOLD
- 复杂降级策略留待实战经验积累后优化

### 8. Strategy Optimizer
- **Phase 2 核心功能**
- 需要依赖回测系统、审计日志、配置文件

---

## 优化后的 Phase 划分

### Phase 1: 核心闭环（模拟盘）
- 步骤1: AkShare 数据接入 + SQLite 存储
- 步骤2: 单 Agent 决策（DeepSeek-R1）
- 步骤3: 模拟交易引擎（含 T+1 规则）
- 步骤4: Dashboard 基础版

### Phase 1.5: Bull/Bear 辩论机制（必经）
- Bull/Bear Researcher 拆分
- Debate Coordinator 实现
- 配置支持 single/debate 模式切换

### Phase 2: 增强功能
- 回测系统（完整版）
- 审计日志（决策追踪链路）
- 新闻 NLP 情感分析
- Strategy Optimizer（Claude SDK）
- 策略健康度模块

### Phase 3: 优化迭代
- 阈值和 Prompt 调优
- 情景记忆（向量检索）
- 性能监控告警

### Phase 4: 实盘对接
- QMT 接口集成
- 实盘风控加固

---

## 文档调整清单

### project.md 精简
| 操作 | 内容 |
|------|------|
| 删除 | Agent 架构代码示例（保留文字描述） |
| 删除 | 风控规则详细表格（改为引用 architecture-plan.md） |
| 删除 | 记忆系统详细表格 |
| 更新 | Phase 划分（按新方案） |

### architecture-plan.md 精简
| 操作 | 内容 |
|------|------|
| 删除 | 项目概述段落 |
| 精简 | 记忆系统（只保留工作记忆） |
| 删除 | 港股/美股注释代码 |
| 精简 | LLM 降级策略代码 |

### architecture-plan.md 补充
| 操作 | 内容 |
|------|------|
| 新增 | agent_mode.yaml 配置设计 |
| 新增 | Redis Key 结构设计 |
| 新增 | 配置热加载方案说明 |

### 新建文件
- `docs/future-enhancements.md`: 存放情景记忆、语义记忆、港美股等未来功能设计

---

## 新增设计

### Agent 模式配置

```yaml
# config/agent_mode.yaml
agent:
  mode: "debate"  # "single" | "debate"

  single:
    researcher_model: "deepseek-r1"

  debate:
    bull_model: "deepseek-r1"
    bear_model: "deepseek-r1"
    coordinator: "rule_based"  # Phase 1.5 用规则引擎
```

### Redis Key 结构

```
alphamate:working:{date}:positions    # Hash - 当日持仓
alphamate:working:{date}:trades       # List - 当日交易
alphamate:working:{date}:alerts       # List - 活跃告警
alphamate:working:{date}:sentiment    # String - 市场情绪值
```

### 配置热加载方案

Phase 2 采用方案 B（简单）：
- 文件 watch + 定时 reload（每30秒检查配置文件修改时间）
- 配置变更时记录日志
- 未来可升级为 Redis Pub/Sub

---

## 执行状态

- [x] 创建优化设计文档
- [x] 精简 project.md (613行 → 242行)
- [x] 精简 architecture-plan.md (记忆系统、多市场、LLM降级)
- [x] 补充 architecture-plan.md 新设计 (agent_mode.yaml, Redis Key, 配置热加载)
- [x] 创建 future-enhancements.md (情景记忆、语义记忆、港美股等)
