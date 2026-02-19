"""Upload API endpoints."""

import asyncio
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from app.api.deps import DBDep, get_tenant
from app.models import (
    AlbumRequest,
    ErrorCode,
    JobResponse,
    Tenant,
    UploadJob,
    UploadRequest,
    UploadResult,
)
from app.services.telegram import TelegramClient, generate_message_link
from app.services.storage import Storage
from app.tasks.upload import process_album_upload, process_upload
from app.utils.file_utils import validate_file_path

router = APIRouter(prefix="/upload", tags=["upload"])


def _create_job_response(job: UploadJob) -> JobResponse:
    """Create JobResponse from UploadJob."""
    return JobResponse(
        job_id=job.id,
        status=job.status,
        tenant_id=job.tenant_id,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        result=job.result,
        error=job.error,
    )


@router.post("/", response_model=JobResponse)
async def upload_sync(
    db: DBDep,
    request: UploadRequest,
    background_tasks: BackgroundTasks,
) -> JobResponse:
    """
    Synchronous upload - waits for completion.

    Returns the job with result when done.
    """
    # Validate tenant
    tenant = db.get_tenant(request.tenant_id)
    if not tenant or not tenant.is_active:
        raise HTTPException(
            status_code=404,
            detail={
                "code": ErrorCode.TENANT_NOT_FOUND,
                "message": f"Tenant {request.tenant_id} not found or inactive",
            }
        )

    # Validate file path if provided
    if request.file_path:
        is_valid, error = validate_file_path(request.file_path)
        if not is_valid:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": error.code,
                    "message": error.message,
                    "details": error.details,
                }
            )

    # Create job
    job = db.create_job(request.tenant_id, request)

    # Process synchronously
    result = await _process_upload_directly(db, tenant, job)

    return _create_job_response(result)


async def _process_upload_directly(
    db: Storage,
    tenant: Tenant,
    job: UploadJob,
) -> UploadJob:
    """Process upload directly (not via Celery)."""
    from app.services.callback import get_callback_service
    from app.services.downloader import get_downloader

    downloader = get_downloader()
    callback_service = get_callback_service()

    # Update status
    db.update_job_status(job.id, "processing")

    file_path = None
    temp_file = False
    thumbnail_path = None
    temp_thumbnail = False

    try:
        # Determine file source
        if job.file_path:
            file_path = job.file_path
        elif job.file_url:
            downloaded_path, error = await downloader.download(job.file_url)
            if error:
                db.update_job_status(job.id, "failed", error=error.model_dump())
                return db.get_job(job.id)  # type: ignore
            file_path = downloaded_path
            temp_file = True
        else:
            from app.models import ErrorInfo
            error = ErrorInfo(
                code=ErrorCode.INVALID_REQUEST,
                message="No file_url or file_path provided",
            )
            db.update_job_status(job.id, "failed", error=error.model_dump())
            return db.get_job(job.id)  # type: ignore

        # Download thumbnail if URL provided
        if job.thumbnail_url and not job.thumbnail_path:
            downloaded_thumb, _ = await downloader.download(job.thumbnail_url)
            if downloaded_thumb:
                thumbnail_path = downloaded_thumb
                temp_thumbnail = True
        elif job.thumbnail_path:
            thumbnail_path = job.thumbnail_path

        # Create Telegram client
        tg_client = TelegramClient(
            bot_token=tenant.bot_token,
            api_base_url=tenant.api_base_url,
        )

        # Determine chat and topic IDs
        chat_id = job.chat_id or tenant.default_chat_id
        topic_id = job.topic_id or tenant.default_topic_id

        # Send file with metadata
        result, error = await tg_client.send_file(
            chat_id=chat_id,
            file_path=file_path,
            caption=job.caption,
            parse_mode=job.parse_mode,
            topic_id=topic_id,
            thumbnail_path=thumbnail_path,
            duration=job.duration,
            width=job.width,
            height=job.height,
        )

        # Clean up temp files
        import os
        if temp_file and file_path and os.path.exists(file_path):
            os.remove(file_path)
        if temp_thumbnail and thumbnail_path and os.path.exists(thumbnail_path):
            os.remove(thumbnail_path)

        if error:
            db.update_job_status(job.id, "failed", error=error.model_dump())
            return db.get_job(job.id)  # type: ignore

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
        db.update_job_status(job.id, "completed", result=upload_result.model_dump())

        # Send callback
        if tenant.callback_url:
            await callback_service.send_completion_callback(
                callback_url=tenant.callback_url,
                job_id=job.id,
                tenant_id=tenant.id,
                result=upload_result,
                callback_headers=tenant.callback_headers,
            )

        return db.get_job(job.id)  # type: ignore

    except Exception as e:
        from app.models import ErrorInfo
        import os

        if temp_file and file_path and os.path.exists(file_path):
            os.remove(file_path)
        if temp_thumbnail and thumbnail_path and os.path.exists(thumbnail_path):
            os.remove(thumbnail_path)

        error = ErrorInfo(
            code=ErrorCode.UPLOAD_FAILED,
            message=f"Upload failed: {e}",
            details={"error": str(e)},
        )
        db.update_job_status(job.id, "failed", error=error.model_dump())

        if tenant.callback_url:
            await callback_service.send_failure_callback(
                callback_url=tenant.callback_url,
                job_id=job.id,
                tenant_id=tenant.id,
                error=error,
                callback_headers=tenant.callback_headers,
            )

        return db.get_job(job.id)  # type: ignore


