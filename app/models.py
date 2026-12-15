"""Request and response models. Pydantic checks every field before the database sees it."""

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

Status = Literal["applied", "screening", "interview", "offer", "rejected"]


def _check_date(value):
    if value > date.today():
        raise ValueError("applied_on must not be in the future")
    return value


def _check_url(value):
    if value is not None and not value.startswith(("http://", "https://")):
        raise ValueError("job_url must start with http:// or https://")
    return value


class ApplicationCreate(BaseModel):
    """The fields needed to add an application."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    company: str = Field(min_length=1, max_length=100, examples=["Acme Corp"])
    role: str = Field(min_length=1, max_length=100, examples=["Backend Engineer"])
    status: Status = "applied"
    applied_on: date = Field(default_factory=date.today)
    job_url: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("applied_on")
    @classmethod
    def applied_on_not_in_future(cls, value):
        return _check_date(value)

    @field_validator("job_url")
    @classmethod
    def job_url_has_scheme(cls, value):
        return _check_url(value)


class ApplicationUpdate(BaseModel):
    """Fields to change. Send only the fields you want to change."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    company: Optional[str] = Field(default=None, min_length=1, max_length=100)
    role: Optional[str] = Field(default=None, min_length=1, max_length=100)
    status: Optional[Status] = None
    applied_on: Optional[date] = None
    job_url: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("company", "role", "status")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("this field cannot be null")
        return value

    @field_validator("applied_on")
    @classmethod
    def applied_on_not_in_future(cls, value):
        if value is None:
            raise ValueError("applied_on cannot be null")
        return _check_date(value)

    @field_validator("job_url")
    @classmethod
    def job_url_has_scheme(cls, value):
        return _check_url(value)


class Application(BaseModel):
    """One stored application."""

    id: int
    company: str
    role: str
    status: Status
    applied_on: date
    job_url: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ApplicationList(BaseModel):
    """One page of applications, plus the total count for that filter."""

    items: list[Application]
    total: int
    limit: int
    offset: int


class StatusCounts(BaseModel):
    total: int
    by_status: dict[str, int]
