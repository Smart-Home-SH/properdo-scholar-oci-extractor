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

## 🚀 Production Deployment (AlmaLinux 9.8 VPS)

Production runs via `docker-compose.prod.yml` with Caddy (auto HTTPS), private FastAPI + arq worker, PostgreSQL, Redis, and SeaweedFS (S3 auth enabled). Only ports `80` and `443` are exposed.

### Step 1: VPS Baseline & Security (AlmaLinux 9.8)

Run as `root` on a fresh AlmaLinux 9.8 server:

```bash
# 1. Create non-root deploy user with sudo (wheel)
useradd -m -G wheel deploy
passwd deploy
mkdir -p /home/deploy/.ssh
cp /root/.ssh/authorized_keys /home/deploy/.ssh/
chown -R deploy:deploy /home/deploy/.ssh
chmod 700 /home/deploy/.ssh && chmod 600 /home/deploy/.ssh/authorized_keys

# 2. Disable root and password SSH login
cat <<'EOF' > /etc/ssh/sshd_config.d/99-hardening.conf
PermitRootLogin no
PasswordAuthentication no
EOF
sshd -t && systemctl reload sshd

# 3. Enable firewalld (HTTP/HTTPS + SSH only)
systemctl enable --now firewalld
firewall-cmd --permanent --add-service=http
firewall-cmd --permanent --add-service=https
firewall-cmd --reload

# 4. Enable automatic security updates
dnf install -y dnf-automatic
sed -i 's/^upgrade_type =.*/upgrade_type = security/; s/^apply_updates =.*/apply_updates = yes/' /etc/dnf/automatic.conf
systemctl enable --now dnf-automatic.timer

# 5. Optional 4GB swap (recommended if RAM <= 4GB for PDF/image processing)
dd if=/dev/zero of=/swapfile bs=1M count=4096 status=progress
chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile swap swap defaults 0 0' >> /etc/fstab
```

Reconnect over SSH as `deploy` before continuing.

### Step 2: Install Docker Engine & Compose Plugin

```bash
sudo dnf remove -y podman buildah
sudo dnf install -y dnf-plugins-core
sudo dnf config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo
sudo dnf install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
```

Log out and back in so the `docker` group applies, then verify:

```bash
docker compose version
```

### Step 3: DNS & Repository Checkout

1. Point an `A` DNS record for your domain (e.g. `api.example.com`) to the VPS public IPv4 address.
2. Clone the repository on the VPS:

```bash
git clone <repo-url> scholar-oci-extractor
cd scholar-oci-extractor
```

### Step 4: Configure Production Secrets

Create `.env` and `seaweedfs/s3.json` (both are gitignored; SELinux `:ro,Z` bind labels are already configured in `docker-compose.prod.yml`):

```bash
cp .env.example .env
cp seaweedfs/s3.json.example seaweedfs/s3.json
chmod 600 .env seaweedfs/s3.json
```

Generate strong secrets (`openssl rand -hex 32`) and update `.env`:

```env
ENVIRONMENT=production
DEBUG=false
SWAGGER_ENABLE=false
CORS_ALLOWED_ORIGINS=https://app.example.com

APP_DOMAIN=api.example.com
UVICORN_WORKERS=2

DB_USER=postgres
DB_PASS=<strong-db-password>
DB_NAME=admission

STORAGE_PROVIDER=s3
S3_BUCKET_NAME=admissions-dossiers
S3_ACCESS_KEY=<strong-s3-access-key>
S3_SECRET_KEY=<strong-s3-secret-key>
S3_PUBLIC_URL=

AI_PROVIDER=litellm
AI_API_KEY=<your-ai-api-key>
AI_MODEL_NAME=gemini/gemini-2.5-flash

JWT_KEY=<openssl-rand-hex-32-secret>
AUTH_API_KEY=<openssl-rand-hex-32-api-key>
```

Keep `S3_PUBLIC_URL=` empty so document downloads stream privately through FastAPI (`require_staff_only` JWT) instead of redirecting to SeaweedFS.

Update `seaweedfs/s3.json` so `accessKey` and `secretKey` match `S3_ACCESS_KEY` and `S3_SECRET_KEY` in `.env`.

### Step 5: Build, Migrate & Start

```bash
docker compose -f docker-compose.prod.yml build
docker compose -f docker-compose.prod.yml run --rm api alembic upgrade head
docker compose -f docker-compose.prod.yml up -d
```

### Step 6: Verify Deployment

```bash
docker compose -f docker-compose.prod.yml ps
curl -fsS https://api.example.com/healthz
# Expected: {"status":"ok"}

# Verify Swagger docs are disabled in production (should return 404)
curl -o /dev/null -w "%{http_code}\n" https://api.example.com/docs

# Verify token endpoint rejects unauthenticated requests (should return 401)
curl -o /dev/null -w "%{http_code}\n" -X POST https://api.example.com/api/v1/auth/token

# Issue a staff JWT using X-API-Key
curl -fsS -X POST https://api.example.com/api/v1/auth/token \
  -H "X-API-Key: <AUTH_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{"role":"staff"}'
```

### Step 7: Updating & Backups

- **Deploy updates**:
  ```bash
  git pull
  docker compose -f docker-compose.prod.yml build
  docker compose -f docker-compose.prod.yml run --rm api alembic upgrade head
  docker compose -f docker-compose.prod.yml up -d
  ```
- **Daily PostgreSQL backup (cron)**:
  ```bash
  mkdir -p ~/backups
  docker compose -f docker-compose.prod.yml exec -T postgres \
    pg_dump -U postgres admission | gzip > ~/backups/db_$(date +%F).sql.gz
  ```
  Sync `~/backups` and the `seaweedfs_data` Docker volume off-VPS (e.g. via `restic` or `rclone`).
- **AlmaLinux `firewalld` note**: If you ever run a full `sudo systemctl restart firewalld`, follow with `sudo systemctl restart docker` so Docker recreates its NAT chains.

---

## 📂 Project Structure

```
scholar-oci-extractor/
├── src/
│   ├── api/                  # FastAPI routers, dependencies, and security
│   │   ├── app.py
│   │   ├── dependencies.py
│   │   ├── security.py
│   │   └── routers/          # API endpoints (dossiers, crm_sync, auth)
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
├── Caddyfile                 # Production HTTPS reverse proxy config
├── docker-compose.yml        # Development multi-container setup
├── docker-compose.prod.yml   # Production AlmaLinux 9.8 compose setup
└── seaweedfs/
    └── s3.json.example       # SeaweedFS S3 credentials template
```

---

## 🧪 Running Tests

Run unit and integration tests with `pytest`:

```bash
uv run pytest
```
