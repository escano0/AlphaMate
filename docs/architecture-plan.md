# AlphaMate 架构设计文档

## 整体架构图

```
+-------------------------------------------------------------+
|                    Frontend (Next.js)                       |
|  +--------+--------+--------+--------+--------+--------+    |
|  |持仓盈亏| AI决策 |实时行情|交易记录|新闻舆情| 风控   |    |
|  +--------+--------+--------+--------+--------+--------+    |
|                    | WebSocket + REST |                     |
+--------------------+------------------+---------------------+
                     |
                     v
+-------------------------------------------------------------+
|                  Backend (Python FastAPI)                   |
|  +-------------------------------------------------------+  |
|  |              Agent Orchestrator (LangGraph)           |  |
|  |  +-----------+    +-----------+    +-----------+      |  |
|  |  | Researcher|--->| Risk Mgr  |--->| Executor  |      |  |
|  |  +-----------+    +-----------+    +-----------+      |  |
|  +-------------------------------------------------------+  |
|  +-------------+ +-------------+ +-------------+            |
|  | Data Service| |Trade Service| |  Scheduler  |            |
|  | (多市场适配) | | (多市场适配) | |(APScheduler)|            |
|  +-------------+ +-------------+ +-------------+            |
|  +-----------------------------------------------+          |
|  |            Event Monitor (事件监控器)          |          |
|  +-----------------------------------------------+          |
+-------------------------------------------------------------+
                     |
         +-----------+-----------+
         |           |           |
         v           v           v
    +--------+  +--------+  +----------+
    | SQLite |  | Redis  |  | DeepSeek |
    | (持久化)|  |(缓存)  |  |   API    |
    +--------+  +--------+  +----------+
```

---

## 多Agent协作架构

### Agent流程图 (Bull/Bear辩论机制)

```
+----------------------------------------------------------------+
|                    Agent Orchestrator (LangGraph)              |
|                                                                |
|  常规流程 (定时触发/普通事件):                                    |
|                                                                |
|    +------------------+     +------------------+               |
|    | Bull Researcher  |     | Bear Researcher  |               |
|    | (看多视角, R1)   |     | (看空视角, R1)   |               |
|    +--------+---------+     +---------+--------+               |
|             |                         |                        |
|             v                         v                        |
|    +------------------------------------------+                |
|    |         Debate Coordinator               |                |
|    |  - 收集双方论点                           |                |
|    |  - 结构化对比                             |                |
|    |  - 权衡风险收益                           |                |
|    |  - 输出统一提案                           |                |
|    +------------------------------------------+                |
|                       |                                        |
|                       v                                        |
|              +----------------+                                |
|              |  Risk Manager  |                                |
|              |  (V3快速审核)  |                                |
|              +----------------+                                |
|                       |                                        |
|                       v                                        |
|              +----------------+                                |
|              |    Executor    |                                |
|              |  (规则引擎)    |                                |
|              +----------------+                                |
|                                                                |
|  紧急流程 (逼近涨跌停/持仓急跌):                                   |
|  直接进入Risk Manager，跳过辩论流程                               |
+----------------------------------------------------------------+
```

### 紧急事件快速通道

紧急事件跳过辩论流程，直接进入Risk Manager快速决策：

| 紧急事件类型 | 触发条件 | 快速通道动作 |
|-------------|---------|-------------|
| 逼近涨跌停 | 距离涨跌停 < 1% | 直接评估是否止盈/止损 |
| 持仓急跌 | 1分钟跌幅 > 3% | 直接评估是否止损 |
| 风控预警 | 触及熔断规则 | 直接执行风控动作 |

### Agent详细设计

| Agent | 模型 | 输入 | 输出 | 职责 |
|-------|------|------|------|------|
| Bull Researcher | DeepSeek-R1 | 行情、新闻、技术指标 | 看多分析 + 推理链 | 发现上涨机会，提供买入理由 |
| Bear Researcher | DeepSeek-R1 | 行情、新闻、技术指标 | 看空分析 + 推理链 | 识别下跌风险，提供卖出理由 |
| Debate Coordinator | 规则引擎/V3 | 双方论点 | 统一提案 | 汇总分析，权衡输出最终建议 |
| Risk Mgr | DeepSeek-V3 | 提案 + 仓位 + 大盘状态 | 批准/拒绝/修改 | 否决权，检查仓位、涨跌停、回撤 |
| Executor | 规则引擎(非LLM) | 已批准订单 | 执行结果 | 决定限价/市价、拆单、下单时机 |

### 辩论机制优势

- **避免系统性偏见**: 单一Agent可能偏多或偏空
- **强制考虑反面**: 任何决策都有对立论点
- **提升鲁棒性**: 减少情绪化决策

### LangGraph状态机

```python
from langgraph.graph import StateGraph, END

class AgentState(TypedDict):
    ticker: str
    market_data: dict
    news_summary: str
    urgency: str              # NORMAL / URGENT / CRITICAL
    bull_analysis: Optional[dict]   # 看多分析
    bear_analysis: Optional[dict]   # 看空分析
    debate_result: Optional[dict]   # 辩论结果
    proposal: Optional[dict]
    risk_decision: Optional[str]
    order_result: Optional[dict]
    memory_context: Optional[dict]  # 记忆上下文

workflow = StateGraph(AgentState)

# 常规流程节点
workflow.add_node("bull_researcher", bull_research_agent)
workflow.add_node("bear_researcher", bear_research_agent)
workflow.add_node("debate_coordinator", debate_agent)
workflow.add_node("risk_manager", risk_agent)
workflow.add_node("executor", execution_agent)

# 入口路由：根据紧急程度选择路径
def route_by_urgency(state: AgentState) -> str:
    """紧急事件跳过辩论，直接进入Risk Manager"""
    if state.get("urgency") in ["URGENT", "CRITICAL"]:
        return "risk_manager"
    return "parallel_research"

def parallel_research(state: AgentState) -> dict:
    """并行调用Bull/Bear研究员"""
    bull_result = bull_research_agent(state)
    bear_result = bear_research_agent(state)
    return {
        "bull_analysis": bull_result,
        "bear_analysis": bear_result
    }

workflow.add_node("parallel_research", parallel_research)
workflow.set_conditional_entry_point(route_by_urgency)

workflow.add_edge("parallel_research", "debate_coordinator")
workflow.add_edge("debate_coordinator", "risk_manager")

def risk_check(state):
    if state['risk_decision'] == 'APPROVED':
        return "executor"
    return END

workflow.add_conditional_edges("risk_manager", risk_check)

app = workflow.compile()
```

### Agent模式配置

支持单Agent和辩论模式的配置切换，便于 Phase 1 → Phase 1.5 的平滑过渡：

```yaml
# config/agent_mode.yaml
agent:
  mode: "debate"  # "single" | "debate"

  single:
    # Phase 1: 单Agent模式
    researcher_model: "deepseek-r1"

  debate:
    # Phase 1.5+: 辩论模式
    bull_model: "deepseek-r1"
    bear_model: "deepseek-r1"
    coordinator: "rule_based"  # Phase 1.5 用规则引擎，可选 "v3" 用LLM

  # 紧急事件阈值
  urgency:
    price_limit_distance: 0.01   # 距离涨跌停 < 1% 为紧急
    rapid_drop_threshold: 0.03   # 1分钟跌幅 > 3% 为紧急
```

