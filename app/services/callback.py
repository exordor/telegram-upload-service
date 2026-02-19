"""Webhook callback service for Telegram Upload Service."""

import asyncio
from datetime import datetime
from typing import Any

import httpx

from app.config import get_settings
from app.models import ErrorInfo, UploadResult


class CallbackService:
    """Service for sending webhook callbacks."""

    def __init__(self, timeout: float = 30.0):
        """Initialize callback service."""
        self.timeout = timeout
        self.settings = get_settings()

    async def send_callback(
        self,
        callback_url: str,
        event: str,
        job_id: str,
        tenant_id: str,
        result: UploadResult | None = None,
        error: ErrorInfo | None = None,
        callback_headers: dict[str, str] | None = None,
        max_retries: int | None = None,
    ) -> tuple[bool, ErrorInfo | None]:
        """
        Send a webhook callback.

        Args:
            callback_url: URL to send callback to
            event: Event type (e.g., 'upload.completed', 'upload.failed')
            job_id: Job ID
            tenant_id: Tenant ID
            result: Upload result (for success callbacks)
            error: Error info (for failure callbacks)
            callback_headers: Custom headers to include
            max_retries: Maximum retry attempts (uses settings if None)

        Returns:
            Tuple of (success, error_info)
        """
        max_retries = max_retries or self.settings.MAX_RETRIES
        retry_delay = self.settings.RETRY_DELAY
        backoff = self.settings.RETRY_BACKOFF

        payload = self._build_payload(
            event=event,
            job_id=job_id,
            tenant_id=tenant_id,
            result=result,
            error=error,
        )

        headers = {
            "Content-Type": "application/json",
            "User-Agent": f"{self.settings.APP_NAME}/callback",
        }
        if callback_headers:
            headers.update(callback_headers)

        last_error: ErrorInfo | None = None

        for attempt in range(max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(callback_url, json=payload, headers=headers)

                    if response.status_code < 400:
                        return True, None

                    last_error = ErrorInfo(
                        code="CALLBACK_FAILED",
                        message=f"Callback returned HTTP {response.status_code}",
                        details={
                            "status_code": response.status_code,
                            "response": response.text[:500] if response.text else None,
                        }
                    )

            except httpx.TimeoutException:
                last_error = ErrorInfo(
                    code="CALLBACK_FAILED",
                    message="Callback request timed out",
                    details={"timeout": self.timeout}
                )
            except Exception as e:
                last_error = ErrorInfo(
                    code="CALLBACK_FAILED",
                    message=f"Callback request failed: {e}",
                    details={"error": str(e)}
                )

            # Wait before retry (except on last attempt)
            if attempt < max_retries:
                delay = retry_delay * (backoff ** attempt)
                await asyncio.sleep(delay)

        return False, last_error

    def _build_payload(
        self,
        event: str,
        job_id: str,
        tenant_id: str,
        result: UploadResult | None = None,
        error: ErrorInfo | None = None,
    ) -> dict[str, Any]:
        """Build callback payload."""
        payload: dict[str, Any] = {
            "event": event,
            "job_id": job_id,
            "tenant_id": tenant_id,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }

        if result:
            payload["result"] = {
                "message_id": result.message_id,
                "chat_id": result.chat_id,
                "message_link": result.message_link,
                "public_link": result.public_link,
            }

        if error:
            payload["error"] = {
                "code": error.code,
                "message": error.message,
                "details": error.details,
            }

        return payload

    async def send_completion_callback(
        self,
        callback_url: str,
        job_id: str,
        tenant_id: str,
        result: UploadResult,
        callback_headers: dict[str, str] | None = None,
    ) -> tuple[bool, ErrorInfo | None]:
        """Send upload completion callback."""
        return await self.send_callback(
            callback_url=callback_url,
            event="upload.completed",
            job_id=job_id,
            tenant_id=tenant_id,
            result=result,
            callback_headers=callback_headers,
        )

    async def send_failure_callback(
        self,
        callback_url: str,
        job_id: str,
        tenant_id: str,
        error: ErrorInfo,
        callback_headers: dict[str, str] | None = None,
    ) -> tuple[bool, ErrorInfo | None]:
        """Send upload failure callback."""
        return await self.send_callback(
            callback_url=callback_url,
            event="upload.failed",
            job_id=job_id,
            tenant_id=tenant_id,
            error=error,
            callback_headers=callback_headers,
        )


# Global callback service instance
_callback_service: CallbackService | None = None


def get_callback_service() -> CallbackService:
    """Get the global callback service instance."""
    global _callback_service
    if _callback_service is None:
        _callback_service = CallbackService()
    return _callback_service
