from fastapi import APIRouter, Query, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette import status

from config.db_conf import get_db
from crud.favorite import add_news_favorite, delete_news_favorite
from models.users import User
from utils.auth import get_current_user
from utils.response import success_response
from crud import favorite
from schemas.favorite import FavoriteCheckResponse, FavoriteAddRequest, FavoriteListResponse, FavoriteNewsResponse

router = APIRouter(prefix="/api/favorite",tags=["favorite"])

@router.get("/check")
async def check_favorite(
        news_id:int = Query(...,alias="newsId"),
        user:User = Depends(get_current_user),
        db:AsyncSession = Depends(get_db)
):
    is_favorited = await favorite.is_news_favorite(db,user.id,news_id)
    return success_response(message="检查收藏状态成功",data=FavoriteCheckResponse(is_favorite=is_favorited))

@router.post("/add")
async def add_favorite(
        data:FavoriteAddRequest,
        user:User = Depends(get_current_user),
        db:AsyncSession = Depends(get_db)
):
    add = await add_news_favorite(db,user.id,data.news_id)
    return success_response(message="增添收藏成功",data=add)

@router.delete("/delete")
async def delete_favorite(
        news_id:int = Query(...,alias="newsId"),
        user:User = Depends(get_current_user),
        db:AsyncSession = Depends(get_db)
):
    deleted_favorite = await delete_news_favorite(db,user.id,news_id)
    if not deleted_favorite:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,detail="收藏记录不存在")
    return success_response(message="取消收藏成功")

@router.get("/list")
async def get_favorite_list(
        page:int = Query(default=1,ge=1),
        page_size:int = Query(default=10,ge=1,le=100,alias="pageSize"),
        user:User = Depends(get_current_user),
        db:AsyncSession = Depends(get_db)
):
    rows,total = await favorite.get_favorite_list(db,user.id,page, page_size)
    favorite_list = [FavoriteNewsResponse.model_validate(dict(row._mapping)) for row in rows]
    has_more = total > page*page_size
    data = FavoriteListResponse(list=favorite_list,total=total,has_more=has_more)
    return success_response(message="获取收藏列表成功",data=data)

@router.delete("/clear")
async def clear_favorite_list(
        user:User = Depends(get_current_user),
        db:AsyncSession = Depends(get_db)
):
    count = await favorite.remove_all_favorite(db,user.id)
    return success_response(message=f"一共清除了{count}条收藏新闻")