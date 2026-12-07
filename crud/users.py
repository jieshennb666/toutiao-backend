import uuid
from datetime import datetime, timedelta
from http.client import HTTPException

from pip._internal.cli import status_codes
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, result
from starlette import status

from models.users import User, UserToken
from schemas.users import UserRequest, UserUpdateRequest, UserChangePasswordRequest
from utils import security

async def get_user_by_username(db:AsyncSession,username:str):
    query = select(User).where(User.username == username)
    result = await db.execute(query)
    return result.scalar_one_or_none()

async def create_user(db:AsyncSession,user_data:UserRequest):
    hashed_pwd = security.get_hash_password(user_data.password)
    user = User(username=user_data.username,password=hashed_pwd)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user

async def create_token(db:AsyncSession,user_id:int):
    token = str(uuid.uuid4())
    expires_at = datetime.now() + timedelta(days=7)
    query = select(UserToken).where(UserToken.user_id == user_id)
    result = await db.execute(query)
    user_token = result.scalar_one_or_none()

    if user_token:
        user_token.token = token
        user_token.expires_at = expires_at
    else:
        user_token = UserToken(user_id=user_id,token=token,expires_at=expires_at)
        db.add(user_token)
        await db.commit()
    return token

async def authenticate_user(db:AsyncSession,username:str,password:str):
    user = await get_user_by_username(db,username)
    if not user:
        return None
    if not security.verify_password(password,user.password):
        return None
    return user

async def get_user_by_token(db:AsyncSession,token:str):
    query = select(UserToken).where(UserToken.token == token)
    result = await db.execute(query)
    res_token = result.scalar_one_or_none()
    if not res_token or res_token.expires_at < datetime.now():
        return None
    stmt = select(User).where(User.id == res_token.user_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()

async def update_user(db:AsyncSession,username:str,user_data:UserUpdateRequest):
    stmt = update(User).where(User.username==username).values(**user_data.model_dump(exclude_unset=True,exclude_none=True))
    result = await db.execute(stmt)
    await db.commit()
    if result.rowcount == 0:
        raise HTTPException(
            status_code = 404,
            detail = "用户不存在"
        )
    updated_user = await get_user_by_username(db,username)
    return updated_user

async def cahnge_password(db:AsyncSession,user:User,password:UserChangePasswordRequest):
    if not security.verify_password(password.old_password,user.password):
        return False
    hashed_password = security.get_hash_password(password.new_password)
    stmt = update(User).where(User.id == user.id).values(password=hashed_password)
    result = await db.execute(stmt)
    await db.commit()
    if result.rowcount > 0:
        return True