"""Tests for upload API endpoints."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import TenantCreate
from app.services.storage import Storage


@pytest.fixture
def client() -> TestClient:
    """Create test client."""
    return TestClient(app)


class TestUploadAPI:
    """Tests for upload endpoints."""

    def test_upload_async_requires_tenant(self, client: TestClient, monkeypatch) -> None:
        """Test async upload requires valid tenant."""
        from app.services import storage as storage_module

        def mock_get_storage():
            return Storage(":memory:")

        monkeypatch.setattr(storage_module, "get_storage", mock_get_storage)

        response = client.post(
            "/api/v1/upload/async",
            json={
                "tenant_id": "non-existent",
                "file_url": "https://example.com/video.mp4",
            },
        )

        assert response.status_code == 404

    def test_upload_async_creates_job(self, client: TestClient, monkeypatch) -> None:
        """Test async upload creates a job."""
        from app.services import storage as storage_module

        storage = Storage(":memory:")

        def mock_get_storage():
            return storage

        monkeypatch.setattr(storage_module, "get_storage", mock_get_storage)

        # Create tenant
        tenant = storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        response = client.post(
            "/api/v1/upload/async",
            json={
                "tenant_id": tenant.id,
                "file_url": "https://example.com/video.mp4",
            },
        )

        assert response.status_code == 202
        data = response.json()
        assert "job_id" in data
        assert data["status"] == "pending"

    def test_upload_invalid_file_path(self, client: TestClient, monkeypatch) -> None:
        """Test upload with invalid file path."""
        from app.services import storage as storage_module

        storage = Storage(":memory:")

        def mock_get_storage():
            return storage

        monkeypatch.setattr(storage_module, "get_storage", mock_get_storage)

        # Create tenant
        tenant = storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        response = client.post(
            "/api/v1/upload/async",
            json={
                "tenant_id": tenant.id,
                "file_path": "/etc/passwd",  # Outside allowed directories
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"]["code"] == "PATH_NOT_ALLOWED"


class TestJobsAPI:
    """Tests for jobs endpoints."""

    def test_get_job_not_found(self, client: TestClient, monkeypatch) -> None:
        """Test getting non-existent job."""
        from app.services import storage as storage_module

        def mock_get_storage():
            return Storage(":memory:")

        monkeypatch.setattr(storage_module, "get_storage", mock_get_storage)

        response = client.get("/api/v1/jobs/non-existent-id")

        assert response.status_code == 404

    def test_list_jobs(self, client: TestClient, monkeypatch) -> None:
        """Test listing jobs."""
        from app.services import storage as storage_module
        from app.models import UploadRequest

        storage = Storage(":memory:")

        def mock_get_storage():
            return storage

        monkeypatch.setattr(storage_module, "get_storage", mock_get_storage)

        # Create tenant and job
        tenant = storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        storage.create_job(tenant.id, UploadRequest(
            tenant_id=tenant.id,
            file_url="https://example.com/video.mp4",
        ))

        response = client.get("/api/v1/jobs")

        assert response.status_code == 200
        data = response.json()
        assert "jobs" in data
        assert "total" in data
        assert data["total"] >= 1

    def test_list_jobs_filter_by_tenant(self, client: TestClient, monkeypatch) -> None:
        """Test filtering jobs by tenant."""
        from app.services import storage as storage_module
        from app.models import UploadRequest

        storage = Storage(":memory:")

        def mock_get_storage():
            return storage

        monkeypatch.setattr(storage_module, "get_storage", mock_get_storage)

        # Create two tenants
        tenant1 = storage.create_tenant(TenantCreate(
            name="Tenant 1",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        tenant2 = storage.create_tenant(TenantCreate(
            name="Tenant 2",
            bot_token="123456:DEF",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567891,
        ))

        # Create jobs for each tenant
        storage.create_job(tenant1.id, UploadRequest(
            tenant_id=tenant1.id,
            file_url="https://example.com/video1.mp4",
        ))

        storage.create_job(tenant2.id, UploadRequest(
            tenant_id=tenant2.id,
            file_url="https://example.com/video2.mp4",
        ))

        # Filter by tenant1
        response = client.get(f"/api/v1/jobs?tenant_id={tenant1.id}")

        assert response.status_code == 200
        data = response.json()
        assert all(job["tenant_id"] == tenant1.id for job in data["jobs"])
