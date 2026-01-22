"""News API endpoints - Phase 1 simplified version."""

from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter

router = APIRouter(prefix="/api/news", tags=["news"])


# Mock news data for Phase 1
# In Phase 2, this will integrate with real news sources and NLP sentiment analysis
def get_mock_news(ticker: Optional[str] = None, limit: int = 10) -> list:
    """Generate mock news data for Phase 1."""
    now = datetime.now()

    # Sample news items
    mock_items = [
        {
            "id": "news_001",
            "ticker": "000001.SZ",
            "title": "平安银行发布2025年度业绩预告，净利润同比增长8%",
            "summary": "公司预计2025年实现归属于母公司股东的净利润同比增长约8%，主要得益于零售业务的稳健增长。",
            "source": "证券时报",
            "sentiment_score": 0.45,
            "published_at": (now - timedelta(hours=2)).isoformat(),
            "url": "https://example.com/news/001",
        },
        {
            "id": "news_002",
            "ticker": "600000.SH",
            "title": "央行宣布降准0.5个百分点，银行股迎来政策利好",
            "summary": "中国人民银行决定下调金融机构存款准备金率0.5个百分点，预计释放长期资金约1万亿元。",
            "source": "新华财经",
            "sentiment_score": 0.65,
            "published_at": (now - timedelta(hours=4)).isoformat(),
            "url": "https://example.com/news/002",
        },
        {
            "id": "news_003",
            "ticker": None,
            "title": "A股三大指数集体收涨，成交额突破1.2万亿",
            "summary": "沪指涨0.85%，深成指涨1.12%，创业板指涨1.35%，市场情绪明显回暖。",
            "source": "财联社",
            "sentiment_score": 0.35,
            "published_at": (now - timedelta(hours=6)).isoformat(),
            "url": "https://example.com/news/003",
        },
        {
            "id": "news_004",
            "ticker": "000002.SZ",
            "title": "房地产政策持续优化，万科等龙头企业获资金青睐",
            "summary": "多地出台房地产支持政策，头部房企资金面有所改善。",
            "source": "21世纪经济报道",
            "sentiment_score": 0.25,
            "published_at": (now - timedelta(hours=8)).isoformat(),
            "url": "https://example.com/news/004",
        },
        {
            "id": "news_005",
            "ticker": "600519.SH",
            "title": "茅台集团召开年度工作会议，明确2026年发展目标",
            "summary": "公司将继续推进品牌建设，加强渠道管理，预计营收保持稳健增长。",
            "source": "中国经营报",
            "sentiment_score": 0.15,
            "published_at": (now - timedelta(hours=10)).isoformat(),
            "url": "https://example.com/news/005",
        },
        {
            "id": "news_006",
            "ticker": None,
            "title": "外资连续第三周净流入A股，北向资金加仓银行股",
            "summary": "本周北向资金净买入超150亿元，银行、保险板块获主力资金青睐。",
            "source": "第一财经",
            "sentiment_score": 0.40,
            "published_at": (now - timedelta(hours=12)).isoformat(),
            "url": "https://example.com/news/006",
        },
        {
            "id": "news_007",
            "ticker": "000001.SZ",
            "title": "平安银行推出新一代数字化零售银行系统",
            "summary": "公司持续加大科技投入，提升客户服务体验和运营效率。",
            "source": "每日经济新闻",
            "sentiment_score": 0.30,
            "published_at": (now - timedelta(hours=14)).isoformat(),
            "url": "https://example.com/news/007",
        },
        {
            "id": "news_008",
            "ticker": None,
            "title": "市场分析：短期或有震荡，中长期趋势向好",
            "summary": "机构普遍认为，当前市场估值处于历史低位，配置价值凸显。",
            "source": "券商中国",
            "sentiment_score": 0.10,
            "published_at": (now - timedelta(hours=16)).isoformat(),
            "url": "https://example.com/news/008",
        },
        {
            "id": "news_009",
            "ticker": "600036.SH",
            "title": "招商银行获外资机构上调评级至\"买入\"",
            "summary": "高盛发布研报，看好招行零售业务长期发展前景。",
            "source": "智通财经",
            "sentiment_score": 0.55,
            "published_at": (now - timedelta(hours=18)).isoformat(),
            "url": "https://example.com/news/009",
        },
        {
            "id": "news_010",
            "ticker": None,
            "title": "国务院常务会议部署稳增长举措，提振市场信心",
            "summary": "会议强调加大宏观政策逆周期调节力度，促进经济持续回升向好。",
            "source": "央视新闻",
            "sentiment_score": 0.50,
            "published_at": (now - timedelta(hours=20)).isoformat(),
            "url": "https://example.com/news/010",
        },
    ]

    # Filter by ticker if specified
    if ticker:
        filtered = [n for n in mock_items if n.get("ticker") == ticker or n.get("ticker") is None]
    else:
        filtered = mock_items

    return filtered[:limit]


@router.get("")
async def get_news(
    page: int = 1,
    page_size: int = 10,
    ticker: Optional[str] = None,
):
    """
    Get news list.

    Args:
        page: Page number (starting from 1)
        page_size: Number of items per page
        ticker: Optional ticker to filter news

    Returns:
        Paginated news list with sentiment scores

    Note:
        In Phase 1, this returns mock data.
        Phase 2 will implement real news fetching and NLP sentiment analysis.
    """
    all_news = get_mock_news(ticker=ticker, limit=100)

    # Pagination
    total = len(all_news)
    start = (page - 1) * page_size
    end = start + page_size
    paginated = all_news[start:end]

    return {
        "news": paginated,
        "total": total,
        "page": page,
        "page_size": page_size,
    }
