# AlphaMate 未来增强功能

本文档记录已设计但延后实现的功能，便于后续迭代时参考。

---

## 情景记忆系统 (Phase 3+)

基于历史交易案例的相似情境检索，帮助Agent参考过往决策。

### 设计目标

- 存储每次交易的完整上下文（触发原因、市场环境、决策推理链、最终结果）
- 支持相似情境检索（基于向量相似度）
- 30天滚动窗口，自动清理过期数据

### 数据结构

```python
@dataclass
class Episode:
    """交易案例"""
    episode_id: str
    ticker: str
    action: str                    # BUY / SELL / HOLD
    context: dict                  # 决策时的市场环境
    reasoning_trace: List[str]     # 推理链
    outcome: TradeOutcome          # 交易结果
    created_at: datetime

@dataclass
class TradeOutcome:
    """交易结果（事后填充）"""
    entry_price: float
    exit_price: Optional[float]
    holding_days: int
    pnl: float
    pnl_pct: float
    max_drawdown: float
```

### 相似度计算

Phase 3 先用简单规则，后续可升级为向量检索：

```python
class EpisodicMemory:
    """情景记忆 - 历史交易案例库"""

    def retrieve_similar(self, ticker: str, situation: dict, top_k: int = 3) -> List[Episode]:
        """检索相似历史情境"""
        candidates = self._load_recent_episodes(ticker, days=30)
        scored = [(ep, self._similarity(ep, situation)) for ep in candidates]
        scored.sort(key=lambda x: x[1], reverse=True)
        return [ep for ep, _ in scored[:top_k]]

    def _similarity(self, episode: Episode, situation: dict) -> float:
        """计算情境相似度 (简单规则版)"""
        score = 0.0
        # 趋势相同
        if episode.context.get("trend") == situation.get("trend"):
            score += 0.3
        # 量能相近
        if abs(episode.context.get("volume_ratio", 1) - situation.get("volume_ratio", 1)) < 0.5:
            score += 0.3
        # 情绪相近
        if episode.context.get("sentiment_bucket") == situation.get("sentiment_bucket"):
            score += 0.4
        return score
```

### 向量检索升级路径

1. 使用 sentence-transformers 对 context 进行向量化
2. 存储到 Faiss / Milvus / Qdrant
3. 检索时计算余弦相似度

---

## 语义记忆系统 (Phase 3+)

长期积累的抽象交易规则和模式。

### 设计目标

- 从历史交易中自动提取规则（如"连续3天放量上涨后常回调"）
- 支持手动添加经验法则
- 为Agent提供规则库参考

### 数据结构

```python
@dataclass
class Pattern:
    """学到的模式"""
    pattern_id: str
    name: str
    description: str
    conditions: dict              # 触发条件
    expected_outcome: str         # 预期结果
    confidence: float             # 置信度
    sample_count: int             # 样本数量
    last_updated: datetime

@dataclass
class Rule:
    """风险经验法则"""
    rule_id: str
    name: str
    condition: str                # 条件表达式
    action: str                   # 建议动作
    priority: int                 # 优先级
    source: str                   # 来源（手动/自动提取）

@dataclass
class SemanticMemory:
    """语义记忆"""
    learned_patterns: List[Pattern]
    risk_heuristics: List[Rule]
    market_regimes: List[Regime]

    def get_applicable_rules(self, situation: dict) -> List[Rule]:
        """获取适用于当前情境的规则"""
        return [r for r in self.risk_heuristics if self._matches(r, situation)]
```

### 规则自动提取

使用 LLM 分析历史交易，提取共性模式：

```python
PATTERN_EXTRACTION_PROMPT = """
分析以下{count}笔交易案例，提取共性模式：

{episodes}

请输出：
1. 成功交易的共性特征
2. 失败交易的共性特征
3. 可总结的交易规则（if-then格式）
"""
```

---

## 港股市场支持 (Phase 4+)

### 市场配置

```yaml
HK:
  name: "港股"
  currency: HKD
  settlement: T+0
  price_limit:
    enabled: false
  trading_hours:
    - start: "09:30"
      end: "12:00"
    - start: "13:00"
      end: "16:00"
  timezone: "Asia/Hong_Kong"
  min_lot_size: 1                 # 港股无固定手数，按股数交易
  fees:
    stamp_duty: 0.0013            # 双向 0.13%
    commission: 0.0003            # 双向约 0.03%
    trading_fee: 0.00005          # 交易费
    settlement_fee: 0.00002       # 交收费
  data_source: akshare            # 或 futu
  broker_api: futu                # 富途OpenAPI / 老虎API
```

### 市场适配器

