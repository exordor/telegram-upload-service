"""Tests for storage service."""

import pytest

from app.models import TenantCreate, TenantUpdate, UploadRequest
from app.services.storage import Storage


@pytest.fixture
def storage(tmp_path) -> Storage:
    """Create storage with temp database."""
    db_path = tmp_path / "test.db"
    return Storage(str(db_path))


class TestTenantStorage:
    """Tests for tenant storage operations."""

    def test_create_tenant(self, storage: Storage) -> None:
        """Test creating a tenant."""
        tenant = storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC-DEF",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
            callback_url="https://example.com/webhook",
        ))

        assert tenant.id is not None
        assert tenant.name == "Test Tenant"
        assert tenant.is_active is True

    def test_get_tenant(self, storage: Storage) -> None:
        """Test getting a tenant by ID."""
        created = storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        fetched = storage.get_tenant(created.id)

        assert fetched is not None
        assert fetched.id == created.id
        assert fetched.name == "Test Tenant"

    def test_get_tenant_not_found(self, storage: Storage) -> None:
        """Test getting non-existent tenant."""
        tenant = storage.get_tenant("non-existent-id")
        assert tenant is None

    def test_list_tenants(self, storage: Storage) -> None:
        """Test listing tenants."""
        storage.create_tenant(TenantCreate(
            name="Tenant 1",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        storage.create_tenant(TenantCreate(
            name="Tenant 2",
            bot_token="123456:DEF",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567891,
        ))

        tenants = storage.list_tenants()

        assert len(tenants) == 2

    def test_update_tenant(self, storage: Storage) -> None:
        """Test updating a tenant."""
        created = storage.create_tenant(TenantCreate(
            name="Original Name",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        updated = storage.update_tenant(created.id, TenantUpdate(
            name="Updated Name",
            default_chat_id=-1001234567899,
        ))

        assert updated is not None
        assert updated.name == "Updated Name"
        assert updated.default_chat_id == -1001234567899

    def test_delete_tenant(self, storage: Storage) -> None:
        """Test deleting a tenant (soft delete)."""
        created = storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        success = storage.delete_tenant(created.id)

        assert success is True

        # Verify soft delete
        deleted = storage.get_tenant(created.id)
        assert deleted is not None
        assert deleted.is_active is False

        # Should not appear in active list
        active = storage.list_tenants(active_only=True)
        assert len(active) == 0


class TestJobStorage:
    """Tests for job storage operations."""

    def test_create_job(self, storage: Storage) -> None:
        """Test creating a job."""
        tenant = storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        job = storage.create_job(tenant.id, UploadRequest(
            tenant_id=tenant.id,
            file_url="https://example.com/video.mp4",
            caption="Test Video",
        ))

        assert job.id is not None
        assert job.tenant_id == tenant.id
        assert job.status == "pending"
        assert job.file_url == "https://example.com/video.mp4"

    def test_get_job(self, storage: Storage) -> None:
        """Test getting a job by ID."""
        tenant = storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        created = storage.create_job(tenant.id, UploadRequest(
            tenant_id=tenant.id,
            file_url="https://example.com/video.mp4",
        ))

        fetched = storage.get_job(created.id)

        assert fetched is not None
        assert fetched.id == created.id

    def test_update_job_status(self, storage: Storage) -> None:
        """Test updating job status."""
        tenant = storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        job = storage.create_job(tenant.id, UploadRequest(
            tenant_id=tenant.id,
            file_url="https://example.com/video.mp4",
        ))

        updated = storage.update_job_status(
            job.id,
            "completed",
            result={
                "message_id": 12345,
                "chat_id": -1001234567890,
                "message_link": "https://t.me/c/1234567890/12345",
                "public_link": None,
            },
        )

        assert updated is not None
        assert updated.status == "completed"
        assert updated.result is not None
        assert updated.result.message_id == 12345

    def test_list_jobs(self, storage: Storage) -> None:
        """Test listing jobs with filters."""
        tenant = storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        storage.create_job(tenant.id, UploadRequest(
            tenant_id=tenant.id,
            file_url="https://example.com/video1.mp4",
        ))

        storage.create_job(tenant.id, UploadRequest(
            tenant_id=tenant.id,
            file_url="https://example.com/video2.mp4",
        ))

        jobs, total = storage.list_jobs()

        assert total == 2
        assert len(jobs) == 2

    def test_list_jobs_pagination(self, storage: Storage) -> None:
        """Test listing jobs with pagination."""
        tenant = storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        # Create 5 jobs
        for i in range(5):
            storage.create_job(tenant.id, UploadRequest(
                tenant_id=tenant.id,
                file_url=f"https://example.com/video{i}.mp4",
            ))

        # Get first page
        jobs, total = storage.list_jobs(page=1, page_size=2)

        assert total == 5
        assert len(jobs) == 2

        # Get second page
        jobs2, _ = storage.list_jobs(page=2, page_size=2)

        assert len(jobs2) == 2

    def test_increment_retry(self, storage: Storage) -> None:
        """Test incrementing retry count."""
        tenant = storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        job = storage.create_job(tenant.id, UploadRequest(
            tenant_id=tenant.id,
            file_url="https://example.com/video.mp4",
        ))

        assert job.retry_count == 0

        updated = storage.increment_retry(job.id)

        assert updated is not None
        assert updated.retry_count == 1
