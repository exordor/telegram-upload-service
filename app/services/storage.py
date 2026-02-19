"""SQLite storage service for Telegram Upload Service."""

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import sqlite_utils
from sqlite_utils import Database

from app.config import get_settings
from app.models import Tenant, TenantCreate, TenantUpdate, UploadJob, UploadRequest


class Storage:
    """SQLite-based storage for tenants and jobs."""

    def __init__(self, db_path: str | None = None):
        """Initialize storage with database path."""
        settings = get_settings()
        self.db_path = db_path or settings.DATABASE_URL.replace("sqlite:///", "")
        self._ensure_tables()

    @property
    def db(self) -> Database:
        """Get database instance."""
        return Database(self.db_path)

    def _ensure_tables(self) -> None:
        """Ensure required tables exist."""
        # Ensure data directory exists
        db_file = Path(self.db_path)
        db_file.parent.mkdir(parents=True, exist_ok=True)

        db = self.db

        # Tenants table
        if "tenants" not in db.table_names():
            db.create_table(
                "tenants",
                {
                    "id": str,
                    "name": str,
                    "bot_token": str,
                    "api_base_url": str,
                    "default_chat_id": int,
                    "default_topic_id": int,
                    "callback_url": str,
                    "callback_headers": str,  # JSON
                    "created_at": str,
                    "updated_at": str,
                    "is_active": int,
                },
                pk="id",
            )

        # Jobs table
        if "jobs" not in db.table_names():
            db.create_table(
                "jobs",
                {
                    "id": str,
                    "tenant_id": str,
                    "status": str,
                    "file_url": str,
                    "file_path": str,
                    "chat_id": int,
                    "topic_id": int,
                    "caption": str,
                    "parse_mode": str,
                    "result": str,  # JSON
                    "error": str,  # JSON
                    "retry_count": int,
                    "created_at": str,
                    "started_at": str,
                    "completed_at": str,
                },
                pk="id",
            )
            db["jobs"].create_index(["tenant_id"])
            db["jobs"].create_index(["status"])

    # Tenant operations
    def create_tenant(self, data: TenantCreate) -> Tenant:
        """Create a new tenant."""
        now = datetime.utcnow()
        tenant_id = str(uuid.uuid4())

        tenant_data = {
            "id": tenant_id,
            "name": data.name,
            "bot_token": data.bot_token,
            "api_base_url": data.api_base_url,
            "default_chat_id": data.default_chat_id,
            "default_topic_id": data.default_topic_id,
            "callback_url": data.callback_url,
            "callback_headers": json.dumps(data.callback_headers) if data.callback_headers else None,
            "created_at": now.isoformat(),
            "updated_at": now.isoformat(),
            "is_active": 1,
        }

        self.db["tenants"].insert(tenant_data)
        return self.get_tenant(tenant_id)

    def get_tenant(self, tenant_id: str) -> Tenant | None:
        """Get tenant by ID."""
        row = self.db["tenants"].get(tenant_id)
        if not row:
            return None
        return self._row_to_tenant(row)

    def list_tenants(self, active_only: bool = True) -> list[Tenant]:
        """List all tenants."""
        query = self.db["tenants"]
        if active_only:
            rows = query.rows_where("is_active = 1")
        else:
            rows = query.rows
        return [self._row_to_tenant(row) for row in rows]

    def update_tenant(self, tenant_id: str, data: TenantUpdate) -> Tenant | None:
        """Update tenant."""
        existing = self.get_tenant(tenant_id)
        if not existing:
            return None

        update_data = {"updated_at": datetime.utcnow().isoformat()}

        if data.name is not None:
            update_data["name"] = data.name
        if data.bot_token is not None:
            update_data["bot_token"] = data.bot_token
        if data.api_base_url is not None:
            update_data["api_base_url"] = data.api_base_url
        if data.default_chat_id is not None:
            update_data["default_chat_id"] = data.default_chat_id
        if data.default_topic_id is not None:
            update_data["default_topic_id"] = data.default_topic_id
        if data.callback_url is not None:
            update_data["callback_url"] = data.callback_url
        if data.callback_headers is not None:
            update_data["callback_headers"] = json.dumps(data.callback_headers)
        if data.is_active is not None:
            update_data["is_active"] = 1 if data.is_active else 0

        self.db["tenants"].update(tenant_id, update_data)
        return self.get_tenant(tenant_id)

    def delete_tenant(self, tenant_id: str) -> bool:
        """Delete tenant (soft delete)."""
        existing = self.get_tenant(tenant_id)
        if not existing:
            return False

        self.db["tenants"].update(tenant_id, {
            "is_active": 0,
            "updated_at": datetime.utcnow().isoformat()
        })
        return True

    def _row_to_tenant(self, row: dict[str, Any]) -> Tenant:
        """Convert database row to Tenant model."""
        return Tenant(
            id=row["id"],
            name=row["name"],
            bot_token=row["bot_token"],
            api_base_url=row["api_base_url"],
            default_chat_id=row["default_chat_id"],
            default_topic_id=row.get("default_topic_id"),
            callback_url=row.get("callback_url"),
            callback_headers=json.loads(row["callback_headers"]) if row.get("callback_headers") else None,
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            is_active=bool(row["is_active"]),
        )

    # Job operations
    def create_job(self, tenant_id: str, request: UploadRequest) -> UploadJob:
        """Create a new upload job."""
        now = datetime.utcnow()
        job_id = str(uuid.uuid4())

        job_data = {
            "id": job_id,
            "tenant_id": tenant_id,
            "status": "pending",
            "file_url": request.file_url,
            "file_path": request.file_path,
            "chat_id": request.chat_id,
            "topic_id": request.topic_id,
            "caption": request.caption,
            "parse_mode": request.parse_mode,
            "result": None,
            "error": None,
            "retry_count": 0,
            "created_at": now.isoformat(),
            "started_at": None,
            "completed_at": None,
        }

        self.db["jobs"].insert(job_data)
        return self.get_job(job_id)

    def get_job(self, job_id: str) -> UploadJob | None:
        """Get job by ID."""
        row = self.db["jobs"].get(job_id)
        if not row:
            return None
        return self._row_to_job(row)

    def list_jobs(
        self,
        tenant_id: str | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[UploadJob], int]:
        """List jobs with optional filters."""
        conditions = []
        params = {}

        if tenant_id:
            conditions.append("tenant_id = :tenant_id")
            params["tenant_id"] = tenant_id
        if status:
            conditions.append("status = :status")
            params["status"] = status

        where_clause = " AND ".join(conditions) if conditions else None

        # Get total count
        count_query = "SELECT COUNT(*) as count FROM jobs"
        if where_clause:
            count_query += f" WHERE {where_clause}"
        total = list(self.db.query(count_query, params))[0]["count"]

        # Get paginated results
        offset = (page - 1) * page_size
        rows = self.db["jobs"].rows_where(
            where_clause,
            params if params else None,
            order_by="created_at DESC",
            limit=page_size,
            offset=offset,
        )

        jobs = [self._row_to_job(row) for row in rows]
        return jobs, total

    def update_job_status(
        self,
        job_id: str,
        status: str,
        result: dict | None = None,
        error: dict | None = None,
    ) -> UploadJob | None:
        """Update job status and result/error."""
        update_data = {"status": status}

        if status == "processing":
            update_data["started_at"] = datetime.utcnow().isoformat()
        elif status in ("completed", "failed"):
            update_data["completed_at"] = datetime.utcnow().isoformat()

        if result is not None:
            update_data["result"] = json.dumps(result)
        if error is not None:
            update_data["error"] = json.dumps(error)

        self.db["jobs"].update(job_id, update_data)
        return self.get_job(job_id)

    def increment_retry(self, job_id: str) -> UploadJob | None:
        """Increment retry count for a job."""
        job = self.get_job(job_id)
        if not job:
            return None

        self.db["jobs"].update(job_id, {
            "retry_count": job.retry_count + 1
        })
        return self.get_job(job_id)

    def _row_to_job(self, row: dict[str, Any]) -> UploadJob:
        """Convert database row to UploadJob model."""
        from app.models import ErrorInfo, UploadResult

        result = None
        if row.get("result"):
            result = UploadResult(**json.loads(row["result"]))

        error = None
        if row.get("error"):
            error = ErrorInfo(**json.loads(row["error"]))

        return UploadJob(
            id=row["id"],
            tenant_id=row["tenant_id"],
            status=row["status"],
            file_url=row.get("file_url"),
            file_path=row.get("file_path"),
            chat_id=row.get("chat_id"),
            topic_id=row.get("topic_id"),
            caption=row.get("caption"),
            parse_mode=row.get("parse_mode"),
            result=result,
            error=error,
            retry_count=row.get("retry_count", 0),
            created_at=datetime.fromisoformat(row["created_at"]),
            started_at=datetime.fromisoformat(row["started_at"]) if row.get("started_at") else None,
            completed_at=datetime.fromisoformat(row["completed_at"]) if row.get("completed_at") else None,
        )


# Global storage instance
_storage: Storage | None = None


def get_storage() -> Storage:
    """Get the global storage instance."""
    global _storage
    if _storage is None:
        _storage = Storage()
    return _storage
