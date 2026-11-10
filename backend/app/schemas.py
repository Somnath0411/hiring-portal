from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def to_camel(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(part.capitalize() for part in rest)


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class LoginRequest(ApiModel):
    email: str
    password: str


class QuestionInput(ApiModel):
    text: str
    options: list[str]
    correct_index: int


class RoleCreate(ApiModel):
    title: str
    department: str = ""
    description: str = ""
    skills: list[str]
    questions: list[QuestionInput]


class ApplicationCreate(ApiModel):
    role_id: int
    profile: dict[str, Any]
    resume_file_name: str = "resume"
    resume_text: str = ""
    answers: dict[str, int] = Field(default_factory=dict)


class ApplicationStatusUpdate(ApiModel):
    status: str
