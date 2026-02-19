"""Data models for Telegram Upload Service."""

from app.models.error import ERROR_STATUS_MAP, ErrorCode, ErrorInfo
from app.models.job import (
    AlbumRequest,
    JobListResponse,
    JobResponse,
    UploadJob,
    UploadRequest,
    UploadResult,
)
from app.models.tenant import Tenant, TenantCreate, TenantResponse, TenantUpdate

__all__ = [
    # Error
    "ErrorInfo",
    "ErrorCode",
    "ERROR_STATUS_MAP",
    # Tenant
    "Tenant",
    "TenantCreate",
    "TenantUpdate",
    "TenantResponse",
    # Job
    "UploadJob",
    "UploadRequest",
    "AlbumRequest",
    "UploadResult",
    "JobResponse",
    "JobListResponse",
]
