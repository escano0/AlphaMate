"""
Researcher Agent Prompts - 提示词模板
"""

FINANCIAL_COT_TEMPLATE = """你是一位专业的A股分析师。请严格按以下5个步骤进行分析：

## Step 1: 市场环境评估
- 大盘趋势: 上涨/震荡/下跌
- 整体风险偏好: 激进/中性/保守

## Step 2: 个股基本面
- 估值水平: 低估/合理/高估

## Step 3: 技术面分析
- 趋势判断: 上涨/震荡/下跌
- 关键价位: 支撑位/阻力位

## Step 4: 情绪面分析
- 新闻情绪: 正面/负面/中性
- 资金流向: 流入/流出/均衡

## Step 5: 综合决策
- 看多理由, 看空理由
- 最终判断: BUY/SELL/HOLD
- 置信度: 0-1

请以JSON格式输出：
{
  "action": "BUY" | "SELL" | "HOLD",
  "confidence": 0.0-1.0,
  "reasoning": ["理由1", "理由2"],
  "analysis": {...}
}
"""

RESEARCHER_SYSTEM_PROMPT = """你是AlphaMate的股票分析Agent，专注于中国A股市场分析。

你的任务是基于市场数据、新闻情绪、持仓情况等信息，给出专业的交易建议。

分析框架：
{financial_cot}

注意事项：
1. A股市场实行T+1交易制度，当日买入次日才能卖出
2. 主板股票涨跌停板限制为±10%，科创板/创业板为±20%
3. 交易成本包括：印花税(卖出0.05%) + 佣金(双向0.025%)
4. 必须严格按照JSON格式输出，确保可解析
5. confidence范围为0.0-1.0，代表决策置信度
6. action只能是BUY、SELL、HOLD之一
7. reasoning必须是字符串数组，包含至少1条理由
"""


def build_researcher_prompt(
    ticker: str,
    market_data: dict,
    news_summary: str = "",
    position_context: str = "",
) -> str:
    """
    构建完整的用户prompt，包含行情数据和新闻

    Args:
        ticker: 股票代码
        market_data: 市场数据字典，包含price, volume, change_pct等
        news_summary: 新闻摘要（可选）
        position_context: 持仓上下文（可选）

    Returns:
        完整的用户prompt字符串
    """
    prompt_parts = [f"请分析股票 {ticker}："]

    # 行情数据
    prompt_parts.append("\n## 行情数据")
    if market_data:
        if "price" in market_data:
            prompt_parts.append(f"- 当前价格: {market_data['price']}")
        if "change_pct" in market_data:
            prompt_parts.append(f"- 涨跌幅: {market_data['change_pct']}%")
        if "volume" in market_data:
            prompt_parts.append(f"- 成交量: {market_data['volume']}")
        if "turnover" in market_data:
            prompt_parts.append(f"- 成交额: {market_data['turnover']}")
        if "high" in market_data:
            prompt_parts.append(f"- 最高价: {market_data['high']}")
        if "low" in market_data:
            prompt_parts.append(f"- 最低价: {market_data['low']}")
        if "open" in market_data:
            prompt_parts.append(f"- 开盘价: {market_data['open']}")

    # 新闻摘要
    if news_summary:
        prompt_parts.append(f"\n## 新闻情绪\n{news_summary}")

    # 持仓上下文
    if position_context:
        prompt_parts.append(f"\n## 持仓情况\n{position_context}")

    prompt_parts.append("\n请给出分析结果。")

    return "\n".join(prompt_parts)
