"""
Researcher Agent - 使用DeepSeek进行股票分析
"""

import json
import logging
from typing import Optional

from openai import AsyncOpenAI

from app.core.config import settings
from .prompts import (
    FINANCIAL_COT_TEMPLATE,
    RESEARCHER_SYSTEM_PROMPT,
    build_researcher_prompt,
)

logger = logging.getLogger(__name__)


class ResearcherAgent:
    """Researcher Agent - 使用DeepSeek-R1进行股票分析"""

    def __init__(self, llm_client=None, model: str = "deepseek-reasoner"):
        """
        初始化Researcher Agent

        Args:
            llm_client: 可注入用于测试，默认使用 AsyncOpenAI
            model: DeepSeek模型名称，默认使用deepseek-reasoner (R1)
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

    async def analyze(self, context: dict) -> dict:
        """
        分析股票并返回决策

        Args:
            context: 分析上下文，包含:
                - ticker (str): 股票代码
                - market_data (dict): 市场数据
                - news_summary (str, optional): 新闻摘要
                - position_context (str, optional): 持仓上下文

        Returns:
            决策字典:
                - ticker (str): 股票代码
                - action (str): BUY | SELL | HOLD
                - confidence (float): 0-1
                - reasoning (list[str]): 理由列表
                - analysis (dict): 详细分析
                - is_fallback (bool): 是否为fallback决策
        """
        ticker = context.get("ticker")
        market_data = context.get("market_data", {})
        news_summary = context.get("news_summary", "")
        position_context = context.get("position_context", "")

        if not ticker:
            logger.error("Missing ticker in context")
            return self._fallback_decision("UNKNOWN", "Missing ticker")

        # 构建用户prompt
        user_prompt = build_researcher_prompt(
            ticker=ticker,
            market_data=market_data,
            news_summary=news_summary,
            position_context=position_context,
        )

        logger.info(f"Analyzing {ticker} with DeepSeek {self.model}")

        try:
            # 调用DeepSeek API
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.7,
                max_tokens=2000,
            )

            content = response.choices[0].message.content
            logger.debug(f"LLM response: {content}")

            # 解析响应
            decision = self._parse_response(content, ticker)
            decision["is_fallback"] = False
            return decision

        except Exception as e:
            logger.error(f"Error analyzing {ticker}: {e}", exc_info=True)
            return self._fallback_decision(ticker, f"LLM error: {str(e)}")

    def _parse_response(self, content: str, ticker: str) -> dict:
        """
        解析LLM响应中的JSON

        Args:
            content: LLM响应内容
            ticker: 股票代码

        Returns:
            解析后的决策字典
        """
        try:
            # 尝试直接解析JSON
            data = json.loads(content)
        except json.JSONDecodeError:
            # 如果失败，尝试从markdown代码块中提取
            try:
                # 查找 ```json ... ``` 或 ``` ... ```
                if "```json" in content:
                    json_str = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    json_str = content.split("```")[1].split("```")[0].strip()
                else:
                    raise ValueError("No JSON found in response")

                data = json.loads(json_str)
            except Exception as e:
                logger.error(f"Failed to parse JSON from response: {e}")
                raise

        # 验证必需字段
        action = data.get("action", "HOLD").upper()
        if action not in ["BUY", "SELL", "HOLD"]:
            logger.warning(f"Invalid action '{action}', defaulting to HOLD")
            action = "HOLD"

        confidence = float(data.get("confidence", 0.0))
        if not (0 <= confidence <= 1):
            logger.warning(f"Invalid confidence {confidence}, clamping to [0,1]")
            confidence = max(0.0, min(1.0, confidence))

        reasoning = data.get("reasoning", [])
        if not isinstance(reasoning, list):
            reasoning = [str(reasoning)]
        if not reasoning:
            reasoning = ["No reasoning provided"]

        analysis = data.get("analysis", {})
        if not isinstance(analysis, dict):
            analysis = {"raw": str(analysis)}

        return {
            "ticker": ticker,
            "action": action,
            "confidence": confidence,
            "reasoning": reasoning,
            "analysis": analysis,
        }

    def _fallback_decision(self, ticker: str, reason: str) -> dict:
        """
        LLM失败时返回HOLD决策

        Args:
            ticker: 股票代码
            reason: 失败原因

        Returns:
            fallback决策字典
        """
        logger.warning(f"Fallback decision for {ticker}: {reason}")
        return {
            "ticker": ticker,
            "action": "HOLD",
            "confidence": 0.0,
            "reasoning": [f"Fallback decision due to: {reason}"],
            "analysis": {"error": reason},
            "is_fallback": True,
        }
