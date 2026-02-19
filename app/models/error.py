"""Error model for Telegram Upload Service."""

from typing import Literal

from pydantic import BaseModel, Field


class ErrorInfo(BaseModel):
    """Error information for failed uploads."""

    code: str = Field(..., description="Error code identifier")
    message: str = Field(..., description="Human-readable error message")
    details: dict | None = Field(default=None, description="Additional error details")


# Error codes
class ErrorCode:
    """Error code constants."""

    TENANT_NOT_FOUND = "TENANT_NOT_FOUND"
    FILE_NOT_FOUND = "FILE_NOT_FOUND"
    FILE_URL_UNREACHABLE = "FILE_URL_UNREACHABLE"
    PATH_NOT_ALLOWED = "PATH_NOT_ALLOWED"
    UPLOAD_FAILED = "UPLOAD_FAILED"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    INVALID_FILE_TYPE = "INVALID_FILE_TYPE"
    RATE_LIMITED = "RATE_LIMITED"
    JOB_NOT_FOUND = "JOB_NOT_FOUND"
    INVALID_REQUEST = "INVALID_REQUEST"
    DOWNLOAD_FAILED = "DOWNLOAD_FAILED"
    CALLBACK_FAILED = "CALLBACK_FAILED"


# HTTP status code mapping
ERROR_STATUS_MAP: dict[str, int] = {
    ErrorCode.TENANT_NOT_FOUND: 404,
    ErrorCode.FILE_NOT_FOUND: 404,
    ErrorCode.FILE_URL_UNREACHABLE: 502,
    ErrorCode.PATH_NOT_ALLOWED: 403,
    ErrorCode.UPLOAD_FAILED: 500,
    ErrorCode.FILE_TOO_LARGE: 413,
    ErrorCode.INVALID_FILE_TYPE: 400,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.JOB_NOT_FOUND: 404,
    ErrorCode.INVALID_REQUEST: 400,
    ErrorCode.DOWNLOAD_FAILED: 502,
    ErrorCode.CALLBACK_FAILED: 500,
}