```python
class HKMarketAdapter(MarketAdapter):
    """港股市场适配器"""

    def __init__(self, config: dict):
        self.data_source = AkShareClient()  # 或 FutuClient
        self.broker = FutuClient(config['broker_api'])

    def get_quote(self, ticker: str) -> Quote:
        # 港股代码格式: 00700.HK
        pass

    def is_trading_time(self) -> bool:
        # 注意港股午休 12:00-13:00
        pass
```

### 特殊规则

- 无涨跌停限制
- T+0 交易（当日买入可当日卖出）
- 碎股交易（可买卖非整手股票，但流动性差）
- 注意港股通 vs 直接港股的差异

---

## 美股市场支持 (Phase 4+)

### 市场配置

```yaml
US:
  name: "美股"
  currency: USD
  settlement: T+0                  # 实际是 T+2 交收，但可当日交易
  price_limit:
    enabled: false
  trading_hours:
    - start: "09:30"
      end: "16:00"
  timezone: "America/New_York"
  min_lot_size: 1                  # 可买1股
  fees:
    stamp_duty: 0
    commission: 0                  # 多数券商免佣
    sec_fee: 0.0000278             # SEC费（仅卖出）
  data_source: yfinance
  broker_api: ibkr                 # 盈透IBKR / 老虎 / Alpaca
```

### 市场适配器

```python
class USMarketAdapter(MarketAdapter):
    """美股市场适配器"""

    def __init__(self, config: dict):
        self.data_source = YFinanceClient()
        self.broker = IBKRClient(config['broker_api'])

    def is_trading_time(self) -> bool:
        # 注意时区转换：美东时间 09:30-16:00
        # 对应北京时间 21:30-04:00 (冬令时) / 22:30-05:00 (夏令时)
        pass
```

### 特殊规则

- 无涨跌停限制
- 盘前盘后交易（04:00-09:30, 16:00-20:00 美东时间）
- PDT规则（Pattern Day Trader）：账户 < $25,000 时，5天内最多3次日内交易
- 注意美股 ADR（如中概股）的特殊风险

---

## LLM 高级降级策略 (Phase 3+)

当前 Phase 1 采用简单的"失败即HOLD"策略，未来可实现更复杂的降级逻辑：

```python
class AgentFallbackStrategy:
    """Agent高级降级策略"""

    def __init__(self):
        self.llm_failure_count = 0
        self.fallback_threshold = 3
        self.last_failure_time = None

    def execute_with_fallback(self, ticker: str) -> TradingDecision:
        try:
            decision = self.researcher_agent.analyze(ticker)
            self.llm_failure_count = 0
            return decision
        except LLMUnavailableError:
            return self._handle_failure(ticker)

    def _handle_failure(self, ticker: str) -> TradingDecision:
        self.llm_failure_count += 1
        self.last_failure_time = datetime.now()

        if self.llm_failure_count >= self.fallback_threshold:
            logger.error("LLM连续失败，启用规则兜底")
            return self.rule_based_fallback(ticker)

        return TradingDecision(action="HOLD", reason="LLM暂时不可用")

    def rule_based_fallback(self, ticker: str) -> TradingDecision:
        """规则兜底：只做保守操作，不开新仓"""
        position = get_position(ticker)
        if position and position.profit_loss_pct < -0.05:
            return TradingDecision(action="SELL", reason="止损规则触发")
        return TradingDecision(action="HOLD", reason="规则兜底-保持观望")

    def should_retry_llm(self) -> bool:
        """检查是否应该重试LLM"""
        if self.last_failure_time is None:
            return True
        # 5分钟后重试
        return (datetime.now() - self.last_failure_time).seconds > 300
```

---

## 强化学习仓位管理 (可选)

使用强化学习优化仓位分配，作为Agent决策的补充信号。

### 设计思路

- 状态空间：持仓比例、市场情绪、技术指标
- 动作空间：仓位调整比例 [-0.1, 0, +0.1]
- 奖励函数：风险调整后收益（Sharpe）

### 技术选型

- PPO / A2C 算法
- Stable-Baselines3 框架
- 自定义 Gym 环境

> 注意：强化学习需要大量历史数据训练，且容易过拟合，建议作为补充信号而非主要决策依据。

---

## 实时配置同步 (Redis Pub/Sub)

升级 Phase 2 的文件监控方案为 Redis Pub/Sub 实时通知：

```python
class ConfigSyncService:
    """配置实时同步服务"""

    def __init__(self, redis_client):
        self.redis = redis_client
        self.channel = "alphamate:config:updates"

    def publish_change(self, config_type: str, config_path: str):
        """发布配置变更通知"""
        self.redis.publish(self.channel, json.dumps({
            "type": config_type,
            "path": config_path,
            "timestamp": datetime.now().isoformat()
        }))

    def subscribe(self, callback):
        """订阅配置变更"""
        pubsub = self.redis.pubsub()
        pubsub.subscribe(self.channel)
        for message in pubsub.listen():
            if message['type'] == 'message':
                data = json.loads(message['data'])
                callback(data)
```