### 配置热加载

Strategy Optimizer 修改配置后，主系统通过文件监控感知变更：

```python
import os
import time
from threading import Thread

class ConfigWatcher:
    """配置文件监控器 - 每30秒检查一次"""

    def __init__(self, config_paths: list, reload_callback):
        self.config_paths = config_paths
        self.reload_callback = reload_callback
        self.last_modified = {p: os.path.getmtime(p) for p in config_paths}

    def start(self):
        Thread(target=self._watch_loop, daemon=True).start()

    def _watch_loop(self):
        while True:
            time.sleep(30)
            for path in self.config_paths:
                mtime = os.path.getmtime(path)
                if mtime > self.last_modified[path]:
                    logger.info(f"配置文件变更: {path}")
                    self.last_modified[path] = mtime
                    self.reload_callback(path)
```

> 未来可升级为 Redis Pub/Sub 实现实时通知。

---

## 工作记忆系统

Phase 1 只实现工作记忆，用于存储当日交易上下文。情景记忆（历史案例检索）和语义记忆（抽象规则）作为未来增强功能，见 [future-enhancements.md](./future-enhancements.md)。

### Redis Key 结构

```
alphamate:working:{date}:positions    # Hash - 当日持仓
alphamate:working:{date}:trades       # List - 当日交易记录
alphamate:working:{date}:alerts       # List - 活跃告警
alphamate:working:{date}:sentiment    # String - 市场情绪值 (-1 到 1)
```

### 工作记忆实现

```python
from dataclasses import dataclass
from typing import List
from datetime import datetime
import redis

@dataclass
class WorkingMemory:
    """工作记忆 - 当日交易上下文 (Redis存储)"""
    current_positions: List[Position]
    today_trades: List[Trade]
    market_sentiment: float       # -1 到 1
    active_alerts: List[Alert]
    last_updated: datetime

    def get_context(self) -> dict:
        """获取Prompt注入的上下文"""
        return {
            "positions_summary": self._summarize_positions(),
            "today_pnl": self._calc_today_pnl(),
            "active_alerts": [a.to_dict() for a in self.active_alerts],
            "market_sentiment": self.market_sentiment,
        }

    def _summarize_positions(self) -> str:
        """生成持仓摘要"""
        if not self.current_positions:
            return "当前无持仓"
        return "; ".join([
            f"{p.ticker}: {p.quantity}股, 盈亏{p.profit_loss_pct:.1%}"
            for p in self.current_positions
        ])

    def _calc_today_pnl(self) -> float:
        """计算今日盈亏"""
        return sum(p.profit_loss for p in self.current_positions)


class WorkingMemoryStore:
    """工作记忆Redis存储"""

    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client

    def _key(self, date: str, suffix: str) -> str:
        return f"alphamate:working:{date}:{suffix}"

    def save(self, date: str, memory: WorkingMemory):
        """保存工作记忆到Redis"""
        # 持仓
        for p in memory.current_positions:
            self.redis.hset(self._key(date, "positions"), p.ticker, p.to_json())
        # 交易记录
        for t in memory.today_trades:
            self.redis.rpush(self._key(date, "trades"), t.to_json())
        # 告警
        for a in memory.active_alerts:
            self.redis.rpush(self._key(date, "alerts"), a.to_json())
        # 情绪
        self.redis.set(self._key(date, "sentiment"), str(memory.market_sentiment))

    def load(self, date: str) -> WorkingMemory:
        """从Redis加载工作记忆"""
        # 实现略...
        pass
```

---

## Financial CoT推理框架

### Prompt模板设计

```python
FINANCIAL_COT_TEMPLATE = """
你是一位专业的A股分析师。请严格按以下5个步骤进行分析：

## Step 1: 市场环境评估
分析当前大盘状态和板块轮动情况。
- 大盘趋势: 上涨/震荡/下跌
- 板块轮动: 资金流向哪些板块
- 整体风险偏好: 激进/中性/保守

## Step 2: 个股基本面
评估目标股票的财务健康度和估值水平。
- 财务健康: ROE/毛利率/现金流
- 估值水平: PE/PB与行业对比
- 成长性: 营收/利润增速

## Step 3: 技术面分析
分析趋势和关键支撑阻力位。
- 趋势判断: MA5/MA20/MA60位置关系
- 动量指标: MACD/KDJ/RSI状态
- 关键价位: 支撑位/阻力位

## Step 4: 情绪面分析
评估新闻情绪和资金动向。
- 新闻情绪: 正面/负面/中性
- 资金流向: 主力净流入/流出
- 市场关注度: 成交量变化

## Step 5: 综合决策
权衡多空因素，输出最终决策。
- 看多理由: (列出3个)
- 看空理由: (列出3个)
- 最终判断: BUY/SELL/HOLD
- 置信度: 0-1之间的数值

请以JSON格式输出你的分析结果。
"""

# Bull Researcher专用Prompt
BULL_RESEARCHER_PROMPT = """
你是一位乐观的研究员，专注于发现上涨机会和利好因素。
你的任务是为股票{ticker}寻找买入理由。

请按Financial CoT框架分析，重点关注：
1. 正面的基本面信号
2. 看涨的技术形态
3. 积极的新闻和资金动向

{financial_cot_template}
"""

# Bear Researcher专用Prompt
BEAR_RESEARCHER_PROMPT = """
你是一位谨慎的研究员，专注于识别风险和下跌信号。
你的任务是为股票{ticker}寻找卖出理由或风险预警。

请按Financial CoT框架分析，重点关注：
1. 负面的基本面信号
2. 看跌的技术形态
3. 消极的新闻和资金流出

{financial_cot_template}
"""
```

---

## 回测系统设计

### 回测架构

```
+----------------------------------------------------------------+
|                    Backtesting Engine                          |
|                                                                |
|  +----------------+     +----------------+     +-------------+  |
|  | Data Loader   |---->| Strategy       |---->| Metrics     |  |
|  | (历史数据)     |     | (策略执行)     |     | (绩效计算)  |  |
|  +----------------+     +----------------+     +-------------+  |
|         |                      |                    |          |
|         v                      v                    v          |
|  +----------------+     +----------------+     +-------------+  |
|  | cn_broker.py  |     | t_plus_one.py  |     | Report      |  |
|  | (交易成本)     |     | (T+1规则)      |     | (回测报告)  |  |
|  +----------------+     +----------------+     +-------------+  |
+----------------------------------------------------------------+
```

### 核心组件

