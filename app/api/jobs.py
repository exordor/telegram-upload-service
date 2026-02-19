"""Job status API endpoints."""

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import DBDep
from app.models import ErrorCode, JobListResponse, JobResponse, UploadJob

router = APIRouter(prefix="/jobs", tags=["jobs"])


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


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    db: DBDep,
    job_id: str,
) -> JobResponse:
    """Get upload job status by ID."""
    job = db.get_job(job_id)
    if not job:
        raise HTTPException(
            status_code=404,
            detail={
                "code": ErrorCode.JOB_NOT_FOUND,
                "message": f"Job {job_id} not found",
            }
        )

    return _create_job_response(job)


@router.get("/", response_model=JobListResponse)
def list_jobs(
    db: DBDep,
    tenant_id: str | None = Query(default=None, description="Filter by tenant ID"),
    status: str | None = Query(default=None, description="Filter by status"),
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=50, ge=1, le=100, description="Items per page"),
) -> JobListResponse:
    """
    List upload jobs with optional filters.

    Supports pagination and filtering by tenant_id and status.
    """
    jobs, total = db.list_jobs(
        tenant_id=tenant_id,
        status=status,
        page=page,
        page_size=page_size,
    )

    return JobListResponse(
        jobs=[_create_job_response(job) for job in jobs],
        total=total,
        page=page,
        page_size=page_size,
    )
