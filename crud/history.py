from datetime import datetime

from sqlalchemy import select, delete,func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from models.history import History
from models.news import News

async def add_news_history(
        db:AsyncSession,
        user_id:int,
        news_id:int
):
    existing = (await db.execute(
        select(History).where(History.user_id==user_id,History.news_id==news_id)
    )).scalars().first()

    if existing:
        existing.view_time = datetime.now()
        await db.commit()
        await db.refresh(existing)
        return existing

    add_history = History(user_id=user_id,news_id=news_id)
    db.add(add_history)
    await db.commit()
    await db.refresh(add_history)
    return add_history

async def get_history_list(
        db:AsyncSession,
        user_id:int,
        page:int = 1,
        page_size:int = 10
):
    count_query = select(func.count(History.id)).where(History.user_id==user_id)
    count_result = await db.execute(count_query)
    total = count_result.scalar_one()
    skip = (page-1)*page_size
    query = (select(
                News.id,
                News.title,
                News.description,
                News.image,
                News.author,
                News.category_id,
                News.views,
                News.publish_time,
                History.id.label("history_id"),
                History.view_time.label("history_time")
             )
             .join(History,History.news_id==News.id)
             .where(History.user_id==user_id)
             .order_by(History.view_time.desc())
             .offset(skip).limit(page_size)
             )
    result = await db.execute(query)
    rows = result.all()
    return rows,total

async def delete_news_history(
        db:AsyncSession,
        user_id:int,
        news_id:int
):
    deleted_history = delete(History).where(History.user_id==user_id,History.news_id==news_id)
    result = await db.execute(deleted_history)
    await db.commit()
    return result.rowcount > 0

async def remove_all_history(
        db:AsyncSession,
        user_id:int
):
    stmt = delete(History).where(History.user_id==user_id)
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount or 0