"""文档中心 API路由."""
from __future__ import annotations

from fastapi import APIRouter, Query

from ..services.docs_center import (
    get_all_categories,
    get_articles_by_category,
    get_article,
    search_articles,
)
from ..schemas.common import ApiResponse

router = APIRouter(prefix="/docs", tags=["docs"])


@router.get("/categories")
async def list_categories():
    """获取文档分类列表."""
    categories = get_all_categories()
    return ApiResponse(data=categories)


@router.get("/categories/{category_id}/articles")
async def list_articles(category_id: str):
    """获取分类下的文章列表."""
    articles = get_articles_by_category(category_id)
    return ApiResponse(data=articles)


@router.get("/articles/{article_id}")
async def get_article_detail(article_id: str):
    """获取文章详情."""
    article = get_article(article_id)
    if not article:
        return ApiResponse(error="文章不存在")
    return ApiResponse(data=article)


@router.get("/search")
async def search_docs(q: str = Query(..., min_length=1, description="搜索关键词")):
    """搜索文档."""
    results = search_articles(q)
    return ApiResponse(data=results)
