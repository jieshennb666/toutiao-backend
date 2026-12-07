from datetime import datetime

from pydantic import BaseModel,Field,ConfigDict

from schemas.news import NewsItemBase

class HistoryAddRequest(BaseModel):
    news_id:int = Field(...,alias="newsId")

    model_config = ConfigDict(populate_by_name=True)

class HistoryNewsResponse(NewsItemBase):
    history_id:int = Field(alias="historyId")
    history_time:datetime = Field(alias="historyTime")

class HistoryListResponse(BaseModel):
    list:list[HistoryNewsResponse]
    total:int
    has_more:bool = Field(alias="hasMore")

    model_config = ConfigDict(
        populate_by_name=True,
        from_attributes=True
    )