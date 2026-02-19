"""Upload tasks for Celery."""

import asyncio
import os
from typing import Any

from app.models import ErrorInfo, UploadResult
from app.services.callback import get_callback_service
from app.services.downloader import get_downloader
from app.services.storage import get_storage
from app.services.telegram import TelegramClient, generate_message_link
from app.tasks.celery_app import celery_app
from app.utils.file_utils import validate_file_path


def run_async(coro):
    """Run async function in sync context."""
    return asyncio.run(coro)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def process_upload(self, job_id: str) -> dict[str, Any]:
    """
    Process an upload job.

    Args:
        job_id: The job ID to process

    Returns:
        Dict with job result info
    """
    return run_async(_process_upload_async(self, job_id))


async def _process_upload_async(task, job_id: str) -> dict[str, Any]:
    """Async implementation of upload processing."""
    storage = get_storage()
    downloader = get_downloader()
    callback_service = get_callback_service()

    # Get job
    job = storage.get_job(job_id)
    if not job:
        return {"success": False, "error": "Job not found"}

    # Get tenant
    tenant = storage.get_tenant(job.tenant_id)
    if not tenant:
        error = ErrorInfo(
            code="TENANT_NOT_FOUND",
            message=f"Tenant {job.tenant_id} not found",
        )
        storage.update_job_status(job_id, "failed", error=error.model_dump())
        return {"success": False, "error": "Tenant not found"}

    # Update status to processing
    storage.update_job_status(job_id, "processing")

    try:
        # Determine file source
        file_path = None
        temp_file = False

        if job.file_path:
            # Validate local file path
            is_valid, error = validate_file_path(job.file_path)
            if not is_valid:
                storage.update_job_status(job_id, "failed", error=error.model_dump())  # type: ignore
                await _send_failure_callback(callback_service, tenant, job_id, error)
                return {"success": False, "error": error.message}

            file_path = job.file_path

        elif job.file_url:
            # Download from URL
            downloaded_path, error = await downloader.download(job.file_url)
            if error:
                storage.update_job_status(job_id, "failed", error=error.model_dump())
                await _send_failure_callback(callback_service, tenant, job_id, error)
                return {"success": False, "error": error.message}

            file_path = downloaded_path
            temp_file = True

        else:
            error = ErrorInfo(
                code="INVALID_REQUEST",
                message="No file_url or file_path provided",
            )
            storage.update_job_status(job_id, "failed", error=error.model_dump())
            await _send_failure_callback(callback_service, tenant, job_id, error)
            return {"success": False, "error": error.message}

        # Create Telegram client
        tg_client = TelegramClient(
            bot_token=tenant.bot_token,
            api_base_url=tenant.api_base_url,
        )

        # Determine chat and topic IDs
        chat_id = job.chat_id or tenant.default_chat_id
        topic_id = job.topic_id or tenant.default_topic_id

        # Send file
        result, error = await tg_client.send_file(
            chat_id=chat_id,
            file_path=file_path,
            caption=job.caption,
            parse_mode=job.parse_mode,
            topic_id=topic_id,
        )

        # Clean up temp file
        if temp_file and file_path and os.path.exists(file_path):
            os.remove(file_path)

        if error:
            storage.update_job_status(job_id, "failed", error=error.model_dump())
            await _send_failure_callback(callback_service, tenant, job_id, error)

            # Retry on rate limit
            if error.code == "RATE_LIMITED":
                raise task.retry(exc=Exception(error.message))

            return {"success": False, "error": error.message}

        # Generate message links
        chat_info, _ = await tg_client.get_chat(chat_id)
        username = chat_info.get("username") if chat_info else None

        links = generate_message_link(
            chat_id=chat_id,
            message_id=result["message_id"],
            username=username,
        )

        upload_result = UploadResult(
            message_id=result["message_id"],
            chat_id=chat_id,
            message_link=links["message_link"],
            public_link=links["public_link"],
        )

        # Update job status
        storage.update_job_status(
            job_id,
            "completed",
            result=upload_result.model_dump(),
        )

        # Send success callback
        if tenant.callback_url:
            await callback_service.send_completion_callback(
                callback_url=tenant.callback_url,
                job_id=job_id,
                tenant_id=tenant.id,
                result=upload_result,
                callback_headers=tenant.callback_headers,
            )

        return {
            "success": True,
            "message_id": result["message_id"],
            "message_link": upload_result.message_link,
            "public_link": upload_result.public_link,
        }

    except Exception as e:
        error = ErrorInfo(
            code="UPLOAD_FAILED",
            message=f"Upload processing failed: {e}",
            details={"error": str(e)},
        )
        storage.update_job_status(job_id, "failed", error=error.model_dump())

        if tenant:
            await _send_failure_callback(callback_service, tenant, job_id, error)

        # Retry on transient errors
        if task.request.retries < task.max_retries:
            raise task.retry(exc=e)

        return {"success": False, "error": str(e)}


