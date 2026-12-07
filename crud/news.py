from fastapi.encoders import jsonable_encoder
from sqlalchemy import select,func,update
from sqlalchemy.ext.asyncio import AsyncSession

from cache.news_cache import get_cached_categories, set_cache_categories, get_cache_news_list, set_cache_news_list
from models.news import Category, News


async def get_categories(db:AsyncSession,skip:int=0,limit:int=100):
    cached_categories = await get_cached_categories(skip, limit)
    # 用 is not None: 空列表 [] 是「查过且没有」的有效结果, 也要走缓存
    if cached_categories is not None:
        return cached_categories

    stmt = select(Category).offset(skip).limit(limit)
    result = await db.execute(stmt)
    categories = result.scalars().all()

    # 写缓存前统一转成 JSON 可序列化的 dict, 与接口响应体完全一致
    data = jsonable_encoder(categories)
    # 空结果也缓存, 但 TTL 缩短, 避免新增分类后长时间读不到
    await set_cache_categories(skip, limit, data, expire=7200 if data else 120)
    return data

async def get_news_list(db:AsyncSession,category_id:int,skip:int=0,limit:int=10):
    page = skip // limit + 1
    cached_list = await get_cache_news_list(category_id,page,limit)
    if cached_list is not None:
        return cached_list

    stmt = select(News).where(News.category_id ==category_id).offset(skip).limit(limit)
    result = await db.execute(stmt)
    news_list = result.scalars().all()

    # 与 get_categories 同一套写法: ORM -> dict -> 缓存 -> 返回同一份数据
    data = jsonable_encoder(news_list)
    await set_cache_news_list(category_id,page,limit,data,expire=600 if data else 60)
    return data

async def get_news_count(db:AsyncSession,category_id:int):
    stmt = select(func.count(News.id)).where(News.category_id == category_id)
    result = await db.execute(stmt)
    return result.scalar_one()

async def get_news_detail(db:AsyncSession,news_id:int):
    stmt = select(News).where(News.id == news_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()

async def increase_news_views(db:AsyncSession,news_id:int):
    stmt = update(News).where(News.id == news_id).values(views=News.views + 1)
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount > 0

async def get_related_news(db:AsyncSession,news_id:int,category_id:int,limit:int=3):
    stmt = select(News).where(News.category_id == category_id,News.id != news_id).order_by(News.views.desc(),News.publish_time.desc()).limit(limit)
    result = await db.execute(stmt)
    related_news = result.scalars().all()
    return related_news