```python
# cn_broker.py - A股交易成本模型
class CNStockCommission:
    """A股交易成本计算"""

    def __init__(
        self,
        commission_rate: float = 0.00025,  # 佣金率 0.025%
        min_commission: float = 5.0,        # 最低佣金 5元
        stamp_duty_rate: float = 0.0005,    # 印花税 0.05% (仅卖出)
        transfer_fee_rate: float = 0.00001  # 过户费 0.001%
    ):
        self.commission_rate = commission_rate
        self.min_commission = min_commission
        self.stamp_duty_rate = stamp_duty_rate
        self.transfer_fee_rate = transfer_fee_rate

    def calculate(self, size: int, price: float, direction: str) -> float:
        """计算交易总成本"""
        amount = abs(size) * price

        # 佣金 (双向)
        commission = max(amount * self.commission_rate, self.min_commission)

        # 印花税 (仅卖出)
        stamp_duty = amount * self.stamp_duty_rate if direction == "SELL" else 0

        # 过户费 (双向)
        transfer_fee = amount * self.transfer_fee_rate

        return commission + stamp_duty + transfer_fee


# t_plus_one.py - T+1交收逻辑
class TPlusOneTracker:
    """T+1持仓追踪器"""

    def __init__(self):
        self.holdings = {}  # {ticker: {total: int, available: int, pending: []}}

    def buy(self, ticker: str, quantity: int, trade_date: date):
        """买入 - 当日不可卖"""
        if ticker not in self.holdings:
            self.holdings[ticker] = {"total": 0, "available": 0, "pending": []}

        self.holdings[ticker]["total"] += quantity
        self.holdings[ticker]["pending"].append({
            "quantity": quantity,
            "date": trade_date
        })

    def sell(self, ticker: str, quantity: int) -> bool:
        """卖出 - 只能卖可用数量"""
        if ticker not in self.holdings:
            return False
        if self.holdings[ticker]["available"] < quantity:
            return False

        self.holdings[ticker]["available"] -= quantity
        self.holdings[ticker]["total"] -= quantity
        return True

    def next_day(self, current_date: date):
        """跨日处理 - 昨日买入变为可用"""
        for ticker in self.holdings:
            pending = self.holdings[ticker]["pending"]
            for p in pending[:]:
                if p["date"] < current_date:
                    self.holdings[ticker]["available"] += p["quantity"]
                    pending.remove(p)


# metrics.py - 绩效指标计算
@dataclass
class StrategyMetrics:
    sharpe_ratio: float
    max_drawdown: float
    win_rate: float
    profit_factor: float
    total_return: float
    annualized_return: float
    total_trades: int
    agent_accuracy: Optional[float] = None

def calculate_metrics(trades: List[Trade], equity_curve: List[float]) -> StrategyMetrics:
    """计算策略绩效指标"""
    returns = np.diff(equity_curve) / equity_curve[:-1]

    # Sharpe Ratio (假设无风险利率3%)
    risk_free_rate = 0.03 / 252
    sharpe = (np.mean(returns) - risk_free_rate) / np.std(returns) * np.sqrt(252)

    # Max Drawdown
    peak = np.maximum.accumulate(equity_curve)
    drawdown = (peak - equity_curve) / peak
    max_dd = np.max(drawdown)

    # Win Rate
    wins = sum(1 for t in trades if t.pnl > 0)
    win_rate = wins / len(trades) if trades else 0

    # Profit Factor
    gross_profit = sum(t.pnl for t in trades if t.pnl > 0)
    gross_loss = abs(sum(t.pnl for t in trades if t.pnl < 0))
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')

    return StrategyMetrics(
        sharpe_ratio=sharpe,
        max_drawdown=max_dd,
        win_rate=win_rate,
        profit_factor=profit_factor,
        total_return=(equity_curve[-1] - equity_curve[0]) / equity_curve[0],
        annualized_return=0,  # TODO
        total_trades=len(trades)
    )
```

---

## 审计日志系统

### 决策追踪链路

```
+----------------------------------------------------------------+
|                    Decision Audit Trail                        |
|                                                                |
|  触发事件 --> Bull分析 --> Bear分析 --> 辩论结果                  |
|      |                                      |                   |
|      v                                      v                   |
|  +----------+                        +-------------+            |
|  | Event ID |                        | Proposal ID |            |
|  +----------+                        +-------------+            |
|                                            |                    |
|                                            v                    |
|  风控审核 --> 执行结果 --> 实际盈亏 (事后填充)                      |
|      |            |            |                                |
|      v            v            v                                |
|  +----------+ +----------+ +----------+                         |
|  | Review ID| | Order ID | |  PnL ID  |                         |
|  +----------+ +----------+ +----------+                         |
+----------------------------------------------------------------+
```

### 审计日志Schema

```python
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional
import json
import uuid

@dataclass
class DecisionAuditLog:
    """完整的决策审计日志"""

    # 基础信息
    decision_id: str
    ticker: str
    market_id: str
    created_at: datetime

    # 触发信息
    trigger_type: str           # SCHEDULED / EVENT
    trigger_event: dict         # 事件详情

    # Agent分析链
    bull_analysis: dict         # 看多分析结果
    bear_analysis: dict         # 看空分析结果
    debate_result: dict         # 辩论协调结果
    final_proposal: dict        # 最终提案

    # 风控审核
    risk_review: dict           # 风控审核结果
    risk_decision: str          # APPROVED / REJECTED / MODIFIED

    # 执行结果
    execution_result: Optional[dict] = None
    order_id: Optional[str] = None

    # 事后填充
    actual_pnl: Optional[float] = None
    pnl_updated_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    @classmethod
    def create(cls, ticker: str, market_id: str, trigger_type: str, trigger_event: dict):
        """创建新的审计日志"""
        return cls(
            decision_id=str(uuid.uuid4()),
            ticker=ticker,
            market_id=market_id,
            created_at=datetime.now(),
            trigger_type=trigger_type,
            trigger_event=trigger_event,
            bull_analysis={},
            bear_analysis={},
            debate_result={},
            final_proposal={},
            risk_review={},
            risk_decision=""
        )

    def to_json(self) -> str:
        """序列化为JSON"""
        data = asdict(self)
        # 处理datetime序列化
        for key, value in data.items():
            if isinstance(value, datetime):
                data[key] = value.isoformat()
        return json.dumps(data, ensure_ascii=False, indent=2)


class AuditLogger:
    """审计日志管理器"""

    def __init__(self, log_dir: str):
        self.log_dir = log_dir
        self.current_logs: Dict[str, DecisionAuditLog] = {}

    def start_decision(self, ticker: str, market_id: str,
                       trigger_type: str, trigger_event: dict) -> str:
        """开始新的决策追踪"""
        log = DecisionAuditLog.create(ticker, market_id, trigger_type, trigger_event)
        self.current_logs[log.decision_id] = log
        return log.decision_id

    def update_bull_analysis(self, decision_id: str, analysis: dict):
        """更新看多分析"""
        self.current_logs[decision_id].bull_analysis = analysis

    def update_bear_analysis(self, decision_id: str, analysis: dict):
        """更新看空分析"""
        self.current_logs[decision_id].bear_analysis = analysis

    def update_debate_result(self, decision_id: str, result: dict):
        """更新辩论结果"""
        self.current_logs[decision_id].debate_result = result

    def update_risk_review(self, decision_id: str, review: dict, decision: str):
        """更新风控审核"""
        log = self.current_logs[decision_id]
        log.risk_review = review
        log.risk_decision = decision

    def complete_decision(self, decision_id: str, execution_result: dict = None):
        """完成决策追踪"""
        log = self.current_logs[decision_id]
        log.execution_result = execution_result
        log.completed_at = datetime.now()
        self._persist(log)

    def update_actual_pnl(self, decision_id: str, pnl: float):
        """事后更新实际盈亏"""
        # 从持久化存储加载并更新
        pass

    def _persist(self, log: DecisionAuditLog):
        """持久化到文件"""
        filename = f"{log.decision_id}.json"
        filepath = os.path.join(self.log_dir, filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(log.to_json())
```

