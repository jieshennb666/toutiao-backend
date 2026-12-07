from fastapi import APIRouter, Query, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette import status

from config.db_conf import get_db
from crud import history
from crud.history import add_news_history, delete_news_history
from models.users import User
from schemas.history import HistoryAddRequest, HistoryNewsResponse, HistoryListResponse
from utils.auth import get_current_user
from utils.response import success_response

router = APIRouter(prefix="/api/history",tags=["history"])

@router.post("/add")
async def add_history(
        data:HistoryAddRequest,
        user:User = Depends(get_current_user),
        db:AsyncSession = Depends(get_db)
):
    add = await add_news_history(db,user.id,data.news_id)
    return success_response(message="添加历史新闻成功",data=add)

@router.get("/list")
async def get_history_list(
        page:int = Query(default=1,ge=1),
        page_size:int = Query(default=10,ge=1,le=100,alias="pageSize"),
        user:User = Depends(get_current_user),
        db:AsyncSession = Depends(get_db)
):
    rows, total = await history.get_history_list(db, user.id, page, page_size)
    history_list = [HistoryNewsResponse.model_validate(dict(row._mapping)) for row in rows]
    has_more = total > page * page_size
    data = HistoryListResponse(list=history_list, total=total, has_more=has_more)
    return success_response(message="获取历史列表成功",data=data)

@router.delete("/delete")
async def delete_history(
        news_id:int = Query(...,alias="newsId"),
        user:User = Depends(get_current_user),
        db:AsyncSession = Depends(get_db)
):
    deleted_history = await delete_news_history(db,user.id,news_id)
    if not deleted_history:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="历史新闻记录不存在")
    return success_response(message="删除历史新闻成功")

@router.delete("/clear")
async def clear_history_list(
        user:User = Depends(get_current_user),
        db:AsyncSession = Depends(get_db)
):
    count = await history.remove_all_history(db,user.id)
    return success_response(message=f"一共清除了{count}条浏览历史")