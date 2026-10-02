# Scholar OCI Extractor

Admissions Document Extraction and Processing Service for extracting structured data from student application documents (CCCD, Birth Certificates, High School Diplomas, Transcripts) using AI.

---

## 🛠️ Technology Stack

- **Runtime**: Python 3.12+ (managed with [`uv`](https://github.com/astral-sh/uv))
- **API Framework**: [FastAPI](https://fastapi.tiangolo.com/) & Uvicorn
- **Database**: PostgreSQL with [SQLAlchemy 2.0 (AsyncIO)](https://www.sqlalchemy.org/) & [Alembic](https://alembic.sqlalchemy.org/) migrations
- **Queue / Background Worker**: Redis & [`arq`](https://github.com/samuelcolvin/arq)
- **AI Extraction**: LiteLLM / Google Gemini / Ollama / Stub provider
- **Storage**: Local filesystem or AWS S3 (via `aioboto3`)
- **Containerization**: Docker & Docker Compose

---

## 🚀 Quick Start

### Prerequisites

- [Python 3.12+](https://www.python.org/)
- [`uv`](https://github.com/astral-sh/uv) package manager (`brew install uv`)
- Docker Desktop (optional, for containerized setup)

### 1. Environment Configuration

Copy the example environment file and update your variables:

```bash
cp .env.example .env
```

### 2. Install Dependencies

Setup virtual environment and sync dependencies using `uv`:

```bash
uv sync
```

Activate the environment:

```bash
source .venv/bin/activate
```

### 3. Run Database Migrations

Apply Alembic migrations:

```bash
uv run alembic upgrade head
```

### 4. Start the Application

#### Option A: Local Development

Start the API server:

```bash
uv run uvicorn src.api.app:app --host 0.0.0.0 --port 5000 --reload
```

In a separate terminal, start the background worker:

```bash
uv run arq src.infrastructure.jobs.worker.WorkerSettings
```

API Documentation will be available at:
- Swagger UI: `http://localhost:5000/docs`
- ReDoc: `http://localhost:5000/redoc`

#### Option B: Docker Compose

Start all services (API, Worker, PostgreSQL, Redis):

```bash
docker-compose up --build
```

---

## 📂 Project Structure

```
scholar-oci-extractor/
├── src/
│   ├── api/                  # FastAPI routers, dependencies, and security
│   │   ├── app.py
│   │   ├── dependencies.py
│   │   ├── security.py
│   │   └── routers/          # API endpoints (dossiers, crm_sync, dev)
│   ├── application/          # Application services and use cases
│   ├── domain/               # Domain models and business logic
│   ├── infrastructure/       # DB models, S3/storage, AI clients, worker jobs
│   ├── config.py             # Pydantic settings loading from .env
│   └── main.py               # Application entry point
├── alembic/                  # Database migration scripts
├── tests/                    # Pytest test suite
├── .env.example              # Environment variables template
├── pyproject.toml            # Project dependencies and configuration
├── uv.lock                   # Lockfile for uv package manager
├── Dockerfile                # Production Dockerfile
└── docker-compose.yml        # Development multi-container setup
```

---

## 🧪 Running Tests

Run unit and integration tests with `pytest`:

```bash
uv run pytest
```
