from uuid import UUID

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class User(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3)
    password: str = Field(min_length=8)
    first_name: str = Field(min_length=1)
    last_name: str = Field(min_length=1)
    age: int = Field(gt=0)
    role: Literal["student", "teacher", "admin"] = "student"


class UserLogin(BaseModel):
    email: str = Field(min_length=3)
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    first_name: str
    last_name: str
    age: int


class UserFirstLastName(BaseModel):
    first_name: str
    last_name: str


class UserProfile(BaseModel):
    full_name: UserFirstLastName | None = None
    age: int | None = None
