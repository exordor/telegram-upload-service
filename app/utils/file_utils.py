"""File utilities for Telegram Upload Service."""

import mimetypes
import os
from pathlib import Path

from app.config import get_settings
from app.models import ErrorCode, ErrorInfo


def validate_file_path(file_path: str) -> tuple[bool, ErrorInfo | None]:
    """
    Validate that a file path is within allowed directories.

    Returns:
        Tuple of (is_valid, error_info)
    """
    settings = get_settings()

    # Resolve the path to absolute
    try:
        resolved_path = Path(file_path).resolve()
    except (OSError, ValueError) as e:
        return False, ErrorInfo(
            code=ErrorCode.INVALID_REQUEST,
            message=f"Invalid file path: {e}",
        )

    # Check if file exists
    if not resolved_path.exists():
        return False, ErrorInfo(
            code=ErrorCode.FILE_NOT_FOUND,
            message=f"File not found: {file_path}",
        )

    # Check if it's a file (not a directory)
    if not resolved_path.is_file():
        return False, ErrorInfo(
            code=ErrorCode.INVALID_FILE_TYPE,
            message=f"Path is not a file: {file_path}",
        )

    # Check if path is within allowed directories
    allowed_dirs = settings.ALLOWED_FILE_DIRS
    is_allowed = False

    for allowed_dir in allowed_dirs:
        try:
            allowed_path = Path(allowed_dir).resolve()
            # Check if resolved_path is a subpath of allowed_path
            resolved_path.relative_to(allowed_path)
            is_allowed = True
            break
        except ValueError:
            continue

    if not is_allowed:
        return False, ErrorInfo(
            code=ErrorCode.PATH_NOT_ALLOWED,
            message=f"File path is not within allowed directories: {file_path}",
            details={"allowed_dirs": allowed_dirs}
        )

    return True, None


def get_file_size(file_path: str) -> int:
    """Get file size in bytes."""
    return os.path.getsize(file_path)


def check_file_size_limit(file_path: str, max_size: int | None = None) -> tuple[bool, ErrorInfo | None]:
    """
    Check if file size is within limits.

    Returns:
        Tuple of (is_valid, error_info)
    """
    settings = get_settings()
    max_size = max_size or settings.MAX_FILE_SIZE

    size = get_file_size(file_path)
    if size > max_size:
        return False, ErrorInfo(
            code=ErrorCode.FILE_TOO_LARGE,
            message=f"File size ({size} bytes) exceeds limit ({max_size} bytes)",
            details={"file_size": size, "max_size": max_size}
        )

    return True, None


def detect_file_type(file_path: str) -> tuple[str | None, str | None]:
    """
    Detect file MIME type and category.

    Returns:
        Tuple of (mime_type, category)
        category is one of: 'photo', 'video', 'audio', 'document'
    """
    mime_type, _ = mimetypes.guess_type(file_path)

    if mime_type is None:
        return None, "document"

    if mime_type.startswith("image/"):
        return mime_type, "photo"
    elif mime_type.startswith("video/"):
        return mime_type, "video"
    elif mime_type.startswith("audio/"):
        return mime_type, "audio"
    else:
        return mime_type, "document"


def get_filename(file_path: str | None, url: str | None) -> str | None:
    """Extract filename from path or URL."""
    if file_path:
        return Path(file_path).name
    if url:
        # Extract filename from URL
        from urllib.parse import urlparse, unquote
        parsed = urlparse(url)
        path = unquote(parsed.path)
        return Path(path).name if path else None
    return None


def ensure_temp_dir() -> Path:
    """Ensure temp directory exists and return its path."""
    settings = get_settings()
    # Use first allowed dir or default temp
    if settings.ALLOWED_FILE_DIRS:
        temp_dir = Path(settings.ALLOWED_FILE_DIRS[0]) / "temp"
    else:
        temp_dir = Path("/tmp/uploads/temp")

    temp_dir.mkdir(parents=True, exist_ok=True)
    return temp_dir
