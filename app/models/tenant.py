"""Tenant model for Telegram Upload Service."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TenantBase(BaseModel):
    """Base tenant model with shared fields."""

    name: str = Field(..., description="Human-readable tenant name")
    bot_token: str = Field(..., description="Telegram bot token")
    api_base_url: str = Field(
        default="http://telegram-bot-api:8081",
        description="Local Bot API server URL"
    )
    default_chat_id: int = Field(..., description="Default chat/channel ID")
    default_topic_id: int | None = Field(
        default=None,
        description="Default topic/thread ID for supergroups"
    )
    callback_url: str | None = Field(
        default=None,
        description="Webhook URL for upload completion callbacks"
    )
    callback_headers: dict[str, str] | None = Field(
        default=None,
        description="Custom headers for callback requests"
    )


class TenantCreate(TenantBase):
    """Model for creating a new tenant."""

    pass


class TenantUpdate(BaseModel):
    """Model for updating an existing tenant."""

    name: str | None = None
    bot_token: str | None = None
    api_base_url: str | None = None
    default_chat_id: int | None = None
    default_topic_id: int | None = None
    callback_url: str | None = None
    callback_headers: dict[str, str] | None = None
    is_active: bool | None = None


class Tenant(TenantBase):
    """Full tenant model with all fields."""

    id: str = Field(..., description="Unique tenant identifier (UUID)")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    is_active: bool = Field(default=True, description="Whether tenant is active")

    model_config = {"from_attributes": True}


class TenantResponse(BaseModel):
    """Tenant response model (excludes sensitive fields)."""

    id: str
    name: str
    api_base_url: str
    default_chat_id: int
    default_topic_id: int | None
    callback_url: str | None
    created_at: datetime
    updated_at: datetime
    is_active: bool

    model_config = {"from_attributes": True}
