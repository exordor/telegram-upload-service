"""Telegram Bot API client service."""

from typing import Any

import httpx

from app.config import get_settings
from app.models import ErrorCode, ErrorInfo
from app.utils.file_utils import detect_file_type


class TelegramClient:
    """Client for Telegram Bot API via Local Bot API server."""

    def __init__(self, bot_token: str, api_base_url: str | None = None, timeout: float = 300.0):
        """Initialize Telegram client."""
        self.bot_token = bot_token
        self.api_base_url = api_base_url or get_settings().TELEGRAM_API_URL
        self.timeout = timeout

    def _get_api_url(self, method: str) -> str:
        """Get full API URL for a method."""
        return f"{self.api_base_url}/bot{self.bot_token}/{method}"

    async def _make_request(
        self,
        method: str,
        data: dict | None = None,
        files: dict | None = None,
    ) -> tuple[dict | None, ErrorInfo | None]:
        """Make a request to Telegram Bot API."""
        url = self._get_api_url(method)

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                if files:
                    # Convert all values to strings for multipart/form-data
                    form_data = {k: str(v) if v is not None else "" for k, v in (data or {}).items()}
                    response = await client.post(url, data=form_data, files=files)
                else:
                    response = await client.post(url, json=data)

                result = response.json()

                if not result.get("ok"):
                    error_code = ErrorCode.UPLOAD_FAILED
                    error_description = result.get("description", "Unknown error")

                    # Map specific Telegram errors
                    if "file is too big" in error_description.lower():
                        error_code = ErrorCode.FILE_TOO_LARGE
                    elif "wrong file identifier" in error_description.lower():
                        error_code = ErrorCode.INVALID_FILE_TYPE
                    elif "too many requests" in error_description.lower():
                        error_code = ErrorCode.RATE_LIMITED

                    return None, ErrorInfo(
                        code=error_code,
                        message=error_description,
                        details={"telegram_error_code": result.get("error_code")}
                    )

                return result.get("result"), None

        except httpx.TimeoutException:
            return None, ErrorInfo(
                code=ErrorCode.UPLOAD_FAILED,
                message="Request to Telegram API timed out",
                details={"timeout": self.timeout}
            )
        except Exception as e:
            return None, ErrorInfo(
                code=ErrorCode.UPLOAD_FAILED,
                message=f"Failed to communicate with Telegram API: {e}",
                details={"error": str(e)}
            )

    async def get_me(self) -> tuple[dict | None, ErrorInfo | None]:
        """Get bot information."""
        return await self._make_request("getMe")

    async def get_chat(self, chat_id: int) -> tuple[dict | None, ErrorInfo | None]:
        """Get chat information."""
        return await self._make_request("getChat", {"chat_id": chat_id})

    async def send_file(
        self,
        chat_id: int,
        file_path: str,
        caption: str | None = None,
        parse_mode: str | None = None,
        topic_id: int | None = None,
        disable_notification: bool = False,
        # Video metadata
        thumbnail_path: str | None = None,
        duration: int | None = None,
        width: int | None = None,
        height: int | None = None,
    ) -> tuple[dict | None, ErrorInfo | None]:
        """
        Send a file to a chat.

        Automatically detects file type and uses appropriate API method.
        """
        _, file_category = detect_file_type(file_path)

        # Choose the right API method based on file type
        if file_category == "photo":
            return await self.send_photo(
                chat_id=chat_id,
                file_path=file_path,
                caption=caption,
                parse_mode=parse_mode,
                topic_id=topic_id,
                disable_notification=disable_notification,
            )
        elif file_category == "video":
            return await self.send_video(
                chat_id=chat_id,
                file_path=file_path,
                caption=caption,
                parse_mode=parse_mode,
                topic_id=topic_id,
                disable_notification=disable_notification,
                thumbnail_path=thumbnail_path,
                duration=duration,
                width=width,
                height=height,
            )
        elif file_category == "audio":
            return await self.send_audio(
                chat_id=chat_id,
                file_path=file_path,
                caption=caption,
                parse_mode=parse_mode,
                topic_id=topic_id,
                disable_notification=disable_notification,
            )
        else:
            return await self.send_document(
                chat_id=chat_id,
                file_path=file_path,
                caption=caption,
                parse_mode=parse_mode,
                topic_id=topic_id,
                disable_notification=disable_notification,
            )

    async def send_video(
        self,
        chat_id: int,
        file_path: str,
        caption: str | None = None,
        parse_mode: str | None = None,
        topic_id: int | None = None,
        disable_notification: bool = False,
        supports_streaming: bool = True,
        thumbnail_path: str | None = None,
        duration: int | None = None,
        width: int | None = None,
        height: int | None = None,
    ) -> tuple[dict | None, ErrorInfo | None]:
        """Send a video file with optional metadata."""
        data: dict[str, Any] = {
            "chat_id": chat_id,
            "supports_streaming": supports_streaming,
            "disable_notification": disable_notification,
        }

        if caption:
            data["caption"] = caption
        if parse_mode:
            data["parse_mode"] = parse_mode
        if topic_id:
            data["message_thread_id"] = topic_id
        if duration is not None:
            data["duration"] = duration
        if width is not None:
            data["width"] = width
        if height is not None:
            data["height"] = height

        files: dict[str, tuple] = {}
        with open(file_path, "rb") as f:
            video_content = f.read()
            files["video"] = (file_path.split("/")[-1], video_content)

        # Add thumbnail if provided
        if thumbnail_path:
            try:
                with open(thumbnail_path, "rb") as f:
                    thumbnail_content = f.read()
                    files["thumbnail"] = ("thumbnail.jpg", thumbnail_content)
            except Exception as e:
                import logging
                logging.warning(f"Failed to read thumbnail: {e}")

        return await self._make_request("sendVideo", data=data, files=files)

    async def send_photo(
        self,
        chat_id: int,
        file_path: str,
        caption: str | None = None,
        parse_mode: str | None = None,
        topic_id: int | None = None,
        disable_notification: bool = False,
    ) -> tuple[dict | None, ErrorInfo | None]:
        """Send a photo."""
        data: dict[str, Any] = {
            "chat_id": chat_id,
            "disable_notification": disable_notification,
        }

        if caption:
            data["caption"] = caption
        if parse_mode:
            data["parse_mode"] = parse_mode
        if topic_id:
            data["message_thread_id"] = topic_id

        with open(file_path, "rb") as f:
            files = {"photo": (file_path.split("/")[-1], f)}
            return await self._make_request("sendPhoto", data=data, files=files)

    async def send_audio(
        self,
        chat_id: int,
        file_path: str,
        caption: str | None = None,
        parse_mode: str | None = None,
        topic_id: int | None = None,
        disable_notification: bool = False,
    ) -> tuple[dict | None, ErrorInfo | None]:
        """Send an audio file."""
        data: dict[str, Any] = {
            "chat_id": chat_id,
            "disable_notification": disable_notification,
        }

        if caption:
            data["caption"] = caption
        if parse_mode:
            data["parse_mode"] = parse_mode
        if topic_id:
            data["message_thread_id"] = topic_id

        with open(file_path, "rb") as f:
            files = {"audio": (file_path.split("/")[-1], f)}
            return await self._make_request("sendAudio", data=data, files=files)

    async def send_document(
        self,
        chat_id: int,
        file_path: str,
        caption: str | None = None,
        parse_mode: str | None = None,
        topic_id: int | None = None,
        disable_notification: bool = False,
    ) -> tuple[dict | None, ErrorInfo | None]:
        """Send a document."""
        data: dict[str, Any] = {
            "chat_id": chat_id,
            "disable_notification": disable_notification,
        }

        if caption:
            data["caption"] = caption
        if parse_mode:
            data["parse_mode"] = parse_mode
        if topic_id:
            data["message_thread_id"] = topic_id

        with open(file_path, "rb") as f:
            files = {"document": (file_path.split("/")[-1], f)}
            return await self._make_request("sendDocument", data=data, files=files)

    async def send_media_group(
        self,
        chat_id: int,
        files: list[dict],
        topic_id: int | None = None,
        disable_notification: bool = False,
    ) -> tuple[list | None, ErrorInfo | None]:
        """
        Send a group of photos/videos as an album.

        Args:
            chat_id: Target chat ID
            files: List of file info dicts with 'path' and optional 'caption'
            topic_id: Topic/thread ID for supergroups
            disable_notification: Send silently

        Returns:
            Tuple of (messages, error_info)
        """
        import json

        data: dict[str, Any] = {
            "chat_id": chat_id,
            "disable_notification": disable_notification,
        }

        if topic_id:
            data["message_thread_id"] = topic_id

        # Build media group
        media = []
        file_handles = {}
        for i, file_info in enumerate(files):
            file_path = file_info["path"]
            _, file_category = detect_file_type(file_path)

            media_item = {
                "type": file_category if file_category in ("photo", "video") else "document",
                "media": f"attach://file{i}",
            }

            if file_info.get("caption"):
                media_item["caption"] = file_info["caption"]
            if file_info.get("parse_mode"):
                media_item["parse_mode"] = file_info["parse_mode"]

            media.append(media_item)

            # Open file and add to handles
            f = open(file_path, "rb")  # noqa: SIM115
            file_handles[f"file{i}"] = (file_path.split("/")[-1], f)

        data["media"] = json.dumps(media)

        try:
            result, error = await self._make_request("sendMediaGroup", data=data, files=file_handles)
            return result, error
        finally:
            # Close all file handles
            for handle in file_handles.values():
                handle[1].close()


def generate_message_link(chat_id: int, message_id: int, username: str | None = None) -> dict[str, str | None]:
    """
    Generate message links.

    Args:
        chat_id: Chat/channel ID
        message_id: Message ID
        username: Channel/group username (for public links)

    Returns:
        Dict with 'message_link' (private) and 'public_link' (if available)
    """
    # For supergroups/channels, chat_id is negative (e.g., -1001234567890)
    # The internal ID is chat_id + 1000000000000
    if chat_id < 0:
        # Remove -100 prefix for private link
        channel_id = str(chat_id)[4:] if str(chat_id).startswith("-100") else str(chat_id)[1:]
        message_link = f"https://t.me/c/{channel_id}/{message_id}"
    else:
        message_link = None

    # Public link if we have username
    public_link = f"https://t.me/{username}/{message_id}" if username else None

    return {
        "message_link": message_link,
        "public_link": public_link,
    }

# Debug logging patch
import logging
_logger = logging.getLogger(__name__)
