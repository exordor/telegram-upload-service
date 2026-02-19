# Telegram Upload Service

A standalone microservice for uploading files to Telegram via Local Bot API server.

## Features

- **Multi-tenant**: Multiple bots/channels per service instance
- **Large file support**: Up to 2GB via Local Bot API server
- **Multiple input methods**: URL download, local file path, direct upload
- **Sync & Async modes**: Immediate or queued uploads via Celery
- **Album uploads**: Multi-file album support
- **Topic/Thread support**: Messages in supergroup topics
- **Rich messages**: Caption with HTML/Markdown parsing
- **Webhook callbacks**: Notifications on upload completion
- **Message links**: Returns channel/message links after upload

## Quick Start

### Prerequisites

- Python 3.11+
- Redis
- Docker (for Local Bot API server)

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd telegram-upload-service

# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -e ".[dev]"

# Copy environment file
cp .env.example .env
# Edit .env with your settings
```

### Running

```bash
# Start Redis (or use Docker)
redis-server

# Start the API server
uvicorn app.main:app --reload

# Start Celery worker (in another terminal)
celery -A app.tasks.celery_app worker --loglevel=info
```

### Docker Compose

```bash
docker-compose up -d
```

## API Endpoints

### Tenant Management

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/tenants` | List all tenants |
| POST | `/api/v1/tenants` | Create a new tenant |
| GET | `/api/v1/tenants/{tenant_id}` | Get tenant details |
| PUT | `/api/v1/tenants/{tenant_id}` | Update tenant |
| DELETE | `/api/v1/tenants/{tenant_id}` | Delete tenant |

### Upload Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/upload` | Sync upload (waits for completion) |
| POST | `/api/v1/upload/async` | Async upload (returns job_id) |
| POST | `/api/v1/upload/album` | Sync album upload |
| POST | `/api/v1/upload/album/async` | Async album upload |
| GET | `/api/v1/jobs/{job_id}` | Get upload job status |
| GET | `/api/v1/jobs` | List jobs (filter by tenant, status) |

## Configuration

See `.env.example` for all available configuration options.

## License

MIT