---

## 新闻NLP管道

### 管道架构

```
+----------------------------------------------------------------+
|                    News NLP Pipeline                           |
|                                                                |
|  +-------------+     +-------------+     +----------------+    |
|  | News Fetcher|---->| Preprocessor|---->| Sentiment      |    |
|  | (AkShare)   |     | (清洗/去重)  |     | Analyzer (V3)  |    |
|  +-------------+     +-------------+     +----------------+    |
|                                                |                |
|                                                v                |
|                                         +-------------+        |
|                                         | News Store  |        |
|                                         | (SQLite)    |        |
|                                         +-------------+        |
+----------------------------------------------------------------+
```

### 情感分析实现

```python
from dataclasses import dataclass
from typing import List
import json

@dataclass
class NewsSentiment:
    """新闻情感分析结果"""
    title: str
    summary: str
    sentiment_score: float      # -1 到 1
    confidence: float
    impact_level: str           # high / medium / low
    key_points: List[str]
    entities: List[str]         # 提及的股票/公司
    category: str               # 政策/财报/行业/其他

NEWS_ANALYZER_PROMPT = """
分析以下新闻对股票{ticker}的影响。

新闻列表：
{news_list}

请以JSON格式输出分析结果：
{{
  "overall_sentiment": -1到1之间的分数 (负面到正面),
  "confidence": 0到1之间的置信度,
  "impact_level": "high" / "medium" / "low",
  "key_points": ["要点1", "要点2", "要点3"],
  "category": "政策" / "财报" / "行业" / "其他",
  "reasoning": "简短的分析理由"
}}
"""

class NewsAnalyzer:
    """新闻情感分析器"""

    def __init__(self, llm_client):
        self.llm = llm_client

    async def analyze(self, ticker: str, news_items: List[dict]) -> NewsSentiment:
        """分析新闻情感"""
        news_text = "\n".join([
            f"- [{n['source']}] {n['title']}: {n['summary']}"
            for n in news_items
        ])

        prompt = NEWS_ANALYZER_PROMPT.format(
            ticker=ticker,
            news_list=news_text
        )

        response = await self.llm.chat(prompt)

        try:
            result = json.loads(response)
            return NewsSentiment(
                title=news_items[0]['title'] if news_items else "",
                summary=result.get("reasoning", ""),
                sentiment_score=result["overall_sentiment"],
                confidence=result["confidence"],
                impact_level=result["impact_level"],
                key_points=result["key_points"],
                entities=[ticker],
                category=result["category"]
            )
        except (json.JSONDecodeError, KeyError) as e:
            # 解析失败返回中性
            return NewsSentiment(
                title="",
                summary="分析失败",
                sentiment_score=0.0,
                confidence=0.0,
                impact_level="low",
                key_points=[],
                entities=[ticker],
                category="其他"
            )
```

---

## 触发机制设计

### 双触发架构

```
+----------------------------------------------------------------+
|                      Agent 触发机制                             |
|                                                                |
|   +-------------------+          +-------------------+         |
|   | 定时触发 (主动)    |          | 事件触发 (被动)   |         |
|   | ----------------- |          | ----------------- |         |
|   | * 每5分钟常规扫描  |          | * 交易量突增      |         |
|   | * 开盘前预分析     |          | * 价格急涨急跌    |         |
|   | * 日终复盘        |          | * 逼近涨跌停      |         |
|   +---------+---------+          | * 大单异动        |         |
|             |                    | * 板块联动        |         |
|             |                    +---------+---------+         |
|             |                              |                   |
|             v                              v                   |
|   +----------------------------------------------------+       |
|   |             Event Bus (Redis Pub/Sub)              |       |
|   +----------------------------------------------------+       |
|                            |                                   |
|                            v                                   |
|                  +-------------------+                         |
|                  | Agent Orchestrator|                         |
|                  +-------------------+                         |
+----------------------------------------------------------------+
```

### 事件监控器配置

| 事件类型 | 触发条件 | 优先级 | 防抖时间 |
|----------|----------|--------|----------|
| 量能突增 | 1分钟成交量 > 前5分钟均量 x 3 | 高 | 5分钟 |
| 价格急动 | 1分钟涨跌幅 > 2% | 高 | 5分钟 |
| 逼近涨跌停 | 距离涨跌停 < 1% | 紧急 | 无防抖 |
| 大单异动 | 单笔成交 > 50万元 | 中 | 5分钟 |
| 板块联动 | 同板块3只以上同向异动 | 中 | 5分钟 |

> **TODO**: 以上阈值需根据实盘数据持续调优

---

## API设计

### RESTful接口

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/api/portfolio` | 获取持仓与盈亏 |
| GET | `/api/portfolio/history` | 资产历史曲线 |
| GET | `/api/trades` | 交易记录列表 |
| GET | `/api/trades/{id}` | 单笔交易详情 |
| GET | `/api/decisions` | AI决策历史 |
| GET | `/api/decisions/{id}` | 决策详情与推理链 |
| POST | `/api/decisions/{id}/approve` | 人工确认执行 |
| POST | `/api/decisions/{id}/reject` | 人工拒绝 |
| GET | `/api/watchlist` | 关注股票列表 |
| POST | `/api/watchlist` | 添加关注 |
| DELETE | `/api/watchlist/{ticker}` | 移除关注 |
| GET | `/api/settings` | 获取系统设置 |
| PUT | `/api/settings` | 更新设置 |
| POST | `/api/mode` | 切换自动/手动模式 |

### WebSocket接口

| 端点 | 推送内容 |
|------|----------|
| `/ws/realtime` | 实时行情、决策通知、风控告警 |

### 消息格式

```json
{
  "type": "decision | quote | alert | trade",
  "timestamp": "2025-01-16T10:30:00+08:00",
  "data": { ... }
}
```

---

## 数据模型

### 核心表结构

```sql
-- 市场配置表
CREATE TABLE markets (
    id TEXT PRIMARY KEY,         -- CN_SH, CN_SZ, HK, US
    name TEXT NOT NULL,          -- A股-上海, A股-深圳, 港股, 美股
    currency TEXT NOT NULL,      -- CNY, HKD, USD
    settlement TEXT NOT NULL,    -- T+0, T+1
    has_price_limit INTEGER,     -- 1=有涨跌停, 0=无
    price_limit_pct REAL,        -- 涨跌停幅度 (如 0.1 = 10%)
    trading_hours TEXT,          -- JSON: 交易时间段
    min_lot_size INTEGER,        -- 最小交易单位
    stamp_duty_rate REAL,        -- 印花税率
    commission_rate REAL,        -- 佣金率
    data_source TEXT,            -- akshare, yfinance
    broker_api TEXT              -- qmt, futu, tiger, ibkr
);