@router.post("/async", response_model=JobResponse, status_code=202)
def upload_async(
    db: DBDep,
    request: UploadRequest,
) -> JobResponse:
    """
    Asynchronous upload - returns immediately with job_id.

    The upload is processed in the background via Celery.
    """
    # Validate tenant
    tenant = db.get_tenant(request.tenant_id)
    if not tenant or not tenant.is_active:
        raise HTTPException(
            status_code=404,
            detail={
                "code": ErrorCode.TENANT_NOT_FOUND,
                "message": f"Tenant {request.tenant_id} not found or inactive",
            }
        )

    # Validate file path if provided
    if request.file_path:
        is_valid, error = validate_file_path(request.file_path)
        if not is_valid:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": error.code,
                    "message": error.message,
                    "details": error.details,
                }
            )

    # Create job
    job = db.create_job(request.tenant_id, request)

    # Queue Celery task
    process_upload.delay(job.id)

    return _create_job_response(job)


@router.post("/album", response_model=JobResponse)
async def upload_album_sync(
    db: DBDep,
    request: AlbumRequest,
) -> JobResponse:
    """
    Synchronous album upload - waits for completion.

    Uploads multiple files as an album/group.
    """
    # Validate tenant
    tenant = db.get_tenant(request.tenant_id)
    if not tenant or not tenant.is_active:
        raise HTTPException(
            status_code=404,
            detail={
                "code": ErrorCode.TENANT_NOT_FOUND,
                "message": f"Tenant {request.tenant_id} not found or inactive",
            }
        )

    # Validate files
    for file_info in request.files:
        if file_info.get("path"):
            is_valid, error = validate_file_path(file_info["path"])
            if not is_valid:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "code": error.code,
                        "message": error.message,
                        "details": error.details,
                    }
                )

    # Create job
    job = db.create_job(request.tenant_id, UploadRequest(
        tenant_id=request.tenant_id,
        chat_id=request.chat_id,
        topic_id=request.topic_id,
        caption=request.caption,
    ))

    # Process synchronously
    result = await _process_album_upload_directly(db, tenant, job, request.files)

    return _create_job_response(result)


async def _process_album_upload_directly(
    db: Storage,
    tenant: Tenant,
    job: UploadJob,
    files: list[dict[str, Any]],
) -> UploadJob:
    """Process album upload directly."""
    from app.services.callback import get_callback_service
    from app.services.downloader import get_downloader
    import os

    downloader = get_downloader()
    callback_service = get_callback_service()

    db.update_job_status(job.id, "processing")

    try:
        # Prepare files
        prepared_files = []
        temp_files = []

        for file_info in files:
            file_path = None

            if file_info.get("path"):
                file_path = file_info["path"]
            elif file_info.get("url"):
                downloaded_path, error = await downloader.download(file_info["url"])
                if error:
                    db.update_job_status(job.id, "failed", error=error.model_dump())
                    return db.get_job(job.id)  # type: ignore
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
            db.update_job_status(job.id, "failed", error=error.model_dump())
            return db.get_job(job.id)  # type: ignore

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
        db.update_job_status(job.id, "completed", result=upload_result.model_dump())

        # Send callback
        if tenant.callback_url:
            await callback_service.send_completion_callback(
                callback_url=tenant.callback_url,
                job_id=job.id,
                tenant_id=tenant.id,
                result=upload_result,
                callback_headers=tenant.callback_headers,
            )

        return db.get_job(job.id)  # type: ignore

    except Exception as e:
        from app.models import ErrorInfo

        for temp_file in temp_files:
            if os.path.exists(temp_file):
                os.remove(temp_file)

        error = ErrorInfo(
            code=ErrorCode.UPLOAD_FAILED,
            message=f"Album upload failed: {e}",
            details={"error": str(e)},
        )
        db.update_job_status(job.id, "failed", error=error.model_dump())

        if tenant.callback_url:
            await callback_service.send_failure_callback(
                callback_url=tenant.callback_url,
                job_id=job.id,
                tenant_id=tenant.id,
                error=error,
                callback_headers=tenant.callback_headers,
            )

        return db.get_job(job.id)  # type: ignore


@router.post("/album/async", response_model=JobResponse, status_code=202)
def upload_album_async(
    db: DBDep,
    request: AlbumRequest,
) -> JobResponse:
    """
    Asynchronous album upload - returns immediately with job_id.

    The upload is processed in the background via Celery.
    """
    # Validate tenant
    tenant = db.get_tenant(request.tenant_id)
    if not tenant or not tenant.is_active:
        raise HTTPException(
            status_code=404,
            detail={
                "code": ErrorCode.TENANT_NOT_FOUND,
                "message": f"Tenant {request.tenant_id} not found or inactive",
            }
        )

    # Validate files
    for file_info in request.files:
        if file_info.get("path"):
            is_valid, error = validate_file_path(file_info["path"])
            if not is_valid:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "code": error.code,
                        "message": error.message,
                        "details": error.details,
                    }
                )

    # Create job
    job = db.create_job(request.tenant_id, UploadRequest(
        tenant_id=request.tenant_id,
        chat_id=request.chat_id,
        topic_id=request.topic_id,
        caption=request.caption,
    ))

    # Queue Celery task
    process_album_upload.delay(job.id, request.files)

    return _create_job_response(job)
