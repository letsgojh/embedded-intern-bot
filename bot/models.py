"""공통 공고 스키마."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from bot.urlnorm import make_id

KST = timezone(timedelta(hours=9), name="KST")

PostingType = Literal["intern", "activity", "newgrad", "other"]


def now_kst() -> datetime:
    return datetime.now(KST)


class Posting(BaseModel):
    id: str = ""
    source: str
    company: str | None = None
    title: str
    type: PostingType = "other"
    url: str
    deadline: datetime | None = None
    rolling: bool = False
    posted_at: datetime | None = None
    location: str | None = None
    raw_snippet: str = Field(default="", max_length=2000)
    category: str = ""

    @model_validator(mode="after")
    def _fill_id(self) -> "Posting":
        if not self.id:
            self.id = make_id(self.url)
        self.title = " ".join(self.title.split())
        if self.raw_snippet:
            self.raw_snippet = " ".join(self.raw_snippet.split())[:500]
        return self
