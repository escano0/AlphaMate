"""
Researcher Agent - 股票分析决策模块
"""

from .agent import ResearcherAgent
from .prompts import (
    FINANCIAL_COT_TEMPLATE,
    RESEARCHER_SYSTEM_PROMPT,
    build_researcher_prompt,
)

__all__ = [
    "ResearcherAgent",
    "FINANCIAL_COT_TEMPLATE",
    "RESEARCHER_SYSTEM_PROMPT",
    "build_researcher_prompt",
]
