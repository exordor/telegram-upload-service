"""API dependencies for Telegram Upload Service."""

from typing import Annotated

from fastapi import Depends, HTTPException, Path

from app.models import ERROR_STATUS_MAP, ErrorCode, Tenant
from app.services.storage import Storage, get_storage


def get_db() -> Storage:
    """Get database storage instance."""
    return get_storage()


DBDep = Annotated[Storage, Depends(get_db)]


def get_tenant(
    tenant_id: Annotated[str, Path(description="Tenant ID")],
    db: DBDep,
) -> Tenant:
    """Get tenant by ID or raise 404."""
    tenant = db.get_tenant(tenant_id)
    if not tenant:
        raise HTTPException(
            status_code=404,
            detail={
                "code": ErrorCode.TENANT_NOT_FOUND,
                "message": f"Tenant {tenant_id} not found",
            }
        )
    if not tenant.is_active:
        raise HTTPException(
            status_code=404,
            detail={
                "code": ErrorCode.TENANT_NOT_FOUND,
                "message": f"Tenant {tenant_id} is not active",
            }
        )
    return tenant


def get_tenant_optional(
    tenant_id: str | None,
    db: DBDep,
) -> Tenant | None:
    """Get tenant by ID (optional)."""
    if not tenant_id:
        return None
    return db.get_tenant(tenant_id)
