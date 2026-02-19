"""Tests for tenant API endpoints."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.storage import Storage


@pytest.fixture
def client() -> TestClient:
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def storage(tmp_path) -> Storage:
    """Create storage with temp database."""
    db_path = tmp_path / "test.db"
    return Storage(str(db_path))


class TestTenantAPI:
    """Tests for tenant endpoints."""

    def test_create_tenant(self, client: TestClient, monkeypatch) -> None:
        """Test creating a tenant."""
        # Mock storage
        from app.services import storage as storage_module

        def mock_get_storage():
            return Storage(":memory:")

        monkeypatch.setattr(storage_module, "get_storage", mock_get_storage)

        response = client.post(
            "/api/v1/tenants",
            json={
                "name": "Test Tenant",
                "bot_token": "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
                "api_base_url": "http://localhost:8081",
                "default_chat_id": -1001234567890,
            },
        )

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test Tenant"
        assert data["default_chat_id"] == -1001234567890
        assert "id" in data

    def test_list_tenants(self, client: TestClient, monkeypatch) -> None:
        """Test listing tenants."""
        from app.services import storage as storage_module

        storage = Storage(":memory:")

        def mock_get_storage():
            return storage

        monkeypatch.setattr(storage_module, "get_storage", mock_get_storage)

        # Create a tenant first
        from app.models import TenantCreate

        storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        response = client.get("/api/v1/tenants")

        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1

    def test_get_tenant(self, client: TestClient, monkeypatch) -> None:
        """Test getting a specific tenant."""
        from app.services import storage as storage_module
        from app.models import TenantCreate

        storage = Storage(":memory:")

        def mock_get_storage():
            return storage

        monkeypatch.setattr(storage_module, "get_storage", mock_get_storage)

        # Create a tenant
        tenant = storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        response = client.get(f"/api/v1/tenants/{tenant.id}")

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == tenant.id
        assert data["name"] == "Test Tenant"

    def test_get_tenant_not_found(self, client: TestClient, monkeypatch) -> None:
        """Test getting a non-existent tenant."""
        from app.services import storage as storage_module

        def mock_get_storage():
            return Storage(":memory:")

        monkeypatch.setattr(storage_module, "get_storage", mock_get_storage)

        response = client.get("/api/v1/tenants/non-existent-id")

        assert response.status_code == 404

    def test_update_tenant(self, client: TestClient, monkeypatch) -> None:
        """Test updating a tenant."""
        from app.services import storage as storage_module
        from app.models import TenantCreate

        storage = Storage(":memory:")

        def mock_get_storage():
            return storage

        monkeypatch.setattr(storage_module, "get_storage", mock_get_storage)

        # Create a tenant
        tenant = storage.create_tenant(TenantCreate(
            name="Original Name",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        response = client.put(
            f"/api/v1/tenants/{tenant.id}",
            json={"name": "Updated Name"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Updated Name"

    def test_delete_tenant(self, client: TestClient, monkeypatch) -> None:
        """Test deleting a tenant."""
        from app.services import storage as storage_module
        from app.models import TenantCreate

        storage = Storage(":memory:")

        def mock_get_storage():
            return storage

        monkeypatch.setattr(storage_module, "get_storage", mock_get_storage)

        # Create a tenant
        tenant = storage.create_tenant(TenantCreate(
            name="Test Tenant",
            bot_token="123456:ABC",
            api_base_url="http://localhost:8081",
            default_chat_id=-1001234567890,
        ))

        response = client.delete(f"/api/v1/tenants/{tenant.id}")

        assert response.status_code == 204

        # Verify tenant is soft-deleted
        deleted_tenant = storage.get_tenant(tenant.id)
        assert deleted_tenant is not None
        assert deleted_tenant.is_active is False