async def _send_failure_callback(
    callback_service,
    tenant,
    job_id: str,
    error: ErrorInfo,
) -> None:
    """Send failure callback if configured."""
    if tenant.callback_url:
        await callback_service.send_failure_callback(
            callback_url=tenant.callback_url,
            job_id=job_id,
            tenant_id=tenant.id,
            error=error,
            callback_headers=tenant.callback_headers,
        )


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def process_album_upload(self, job_id: str, files: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Process an album upload job.

    Args:
        job_id: The job ID to process
        files: List of file info dicts

    Returns:
        Dict with job result info
    """
    return run_async(_process_album_upload_async(self, job_id, files))


async def _process_album_upload_async(
    task,
    job_id: str,
    files: list[dict[str, Any]],
) -> dict[str, Any]:
    """Async implementation of album upload processing."""
    storage = get_storage()
    callback_service = get_callback_service()

    # Get job
    job = storage.get_job(job_id)
    if not job:
        return {"success": False, "error": "Job not found"}

    # Get tenant
    tenant = storage.get_tenant(job.tenant_id)
    if not tenant:
        error = ErrorInfo(
            code="TENANT_NOT_FOUND",
            message=f"Tenant {job.tenant_id} not found",
        )
        storage.update_job_status(job_id, "failed", error=error.model_dump())
        return {"success": False, "error": "Tenant not found"}

    # Update status to processing
    storage.update_job_status(job_id, "processing")

    try:
        downloader = get_downloader()

        # Prepare files
        prepared_files = []
        temp_files = []

        for file_info in files:
            file_path = None

            if file_info.get("path"):
                # Validate local file
                is_valid, error = validate_file_path(file_info["path"])
                if not is_valid:
                    storage.update_job_status(job_id, "failed", error=error.model_dump())  # type: ignore
                    return {"success": False, "error": error.message}
                file_path = file_info["path"]

            elif file_info.get("url"):
                # Download
                downloaded_path, error = await downloader.download(file_info["url"])
                if error:
                    storage.update_job_status(job_id, "failed", error=error.model_dump())
                    return {"success": False, "error": error.message}
                file_path = downloaded_path
                temp_files.append(downloaded_path)

            if file_path:
                prepared_files.append({
                    "path": file_path,
                    "caption": file_info.get("caption"),
                    "parse_mode": file_info.get("parse_mode"),
                })

        # Create Telegram client
        tg_client = TelegramClient(
            bot_token=tenant.bot_token,
            api_base_url=tenant.api_base_url,
        )

        # Determine chat and topic IDs
        chat_id = job.chat_id or tenant.default_chat_id
        topic_id = job.topic_id or tenant.default_topic_id

        # Send album
        results, error = await tg_client.send_media_group(
            chat_id=chat_id,
            files=prepared_files,
            topic_id=topic_id,
        )

        # Clean up temp files
        for temp_file in temp_files:
            if os.path.exists(temp_file):
                os.remove(temp_file)

        if error:
            storage.update_job_status(job_id, "failed", error=error.model_dump())
            await _send_failure_callback(callback_service, tenant, job_id, error)

            if error.code == "RATE_LIMITED":
                raise task.retry(exc=Exception(error.message))

            return {"success": False, "error": error.message}

        # Get first message for result
        first_message = results[0] if results else None
        chat_info, _ = await tg_client.get_chat(chat_id)
        username = chat_info.get("username") if chat_info else None

        links = generate_message_link(
            chat_id=chat_id,
            message_id=first_message["message_id"],
            username=username,
        )

        upload_result = UploadResult(
            message_id=first_message["message_id"],
            chat_id=chat_id,
            message_link=links["message_link"],
            public_link=links["public_link"],
        )

        # Update job status
        storage.update_job_status(
            job_id,
            "completed",
            result=upload_result.model_dump(),
        )

        # Send callback
        if tenant.callback_url:
            await callback_service.send_completion_callback(
                callback_url=tenant.callback_url,
                job_id=job_id,
                tenant_id=tenant.id,
                result=upload_result,
                callback_headers=tenant.callback_headers,
            )

        return {
            "success": True,
            "message_count": len(results),
            "message_id": first_message["message_id"],
            "message_link": upload_result.message_link,
            "public_link": upload_result.public_link,
        }

    except Exception as e:
        error = ErrorInfo(
            code="UPLOAD_FAILED",
            message=f"Album upload failed: {e}",
            details={"error": str(e)},
        )
        storage.update_job_status(job_id, "failed", error=error.model_dump())

        if tenant:
            await _send_failure_callback(callback_service, tenant, job_id, error)

        if task.request.retries < task.max_retries:
            raise task.retry(exc=e)

        return {"success": False, "error": str(e)}
