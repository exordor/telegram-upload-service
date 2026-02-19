"""Upload job model for Telegram Upload Service."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.models.error import ErrorInfo


class UploadRequest(BaseModel):
    """Request model for file uploads."""

    tenant_id: str = Field(..., description="Tenant ID")
    file_url: str | None = Field(default=None, description="URL to download file from")
    file_path: str | None = Field(default=None, description="Local file path")
    chat_id: int | None = Field(default=None, description="Target chat ID (uses tenant default if None)")
    topic_id: int | None = Field(default=None, description="Topic/thread ID for supergroups")
    caption: str | None = Field(default=None, description="Caption for the file")
    parse_mode: Literal["HTML", "Markdown", "MarkdownV2"] | None = Field(
        default=None,
        description="Caption parsing mode"
    )
    disable_notification: bool = Field(
        default=False,
        description="Send silently without notification"
    )
    # Video metadata
    thumbnail_url: str | None = Field(default=None, description="URL to download thumbnail from")
    thumbnail_path: str | None = Field(default=None, description="Local path to thumbnail file")
    duration: int | None = Field(default=None, description="Video duration in seconds")
    width: int | None = Field(default=None, description="Video width in pixels")
    height: int | None = Field(default=None, description="Video height in pixels")


class AlbumRequest(BaseModel):
    """Request model for album uploads."""

    tenant_id: str = Field(..., description="Tenant ID")
    files: list[dict[str, Any]] = Field(..., description="List of files to upload as album")
    chat_id: int | None = Field(default=None, description="Target chat ID")
    topic_id: int | None = Field(default=None, description="Topic/thread ID")
    caption: str | None = Field(default=None, description="Caption for the album")


class UploadResult(BaseModel):
    """Result of a successful upload."""

    message_id: int = Field(..., description="ID of the sent message")
    chat_id: int = Field(..., description="Chat ID where message was sent")
    message_link: str = Field(..., description="Private message link (t.me/c/...)")
    public_link: str | None = Field(
        default=None,
        description="Public message link (t.me/channel/...)"
    )


class UploadJob(BaseModel):
    """Upload job model."""

    id: str = Field(..., description="Unique job identifier (UUID)")
    tenant_id: str = Field(..., description="Tenant ID")
    status: Literal["pending", "processing", "completed", "failed"] = Field(
        default="pending",
        description="Job status"
    )

    # File input (one of these)
    file_url: str | None = Field(default=None, description="URL to download file from")
    file_path: str | None = Field(default=None, description="Local file path")

    # Upload options
    chat_id: int | None = Field(default=None, description="Target chat ID")
    topic_id: int | None = Field(default=None, description="Topic/thread ID")
    caption: str | None = Field(default=None, description="Caption for the file")
    parse_mode: Literal["HTML", "Markdown", "MarkdownV2"] | None = Field(
        default=None,
        description="Caption parsing mode"
    )

    # Video metadata
    thumbnail_url: str | None = Field(default=None, description="URL to download thumbnail from")
    thumbnail_path: str | None = Field(default=None, description="Local path to thumbnail file")
    duration: int | None = Field(default=None, description="Video duration in seconds")
    width: int | None = Field(default=None, description="Video width in pixels")
    height: int | None = Field(default=None, description="Video height in pixels")

    # Result
    result: UploadResult | None = Field(default=None, description="Upload result if successful")
    error: ErrorInfo | None = Field(default=None, description="Error info if failed")

    # Tracking
    retry_count: int = Field(default=0, description="Number of retry attempts")
    created_at: datetime = Field(..., description="Job creation timestamp")
    started_at: datetime | None = Field(default=None, description="Processing start timestamp")
    completed_at: datetime | None = Field(default=None, description="Completion timestamp")

    model_config = {"from_attributes": True}


class JobResponse(BaseModel):
    """Response model for job status queries."""

    job_id: str
    status: str
    tenant_id: str
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    result: UploadResult | None = None
    error: ErrorInfo | None = None

    model_config = {"from_attributes": True}


class JobListResponse(BaseModel):
    """Response model for listing jobs."""

    jobs: list[JobResponse]
    total: int
    page: int
    page_size: int
