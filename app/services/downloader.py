"""File downloader service for Telegram Upload Service."""

import os
import uuid
from pathlib import Path

import httpx

from app.config import get_settings
from app.models import ErrorCode, ErrorInfo
from app.utils.file_utils import check_file_size_limit, ensure_temp_dir, get_filename


class Downloader:
    """Service for downloading files from URLs."""

    def __init__(self, timeout: float = 300.0, max_redirects: int = 10):
        """Initialize downloader with timeout and redirect settings."""
        self.timeout = timeout
        self.max_redirects = max_redirects
        self.settings = get_settings()

    async def download(
        self,
        url: str,
        local_path: str | None = None,
    ) -> tuple[str | None, ErrorInfo | None]:
        """
        Download a file from URL.

        Args:
            url: URL to download from
            local_path: Optional local path to save to (generates temp path if None)

        Returns:
            Tuple of (downloaded_file_path, error_info)
        """
        # Determine local path
        if local_path:
            save_path = Path(local_path)
            save_path.parent.mkdir(parents=True, exist_ok=True)
        else:
            temp_dir = ensure_temp_dir()
            filename = get_filename(None, url) or f"download_{uuid.uuid4().hex[:8]}"
            save_path = temp_dir / filename

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout,
                max_redirects=self.max_redirects,
                follow_redirects=True,
            ) as client:
                # Stream the download to handle large files
                async with client.stream("GET", url) as response:
                    if response.status_code != 200:
                        return None, ErrorInfo(
                            code=ErrorCode.FILE_URL_UNREACHABLE,
                            message=f"Failed to download file: HTTP {response.status_code}",
                            details={"url": url, "status_code": response.status_code}
                        )

                    # Check content length if available
                    content_length = response.headers.get("content-length")
                    if content_length:
                        size = int(content_length)
                        if size > self.settings.MAX_FILE_SIZE:
                            return None, ErrorInfo(
                                code=ErrorCode.FILE_TOO_LARGE,
                                message=f"File size ({size} bytes) exceeds limit ({self.settings.MAX_FILE_SIZE} bytes)",
                                details={"file_size": size, "max_size": self.settings.MAX_FILE_SIZE}
                            )

                    # Write to file
                    total_size = 0
                    with open(save_path, "wb") as f:
                        async for chunk in response.aiter_bytes(chunk_size=8192):
                            total_size += len(chunk)

                            # Check size limit during download
                            if total_size > self.settings.MAX_FILE_SIZE:
                                # Clean up partial file
                                os.remove(save_path)
                                return None, ErrorInfo(
                                    code=ErrorCode.FILE_TOO_LARGE,
                                    message=f"Downloaded file exceeds size limit during transfer",
                                    details={"downloaded_size": total_size, "max_size": self.settings.MAX_FILE_SIZE}
                                )

                            f.write(chunk)

            # Final size check
            is_valid, error = check_file_size_limit(str(save_path))
            if not is_valid:
                os.remove(save_path)
                return None, error

            return str(save_path), None

        except httpx.TimeoutException:
            # Clean up partial file
            if save_path.exists():
                os.remove(save_path)
            return None, ErrorInfo(
                code=ErrorCode.FILE_URL_UNREACHABLE,
                message="Download timed out",
                details={"url": url, "timeout": self.timeout}
            )
        except httpx.RequestError as e:
            # Clean up partial file
            if save_path.exists():
                os.remove(save_path)
            return None, ErrorInfo(
                code=ErrorCode.FILE_URL_UNREACHABLE,
                message=f"Failed to download file: {e}",
                details={"url": url, "error": str(e)}
            )
        except Exception as e:
            # Clean up partial file
            if save_path.exists():
                os.remove(save_path)
            return None, ErrorInfo(
                code=ErrorCode.DOWNLOAD_FAILED,
                message=f"Download failed: {e}",
                details={"url": url, "error": str(e)}
            )

    async def get_content_info(self, url: str) -> tuple[dict | None, ErrorInfo | None]:
        """
        Get content information from URL without downloading.

        Returns:
            Tuple of (content_info, error_info)
            content_info contains: content_type, content_length, filename
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.head(url, follow_redirects=True)

                if response.status_code != 200:
                    return None, ErrorInfo(
                        code=ErrorCode.FILE_URL_UNREACHABLE,
                        message=f"Failed to get file info: HTTP {response.status_code}",
                        details={"url": url, "status_code": response.status_code}
                    )

                content_type = response.headers.get("content-type")
                content_length = response.headers.get("content-length")
                content_disposition = response.headers.get("content-disposition", "")

                # Try to extract filename from Content-Disposition
                filename = None
                if "filename=" in content_disposition:
                    filename = content_disposition.split("filename=")[1].strip('"\'')

                if not filename:
                    filename = get_filename(None, url)

                return {
                    "content_type": content_type,
                    "content_length": int(content_length) if content_length else None,
                    "filename": filename,
                }, None

        except Exception as e:
            return None, ErrorInfo(
                code=ErrorCode.FILE_URL_UNREACHABLE,
                message=f"Failed to get file info: {e}",
                details={"url": url, "error": str(e)}
            )


# Global downloader instance
_downloader: Downloader | None = None


def get_downloader() -> Downloader:
    """Get the global downloader instance."""
    global _downloader
    if _downloader is None:
        _downloader = Downloader()
    return _downloader