-- 持仓表
CREATE TABLE positions (
    id INTEGER PRIMARY KEY,
    market_id TEXT NOT NULL,     -- 关联市场
    ticker TEXT NOT NULL,
    name TEXT,
    quantity INTEGER,
    available_quantity INTEGER,  -- 可卖数量(T+1时有差异)
    cost_price REAL,
    cost_currency TEXT,          -- 成本货币
    current_price REAL,
    profit_loss REAL,
    profit_loss_local REAL,      -- 本币盈亏
    updated_at TIMESTAMP,
    FOREIGN KEY (market_id) REFERENCES markets(id)
);

-- 交易记录表
CREATE TABLE trades (
    id INTEGER PRIMARY KEY,
    market_id TEXT NOT NULL,     -- 关联市场
    ticker TEXT NOT NULL,
    direction TEXT,  -- BUY / SELL
    quantity INTEGER,
    price REAL,
    currency TEXT,               -- 交易货币
    amount REAL,
    amount_local REAL,           -- 本币金额
    commission REAL,
    stamp_duty REAL,
    other_fees REAL,             -- 其他费用
    decision_id INTEGER,
    status TEXT,  -- PENDING / FILLED / CANCELLED
    created_at TIMESTAMP,
    filled_at TIMESTAMP,
    FOREIGN KEY (market_id) REFERENCES markets(id)
);

-- AI决策记录表
CREATE TABLE decisions (
    id INTEGER PRIMARY KEY,
    market_id TEXT NOT NULL,     -- 关联市场
    ticker TEXT NOT NULL,
    action TEXT,  -- BUY / SELL / HOLD
    confidence REAL,
    reasoning TEXT,  -- JSON: 推理链
    proposal TEXT,   -- JSON: 完整提案
    risk_decision TEXT,  -- APPROVED / REJECTED
    risk_comment TEXT,
    trigger_type TEXT,  -- SCHEDULED / EVENT
    trigger_event TEXT,
    mode TEXT,  -- AUTO / MANUAL
    approved_at TIMESTAMP,
    created_at TIMESTAMP,
    FOREIGN KEY (market_id) REFERENCES markets(id)
);

-- 新闻舆情表
CREATE TABLE news (
    id INTEGER PRIMARY KEY,
    ticker TEXT,
    title TEXT,
    content TEXT,
    source TEXT,
    sentiment_score REAL,  -- -1 到 1
    published_at TIMESTAMP,
    fetched_at TIMESTAMP
);

-- 系统设置表
CREATE TABLE settings (
    key TEXT PRIMARY KEY,
    value TEXT,
    updated_at TIMESTAMP
);
```

### 数据仓库抽象设计

预留数据库演进路径，Phase 1使用SQLite，后续可无缝切换至时序数据库：

```python
from abc import ABC, abstractmethod
from typing import List
from datetime import datetime

class QuoteRepository(ABC):
    """行情数据仓库抽象基类"""

    @abstractmethod
    def save_klines(self, ticker: str, klines: List[KLine]) -> None:
        """保存K线数据"""
        pass

    @abstractmethod
    def get_klines(self, ticker: str, start: datetime, end: datetime) -> List[KLine]:
        """查询K线数据"""
        pass

    @abstractmethod
    def get_latest_quote(self, ticker: str) -> Quote:
        """获取最新行情"""
        pass


class SQLiteQuoteRepository(QuoteRepository):
    """Phase 1: SQLite实现 - 简单可靠"""
    pass


class TimescaleQuoteRepository(QuoteRepository):
    """Phase 2+: TimescaleDB实现 - 时序查询优化 (预留)"""
    pass
```

**演进路径**：
- Phase 1: SQLite (数据量 < 1000万条)
- Phase 2: 行情数据分离至 TimescaleDB/QuestDB
- Phase 3: 持仓/交易迁移至 PostgreSQL

---

## DeepSeek交互格式

### 交易指令Schema

```json
{
  "analysis_summary": "简短的市场分析摘要",
  "reasoning_trace": [
    "1. 观察到主力资金连续3日净流入",
    "2. 技术面MACD形成金叉",
    "3. 新闻面: 行业利好政策出台"
  ],
  "decision": "BUY",
  "confidence_score": 0.85,
  "action_params": {
    "ticker": "600519.SH",
    "order_type": "LIMIT",
    "limit_price": 1750.00,
    "quantity_ratio": 0.1,
    "validity": "DAY"
  },
  "risk_assessment": {
    "stop_loss_price": 1700.00,
    "take_profit_price": 1850.00,
    "max_drawdown_tolerance": 0.02
  }
}
```

### System Prompt要点

- 强制JSON输出格式
- **动态注入当前市场规则** (T+0/T+1, 涨跌停等)
- 包含当前持仓上下文
- 包含大盘/指数风险指标
- 要求显式推理链
- 注入市场特定的交易时间约束

### LLM上下文限制

避免传递过多数据导致token浪费和幻觉：

```python
RESEARCHER_CONTEXT_LIMITS = {
    "max_klines": 5,           # 最多5根K线
    "max_news_items": 3,       # 最多3条新闻
    "max_indicators": 5,       # 最多5个技术指标 (MA, MACD, RSI等)
    "exclude_fields": [
        "historical_prices",   # 排除过多历史数据
        "full_financial_report"
    ]
}

def build_researcher_context(ticker: str) -> dict:
    """构建精简的Researcher输入上下文"""
    return {
        "ticker": ticker,
        "recent_klines": get_recent_klines(ticker, limit=5),
        "key_indicators": get_key_indicators(ticker),
        "latest_news": get_latest_news(ticker, limit=3),
        "current_position": get_position_summary(ticker),
    }
```

### LLM输出校验

使用Pydantic进行严格校验，异常时回退HOLD：

```python
from pydantic import BaseModel, validator
from typing import Literal, List

class TradingDecision(BaseModel):
    action: Literal["BUY", "SELL", "HOLD"]
    confidence_score: float
    ticker: str
    reasoning_trace: List[str]

    @validator("confidence_score")
    def validate_confidence(cls, v):
        if not 0 <= v <= 1:
            raise ValueError("置信度必须在0-1之间")
        return v

    @validator("reasoning_trace")
    def validate_reasoning(cls, v):
        if len(v) < 2:
            raise ValueError("推理链至少需要2个步骤")
        return v


def safe_parse_llm_decision(response: str) -> TradingDecision:
    """安全解析LLM输出，异常时默认HOLD"""
    try:
        data = json.loads(response)
        return TradingDecision(**data)
    except (json.JSONDecodeError, ValidationError) as e:
        logger.warning(f"LLM输出异常，回退HOLD: {e}")
        return TradingDecision(
            action="HOLD",
            confidence_score=0,
            ticker="",
            reasoning_trace=["LLM输出解析失败", "自动回退HOLD"]
        )
