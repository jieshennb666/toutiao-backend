from sqlalchemy import select, delete,func
from sqlalchemy.ext.asyncio import AsyncSession
from models.favorite import Favorite
from models.news import News


async def is_news_favorite(
        db:AsyncSession,
        user_id:int,
        news_id:int
):
    stmt = select(Favorite).where(Favorite.user_id==user_id,Favorite.news_id==news_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none() is not None

async def add_news_favorite(
        db:AsyncSession,
        user_id:int,
        news_id:int
):
    add_favorited = Favorite(user_id=user_id,news_id=news_id)
    db.add(add_favorited)
    await db.commit()
    await db.refresh(add_favorited)
    return add_favorited

async def delete_news_favorite(
        db:AsyncSession,
        user_id:int,
        news_id:int
):
    deleted_favorite = delete(Favorite).where(Favorite.user_id==user_id,Favorite.news_id==news_id)
    result = await db.execute(deleted_favorite)
    await db.commit()
    return result.rowcount > 0

async def get_favorite_list(
        db:AsyncSession,
        user_id:int,
        page:int = 1,
        page_size:int = 10
):
    count_query = select(func.count(Favorite.id)).where(Favorite.user_id==user_id)
    count_result = await db.execute(count_query)
    total = count_result.scalar_one()
    skip = (page-1)*page_size
    # 列名与 schemas.favorite.FavoriteNewsResponse 的字段名保持一致，
    # 路由侧用 model_validate(row._mapping) 直接构造，无需手写映射
    query = (select(
                News.id,
                News.title,
                News.description,
                News.image,
                News.author,
                News.category_id,
                News.views,
                News.publish_time,
                Favorite.id.label("favorite_id"),
                Favorite.created_at.label("favorite_time")
             )
             .join(Favorite,Favorite.news_id==News.id)
             .where(Favorite.user_id==user_id)
             .order_by(Favorite.created_at.desc())
             .offset(skip).limit(page_size)
             )
    result = await db.execute(query)
    rows = result.all()
    return rows,total

async def remove_all_favorite(
        db:AsyncSession,
        user_id:int
):
    stmt = delete(Favorite).where(Favorite.user_id==user_id)
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount or 0