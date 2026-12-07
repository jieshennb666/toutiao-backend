from typing import Any, Dict, List, Optional

from config.cache_conf import get_json_cache, set_cache

NEWS_CATEGORIES_PREFIX = "news:categories"
NEWS_LIST_PREFIX = "news:list"


def _categories_key(skip: int, limit: int) -> str:
    # 分页参数必须进 key, 否则不同 skip/limit 会共用同一份缓存, 返回错的页
    return f"{NEWS_CATEGORIES_PREFIX}:{skip}:{limit}"


def _news_list_key(category_id: Optional[int], page: int, size: int) -> str:
    category_part = category_id if category_id is not None else "all"
    return f"{NEWS_LIST_PREFIX}:{category_part}:{page}:{size}"


async def get_cached_categories(skip: int = 0, limit: int = 100):
    return await get_json_cache(_categories_key(skip, limit))


async def set_cache_categories(
        skip: int,
        limit: int,
        data: List[Dict[str, Any]],
        expire: int = 7200
):
    return await set_cache(_categories_key(skip, limit), data, expire)


async def get_cache_news_list(
        category_id: Optional[int],
        page: int,
        size: int,
):
    return await get_json_cache(_news_list_key(category_id, page, size))


async def set_cache_news_list(
        category_id: Optional[int],
        page: int,
        size: int,
        news_list: List[Dict[str, Any]],
        expire: int = 600
):
    return await set_cache(_news_list_key(category_id, page, size), news_list, expire)