```

### LLM异常处理

Phase 1 采用简单策略：LLM调用失败或解析异常时，直接回退为 HOLD 决策。

```python
def safe_analyze(ticker: str) -> TradingDecision:
    """安全调用LLM分析，异常时回退HOLD"""
    try:
        response = llm_client.analyze(ticker)
        return parse_decision(response)
    except (LLMError, ValidationError) as e:
        logger.warning(f"LLM调用异常，回退HOLD: {e}")
        return TradingDecision(
            action="HOLD",
            confidence_score=0,
            ticker=ticker,
            reasoning_trace=["LLM调用或解析失败", "自动回退HOLD"]
        )
```

> 复杂的降级策略（连续失败计数、规则兜底等）留待实战经验积累后再实现。

---

## 风控机制

### 硬编码熔断规则

| 规则 | 阈值 | 动作 |
|------|------|------|
| 单日亏损限额 | 净值回撤 > 2% | 强制平仓，停止交易 |
| 单笔交易上限 | 单笔 > 总资产5% | 拒绝执行 |
| 下单频率锁 | 同股票5分钟内 | 最多下单1次 |
| 单日交易次数 | 超过10次 | 拒绝新开仓 |
| 仓位上限 | 单只股票 > 30% | 拒绝加仓 |
| 总仓位上限 | 总仓位 > 90% | 拒绝开新仓 |
| 隔夜持仓上限 | 收盘时 > 60% | 提示减仓 |
| 连续亏损保护 | 连续3笔亏损 | 暂停交易1小时 |
| API异常 | 连续3次错误/超时 | 系统挂起，发送告警 |

详细参数配置见 `config/risk_rules.yaml`

### 涨跌停拦截 (仅A股)

```python
def check_limit_price(market_id: str, ticker: str, direction: str) -> bool:
    """检查是否触及涨跌停，阻止无效下单 (仅A股市场生效)"""
    market = get_market_config(market_id)

    # 港股/美股无涨跌停限制
    if not market.has_price_limit:
        return True

    quote = get_realtime_quote(ticker)

    if direction == "BUY" and quote.price >= quote.limit_up:
        return False  # 涨停，无法买入

    if direction == "SELL" and quote.price <= quote.limit_down:
        return False  # 跌停，无法卖出

    return True
```

### T+1持仓检查 (仅A股)

```python
def check_sellable(market_id: str, ticker: str, quantity: int) -> bool:
    """检查是否有足够可卖持仓 (T+1市场需检查)"""
    market = get_market_config(market_id)
    position = get_position(market_id, ticker)

    # T+0市场: 全部持仓可卖
    if market.settlement == "T+0":
        return position.quantity >= quantity

    # T+1市场: 只有available_quantity可卖
    return position.available_quantity >= quantity
```

---

## Dashboard布局

```
+----------------------------------------------------------------+
|  AlphaMate Dashboard    [A股|港股|美股]         [自动模式 ON]   |
+----------------------------------------------------------------+
|  +---------------------+  +--------------------------------+   |
|  | 总资产: Y158,320    |  | 收益曲线                        |   |
|  | 今日盈亏: +Y1,230   |  | ~~~~~~~~~~~~/\~~~              |   |
|  | 持仓数量: 5只       |  |            /  \  /\            |   |
|  | 可用资金: Y32,500   |  | ~~~~~~~~~~     \/  \~~~~~~     |   |
|  +---------------------+  +--------------------------------+   |
+----------------------------------------------------------------+
|  +-- 持仓列表 -----------------------------------------------+  |
|  | 股票      成本    现价    盈亏      仓位    操作          |  |
|  | 贵州茅台   1720    1755   +2.03%    20%    [卖出]         |  |
|  | 宁德时代   185     178    -3.78%    15%    [加仓]         |  |
|  +-----------------------------------------------------------+  |
+------------------------+----------------------------------------+
|  +-- AI决策面板 ------+ | +-- 新闻舆情 ---------------------+  |
|  | 最新决策           | | | * 茅台Q3营收超预期 [+0.7情绪]   |  |
|  | [买入] 比亚迪      | | | * 新能源补贴政策延续 [+0.5]     |  |
|  | 置信度: 78%        | | | * 美联储维持利率 [+0.2]         |  |
|  | ------------       | | +----------------------------------+  |
|  | 推理链:            | | +-- 风控状态 ---------------------+  |
|  | 1.资金流入持续3日  | | | 仓位: ========-- 78%            |  |
|  | 2.技术面MACD金叉   | | | 今日回撤: 0.8% (限2%)           |  |
|  | 3.新能源板块轮动   | | | 状态: 正常                      |  |
|  |                    | | | 熔断: 未触发                    |  |
|  | [确认执行] [拒绝]  | | +----------------------------------+  |
|  +--------------------+ |                                       |
+------------------------+----------------------------------------+
```

---

## 部署架构

### 本地开发环境

```
+------------------------------------------+
|         开发机 (macOS/Linux)              |
|  +-------------+    +-------------+      |
|  |  Frontend   |    |   Backend   |      |
|  |  localhost  |    |  localhost  |      |
|  |    :3000    |    |    :8000    |      |
|  +-------------+    +-------------+      |
|         |                 |              |
|         +--------+--------+              |
|                  v                       |
|  +------------------------------------+  |
|  |  SQLite: ./data/alphamate.db      |  |
|  |  Redis:  localhost:6379           |  |
|  +------------------------------------+  |
+------------------------------------------+
           |
           v (外部API)
     +-----------+
     | DeepSeek  |
     |   API     |
     +-----------+
```

### 生产部署 (个人服务器)

```
+------------------------------------------+
|         个人服务器/工作站                  |
|  +------------------------------------+  |
|  |         Docker Compose             |  |
|  |  +-----------+  +-----------+      |  |
|  |  | Frontend  |  | Backend   |      |  |
|  |  |   :3000   |  |   :8000   |      |  |
|  |  +-----------+  +-----------+      |  |
|  |  +-----------+  +-----------+      |  |
|  |  |   Redis   |  |  Volumes  |      |  |
|  |  |   :6379   |  | (SQLite)  |      |  |
|  |  +-----------+  +-----------+      |  |
|  +------------------------------------+  |
+------------------------------------------+
```

---

## 多市场配置

### 市场配置文件 (config/markets.yaml)

```yaml
markets:
  CN_SH:
    name: "A股-上海"
    currency: CNY
    settlement: T+1
    price_limit:
      enabled: true
      main_board: 0.10      # 主板 10%
      star_market: 0.20     # 科创板 20%
    trading_hours:
      - start: "09:30"
        end: "11:30"
      - start: "13:00"
        end: "15:00"
    timezone: "Asia/Shanghai"
    min_lot_size: 100
    fees:
      stamp_duty: 0.0005    # 卖出 0.05%
      commission: 0.00025   # 双向 0.025%
    data_source: akshare
    broker_api: qmt

  CN_SZ:
    name: "A股-深圳"
    currency: CNY
    settlement: T+1
    price_limit:
      enabled: true
      main_board: 0.10
      chinext: 0.20         # 创业板 20%
    trading_hours:
      - start: "09:30"
        end: "11:30"
      - start: "13:00"
        end: "15:00"
    timezone: "Asia/Shanghai"
    min_lot_size: 100
    fees:
      stamp_duty: 0.0005
      commission: 0.00025
    data_source: akshare
    broker_api: qmt

  # 港股/美股配置：未来扩展时参考A股配置格式
  # 详见 docs/future-enhancements.md
