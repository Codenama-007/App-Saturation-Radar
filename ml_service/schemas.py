from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from typing import List, Dict, TypedDict


class Query(BaseModel):
    query: str


class StreamQuery(Query):
    # leave empty to start a new chat
    chat_id: int | None = None
    thread_id: str | None = None
    resume: str | None = None
    model: str | None = None


class AppState(TypedDict, total=False):
    idea: str
    model: str | None
    intent: Dict
    intent_confirmed: bool
    intent_feedback: str
    search_query: str          # User's Query
    search_queries: List[str]  # Diverse DuckDuckGo search queries
    products: List[Dict]       # from Product Hunt
    web_results: List[Dict]    # from DuckDuckGo
    classified_competitors: List[Dict]  # direct vs related vs irrelevant
    research_round: int
    research_budget: Dict
    competitor_evidence: List[Dict]
    research_complete: bool
    research_limitations: str
    result: str                # total results from product hunt and DuckDuckGo
    features: str              # gap analysis + suggestions
    scoring: Dict
    from_cache: bool


class LoginUser(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, value: str) -> str:
        return value.lower()


class RegisterUser(BaseModel):
    username: str = Field(pattern=r"^[A-Za-z0-9_]{3,30}$")
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("password")
    @classmethod
    def fits_bcrypt(cls, value: str) -> str:
        # bcrypt only reads the first 72 bytes
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes")
        return value


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ChatSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: datetime
    updated_at: datetime


class TurnOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question: str
    response: str
    features: str
    scoring: Dict
    from_cache: bool
    created_at: datetime


class ChatDetail(ChatSummary):
    turns: List[TurnOut]


class ChatRename(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=80)