"""Pytest configuration and fixtures for Telegram Upload Service tests."""

import asyncio
from collections.abc import Generator
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_settings() -> MagicMock:
    """Mock settings for testing."""
    settings = MagicMock()
    settings.APP_NAME = "telegram-upload-service-test"
    settings.DEBUG = True
    settings.ALLOWED_FILE_DIRS = ["/tmp/test-uploads"]
    settings.DATABASE_URL = "sqlite:///data/test.db"
    settings.REDIS_URL = "redis://localhost:6379/1"
    settings.CELERY_BROKER_URL = "redis://localhost:6379/1"
    settings.CELERY_RESULT_BACKEND = "db+sqlite:///data/test_celery.db"
    settings.TELEGRAM_API_URL = "http://localhost:8081"
    settings.MAX_RETRIES = 3
    settings.RETRY_DELAY = 60
    settings.RETRY_BACKOFF = 2.0
    return settings


@pytest.fixture
def mock_telegram_client() -> AsyncMock:
    """Mock Telegram client for testing."""
    client = AsyncMock()
    client.send_video = AsyncMock(return_value={
        "message_id": 12345,
        "chat": {"id": -1001234567890, "username": "testchannel"},
    })
    client.send_document = AsyncMock(return_value={
        "message_id": 12346,
        "chat": {"id": -1001234567890, "username": "testchannel"},
    })
    client.send_photo = AsyncMock(return_value={
        "message_id": 12347,
        "chat": {"id": -1001234567890, "username": "testchannel"},
    })
    client.get_chat = AsyncMock(return_value={
        "id": -1001234567890,
        "username": "testchannel",
    })
    return client


@pytest.fixture
def sample_tenant_data() -> dict[str, Any]:
    """Sample tenant data for testing."""
    return {
        "name": "Test Tenant",
        "bot_token": "123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
        "api_base_url": "http://localhost:8081",
        "default_chat_id": -1001234567890,
        "default_topic_id": None,
        "callback_url": "https://example.com/webhook",
        "callback_headers": {"Authorization": "Bearer test-token"},
    }


@pytest.fixture
def sample_upload_request() -> dict[str, Any]:
    """Sample upload request data for testing."""
    return {
        "tenant_id": "test-tenant-id",
        "file_url": "https://example.com/video.mp4",
        "caption": "Test Video",
        "parse_mode": "HTML",
    }


@pytest.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    """Create an async HTTP client for testing the API."""
    from app.main import app

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        yield client