```

### 市场适配器接口

```python
from abc import ABC, abstractmethod

class MarketAdapter(ABC):
    """市场适配器抽象基类"""

    @abstractmethod
    def get_quote(self, ticker: str) -> Quote:
        """获取实时行情"""
        pass

    @abstractmethod
    def get_history(self, ticker: str, period: str) -> DataFrame:
        """获取历史数据"""
        pass

    @abstractmethod
    def place_order(self, order: Order) -> OrderResult:
        """下单"""
        pass

    @abstractmethod
    def get_positions(self) -> List[Position]:
        """获取持仓"""
        pass

    @abstractmethod
    def is_trading_time(self) -> bool:
        """是否在交易时间"""
        pass


class CNMarketAdapter(MarketAdapter):
    """A股市场适配器"""
    def __init__(self, config: dict):
        self.data_source = AkShareClient()
        self.broker = QMTClient(config['broker_api'])

# 港股/美股适配器：未来扩展时实现，参考 CNMarketAdapter
```

### 市场选择与切换

```python
class MarketManager:
    """市场管理器 - 单例模式"""

    def __init__(self):
        self.adapters = {}
        self.current_market = None

    def register_market(self, market_id: str, adapter: MarketAdapter):
        self.adapters[market_id] = adapter

    def switch_market(self, market_id: str):
        """切换当前活动市场"""
        if market_id not in self.adapters:
            raise ValueError(f"Unknown market: {market_id}")
        self.current_market = self.adapters[market_id]

    def get_current_market(self) -> MarketAdapter:
        return self.current_market
```

---

## 策略优化Agent (Strategy Optimizer)

### 架构概览

基于 Claude Agent SDK Python 实现的对话式策略优化助手，支持配置文件和Agent Prompt的智能优化。

```
+------------------------------------------------------------------+
|                    Frontend (Next.js)                             |
|  +---------------------------+  +-----------------------------+   |
|  | Strategy Optimizer Panel  |  | Config Preview/Diff View    |   |
|  | (Multi-turn Chat UI)      |  | (YAML/TXT rendering)        |   |
|  +---------------------------+  +-----------------------------+   |
|               |  WebSocket (/ws/optimizer/{session_id})           |
+---------------+---------------------------------------------------+
                |
                v
+------------------------------------------------------------------+
|                    Backend (FastAPI)                              |
|  +------------------------------------------------------------+  |
|  |              Strategy Optimizer Agent                       |  |
|  |              (Claude Agent SDK Python)                      |  |
|  |                                                             |  |
|  |   +-------------------+   +-------------------+             |  |
|  |   | ClaudeSDKClient   |   | Custom MCP Tools  |             |  |
|  |   | (Multi-turn)      |   | (In-process)      |             |  |
|  |   +-------------------+   +-------------------+             |  |
|  +------------------------------------------------------------+  |
|                                                                   |
|  +-------------------+  +-------------------+  +---------------+  |
|  | Session Manager   |  | Config Service    |  | Backtest      |  |
|  | (Redis)           |  | (YAML/TXT I/O)    |  | Service       |  |
|  +-------------------+  +-------------------+  +---------------+  |
+------------------------------------------------------------------+
```

### 四阶段对话流程

```
+----------------------------------------------------------------+
|                    Strategy Optimizer Flow                      |
|                                                                 |
|   PHASE 1: UNDERSTAND (理解需求)                                 |
|   +----------------------------------------------------------+  |
|   | - 询问用户目标和痛点                                       |  |
|   | - 确定要优化的配置/Prompt                                  |  |
|   | - 收集上下文信息 (交易历史、当前策略效果)                    |  |
|   +----------------------------------------------------------+  |
|                            |                                    |
|                            v                                    |
|   PHASE 2: PROPOSE (提出方案)                                   |
|   +----------------------------------------------------------+  |
|   | - 读取当前配置 (read_config)                               |  |
|   | - 设计修改方案                                             |  |
|   | - 暂存修改 (modify_config)                                 |  |
|   | - 展示 BEFORE vs AFTER 对比                                |  |
|   +----------------------------------------------------------+  |
|                            |                                    |
|                            v                                    |
|   PHASE 3: CONFIRM (验证确认)                                   |
|   +----------------------------------------------------------+  |
|   | - 可选：运行回测验证 (run_backtest)                        |  |
|   | - 验证配置有效性 (validate_changes)                        |  |
|   | - 显示验证结果                                             |  |
|   | - 请求用户批准                                             |  |
|   +----------------------------------------------------------+  |
|                            |                                    |
|                            v                                    |
|   PHASE 4: APPLY (应用变更)                                     |
|   +----------------------------------------------------------+  |
|   | - 仅在用户明确批准后执行                                    |  |
|   | - 创建配置备份                                             |  |
|   | - 应用变更 (apply_changes)                                 |  |
|   | - 确认变更已生效                                           |  |
|   +----------------------------------------------------------+  |
+----------------------------------------------------------------+
```

### 自定义MCP工具

| 工具名 | 功能 | 参数 | 返回值 |
|-------|------|-----|--------|
| `read_config` | 读取配置文件 | file_type, prompt_name | 当前配置内容 |
| `modify_config` | 暂存修改 (不立即应用) | file_type, changes, new_content | Diff预览 |
| `validate_changes` | 验证配置有效性 | file_type, staged_changes | 验证结果 |
| `run_backtest` | 运行回测验证 | ticker, period_days, use_staged_config | 回测指标 |
| `apply_changes` | 应用已暂存的变更 | file_type, create_backup | 应用结果 |
| `get_optimization_context` | 获取当前交易上下文 | - | 持仓/交易/绩效摘要 |

#### 工具定义示例

```python
from typing import Any

