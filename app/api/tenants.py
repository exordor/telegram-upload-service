"""Tenant management API endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import DBDep, get_tenant
from app.models import ErrorCode, Tenant, TenantCreate, TenantResponse, TenantUpdate

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.get("/", response_model=list[TenantResponse])
def list_tenants(
    db: DBDep,
    active_only: bool = True,
) -> list[TenantResponse]:
    """List all tenants."""
    tenants = db.list_tenants(active_only=active_only)
    return [
        TenantResponse(
            id=t.id,
            name=t.name,
            api_base_url=t.api_base_url,
            default_chat_id=t.default_chat_id,
            default_topic_id=t.default_topic_id,
            callback_url=t.callback_url,
            created_at=t.created_at,
            updated_at=t.updated_at,
            is_active=t.is_active,
        )
        for t in tenants
    ]


@router.post("/", response_model=TenantResponse, status_code=201)
def create_tenant(
    db: DBDep,
    data: TenantCreate,
) -> TenantResponse:
    """Create a new tenant."""
    tenant = db.create_tenant(data)
    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        api_base_url=tenant.api_base_url,
        default_chat_id=tenant.default_chat_id,
        default_topic_id=tenant.default_topic_id,
        callback_url=tenant.callback_url,
        created_at=tenant.created_at,
        updated_at=tenant.updated_at,
        is_active=tenant.is_active,
    )


@router.get("/{tenant_id}", response_model=TenantResponse)
def get_tenant_endpoint(
    tenant: Annotated[Tenant, Depends(get_tenant)],
) -> TenantResponse:
    """Get tenant by ID."""
    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        api_base_url=tenant.api_base_url,
        default_chat_id=tenant.default_chat_id,
        default_topic_id=tenant.default_topic_id,
        callback_url=tenant.callback_url,
        created_at=tenant.created_at,
        updated_at=tenant.updated_at,
        is_active=tenant.is_active,
    )


@router.put("/{tenant_id}", response_model=TenantResponse)
def update_tenant(
    db: DBDep,
    tenant_id: str,
    data: TenantUpdate,
) -> TenantResponse:
    """Update tenant."""
    tenant = db.update_tenant(tenant_id, data)
    if not tenant:
        raise HTTPException(
            status_code=404,
            detail={
                "code": ErrorCode.TENANT_NOT_FOUND,
                "message": f"Tenant {tenant_id} not found",
            }
        )
    return TenantResponse(
        id=tenant.id,
        name=tenant.name,
        api_base_url=tenant.api_base_url,
        default_chat_id=tenant.default_chat_id,
        default_topic_id=tenant.default_topic_id,
        callback_url=tenant.callback_url,
        created_at=tenant.created_at,
        updated_at=tenant.updated_at,
        is_active=tenant.is_active,
    )


@router.delete("/{tenant_id}", status_code=204)
def delete_tenant(
    db: DBDep,
    tenant_id: str,
) -> None:
    """Delete tenant (soft delete)."""
    success = db.delete_tenant(tenant_id)
    if not success:
        raise HTTPException(
            status_code=404,
            detail={
                "code": ErrorCode.TENANT_NOT_FOUND,
                "message": f"Tenant {tenant_id} not found",
            }
        )