TOOL_DEFINITIONS = [
    {
        "name": "read_config",
        "description": "读取配置文件内容。支持 risk_rules.yaml、cn_special_rules.yaml 和 prompts/*.txt",
        "input_schema": {
            "type": "object",
            "properties": {
                "file_type": {
                    "type": "string",
                    "enum": ["risk_rules", "cn_special_rules", "prompt"],
                    "description": "配置文件类型"
                },
                "prompt_name": {
                    "type": "string",
                    "enum": ["bull_researcher", "bear_researcher", "financial_cot"],
                    "description": "Prompt名称 (当file_type=prompt时必填)"
                }
            },
            "required": ["file_type"]
        }
    },
    {
        "name": "modify_config",
        "description": "暂存配置修改，不会立即应用。返回修改前后的对比。",
        "input_schema": {
            "type": "object",
            "properties": {
                "file_type": {
                    "type": "string",
                    "enum": ["risk_rules", "cn_special_rules", "prompt"]
                },
                "changes": {
                    "type": "object",
                    "description": "YAML文件的修改 (path -> new_value)"
                },
                "prompt_name": {
                    "type": "string",
                    "description": "Prompt名称"
                },
                "new_content": {
                    "type": "string",
                    "description": "Prompt的完整新内容"
                }
            },
            "required": ["file_type"]
        }
    },
    {
        "name": "apply_changes",
        "description": "应用已暂存的变更。需要用户明确批准后才能调用。",
        "input_schema": {
            "type": "object",
            "properties": {
                "file_type": {
                    "type": "string",
                    "enum": ["risk_rules", "cn_special_rules", "prompt"]
                },
                "create_backup": {
                    "type": "boolean",
                    "default": True,
                    "description": "是否创建备份"
                }
            },
            "required": ["file_type"]
        }
    }
]
```

### WebSocket协议

#### 端点

```
/ws/optimizer/{session_id}
```

#### 客户端 → 服务器消息

```json
{
    "type": "user_message" | "interrupt" | "approval" | "ping" | "get_state",
    "message_id": "optional-client-id",
    "content": "用户消息内容",
    "approval_type": "apply" | "reject"
}
```

#### 服务器 → 客户端消息

```json
{
    "type": "ack" | "assistant_text" | "tool_use" | "tool_result" |
            "turn_complete" | "config_preview" | "validation_result" |
            "backtest_result" | "state_update" | "error" | "pong",
    "timestamp": "ISO datetime",
    "content": "消息内容",
    "tool_name": "工具名称 (可选)",
    "tool_use_id": "工具使用ID (可选)",
    "is_error": false
}
```

#### 消息流示例

```
Client                          Server
  |                                |
  |--- user_message ------------->|
  |<-- ack -----------------------|
  |<-- assistant_text (streaming)-|
  |<-- tool_use (read_config) ----|
  |<-- tool_result ---------------|
  |<-- assistant_text ------------|
  |<-- tool_use (modify_config) --|
  |<-- tool_result (diff preview)-|
  |<-- assistant_text ------------|
  |<-- state_update --------------|
  |                                |
  |--- approval (apply) --------->|
  |<-- approval_set --------------|
  |                                |
```

### 会话管理

#### 会话状态模型

```python
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Any

class SessionPhase(Enum):
    """会话阶段"""
    UNDERSTAND = "understand"   # 理解需求
    PROPOSE = "propose"         # 提出方案
    CONFIRM = "confirm"         # 验证确认
    APPLY = "apply"             # 应用变更
    COMPLETED = "completed"     # 已完成

@dataclass
class SessionState:
    """会话状态"""
    session_id: str
    user_id: str
    phase: SessionPhase
    staged_changes: dict[str, Any]      # 暂存的修改
    conversation_turns: int
    user_approved: bool
    created_at: str
    updated_at: str
```

#### 会话生命周期

```
创建会话 (POST /api/optimizer/sessions)
    |
    v
WebSocket 连接 (/ws/optimizer/{session_id})
    |
    v
多轮对话 (UNDERSTAND → PROPOSE → CONFIRM)
    |
    v
用户批准/拒绝
    |
    +---> 批准: APPLY阶段 → 应用变更 → COMPLETED
    |
    +---> 拒绝: 清除暂存 → 返回UNDERSTAND
    |
    v
会话结束 (DELETE /api/optimizer/sessions/{session_id})
```

### 钩子与安全机制

#### PreToolUse 钩子

```python
async def pre_tool_safety_check(
    tool_name: str,
    tool_input: dict,
    session_id: str
) -> tuple[bool, str]:
    """
    工具调用前的安全检查

    Returns:
        (allowed, reason): 是否允许调用及原因
    """
    # 1. apply_changes 需要用户批准
    if tool_name == "apply_changes":
        session = await get_session(session_id)
        if not session.user_approved:
            return False, "需要用户批准后才能应用变更"

    # 2. 检查文件类型是否允许
    file_type = tool_input.get("file_type")
    if file_type and file_type not in ALLOWED_CONFIG_TYPES:
        return False, f"不允许修改此配置类型: {file_type}"

    # 3. 防止路径遍历攻击
    for value in tool_input.values():
        if isinstance(value, str) and ".." in value:
            return False, "检测到路径遍历尝试"

    return True, "通过安全检查"
```

#### PostToolUse 钩子

```python
async def post_tool_audit_log(
    tool_name: str,
    tool_input: dict,
    tool_result: dict,
    session_id: str
):
    """
    工具调用后的审计日志
    """
    await log_tool_usage(
        session_id=session_id,
        tool_name=tool_name,
        input_summary=summarize_input(tool_input),
        output_summary=summarize_output(tool_result),
        timestamp=datetime.now(),
        success=not tool_result.get("is_error", False)
    )
```

### REST API端点

| 方法 | 端点 | 说明 |
|------|------|------|
| POST | `/api/optimizer/sessions` | 创建新会话 |
| GET | `/api/optimizer/sessions/{id}` | 获取会话状态 |
| DELETE | `/api/optimizer/sessions/{id}` | 删除会话 |
| GET | `/api/optimizer/sessions` | 列出所有会话 |
| POST | `/api/optimizer/sessions/{id}/chat` | 发送消息 (非流式) |
| GET | `/api/optimizer/sessions/{id}/staged-changes` | 获取暂存变更 |
| POST | `/api/optimizer/sessions/{id}/discard-changes` | 丢弃暂存变更 |
| POST | `/api/optimizer/sessions/{id}/approve` | 设置批准状态 |
| POST | `/api/optimizer/sessions/{id}/tools/execute` | 直接执行工具 |
| GET | `/api/optimizer/config/{file_type}` | 获取配置文件 |
| GET | `/api/optimizer/config/backups` | 列出配置备份 |

### 文件结构

```
backend/app/agents/strategy_optimizer/
├── __init__.py
├── agent.py              # 主Agent实现 (ClaudeSDKClient封装)
├── tools.py              # 自定义MCP工具定义与实现
├── hooks.py              # PreToolUse/PostToolUse钩子
├── session_manager.py    # 会话状态管理 (Redis)
└── prompts/
    └── system_prompt.py  # Agent系统提示词

backend/app/api/optimizer.py              # REST API端点
backend/app/websockets/optimizer_ws.py    # WebSocket处理器
backend/app/services/config_file_service.py  # 配置文件服务

config/prompts/                           # Agent Prompt模板
├── bull_researcher.txt
├── bear_researcher.txt
└── financial_cot.txt

config/backups/                           # 配置备份目录
└── .gitkeep
```

### 决策干预点覆盖

| 干预类型 | 干预项 | 支持方式 | 对应工具 |
|---------|--------|---------|---------|
| **事前配置** | 风控规则 | 直接修改 | `modify_config` (risk_rules.yaml) |
| | Agent Prompt | 直接修改 | `modify_config` (prompts/*.txt) |
| | 事件阈值 | 直接修改 | `modify_config` (risk_rules.yaml → event_triggers) |
| | A股特殊规则 | 直接修改 | `modify_config` (cn_special_rules.yaml) |
| **运行时干预** | 模式切换 | 推荐配置 | 建议修改，Dashboard执行 |
| | 决策审批 | 推荐配置 | 建议修改，Dashboard执行 |
| **事后优化** | 回测验证 | 直接执行 | `run_backtest` |
| | 审计分析 | 读取上下文 | `get_optimization_context` |
