# CareTrace – Deployment Guide

## Local Development (Recommended)

### Prerequisites

| Tool | Version | Purpose |
|---|---|---|
| Python | ≥ 3.11 | Backend + Frontend |
| Ollama | latest | Local AI (fallback / free) |
| FFmpeg | any | Audio decoding |
| Git | any | Version control |

### 1. Clone & Set Up

```bash
git clone https://github.com/meet272002/CareTrace.git
cd CareTrace

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Install Ollama + Model

```bash
# Install Ollama (Linux/macOS)
curl -fsSL https://ollama.com/install.sh | sh

# Pull the model used by CareTrace
ollama pull qwen2.5:3b
```

### 3. Configure Environment

```bash
cp .env.example .env
```

Edit `.env` with your settings. Key variables:

```dotenv
SECRET_KEY=your-long-random-secret-key-here
GEMINI_API_KEY=AIzaXXXXXXXXXXXXXXXXXXXXXXXXXX   # optional – falls back to Ollama
```

Generate a secure `SECRET_KEY`:
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

### 4. Create Demo Account

```bash
python backend/management.py create-demo
# Credentials: demo@caretrace.local / CareTrace2024!
```

Or create a custom account:
```bash
python backend/management.py create-patient \
  --name "Your Name" \
  --email "you@example.com"
# Will prompt for password
```

### 5. Run the Application

**Terminal 1 – Backend:**
```bash
uvicorn backend.main:app --reload --port 8000
```

**Terminal 2 – Frontend:**
```bash
streamlit run frontend/app.py --server.port 8501
```

Open [http://localhost:8501](http://localhost:8501) in your browser.

API documentation available at [http://localhost:8000/docs](http://localhost:8000/docs).

---

## Running Tests

```bash
# All tests
python -m pytest test/ -v

# Specific test file
python -m pytest test/test_auth.py -v

# With coverage
pip install pytest-cov
python -m pytest test/ --cov=backend --cov-report=term-missing
```

---

## ASR Model Setup

CareTrace uses **IndicConformer 600M** (best for Hindi/Gujarati) with **Whisper** as a fallback.

### IndicConformer (optional, recommended for Indic languages)
```bash
pip install ai4bharat-indic-conformer
```

The model is downloaded automatically on first use. Set in `.env`:
```dotenv
ASR_BACKEND=indic_conformer
```

### Whisper only
```dotenv
ASR_BACKEND=whisper
WHISPER_MODEL=large-v3-turbo
WHISPER_DEVICE=cpu
WHISPER_COMPUTE_TYPE=int8
```

For GPU acceleration:
```dotenv
WHISPER_DEVICE=cuda
WHISPER_COMPUTE_TYPE=float16
```

---

## Production Considerations

> [!WARNING]
> The following steps are **required** before exposing CareTrace to any network.

### Security Hardening

1. **Rotate SECRET_KEY**: Generate a new key and update `.env`.

2. **Change demo account password** or delete it:
   ```bash
   # Connect to the SQLite database and update/delete the demo row
   sqlite3 data/caretrace.db \
     "DELETE FROM patients WHERE email='demo@caretrace.local';"
   ```

3. **Use HTTPS**: Place behind a reverse proxy (nginx, Caddy) with TLS.

4. **Restrict CORS**: Update `allow_origins` in `backend/main.py` to your domain only.

5. **Environment variables**: Never commit `.env` to version control.

### Database

SQLite is suitable for single-node personal use. For multi-user or high-availability:
- Replace with PostgreSQL (`asyncpg`, `psycopg2`)
- Update `DATABASE_URL` in `.env`
- Use Alembic for schema migrations

### Reverse Proxy (nginx example)

```nginx
server {
    listen 443 ssl;
    server_name caretrace.yourdomain.com;

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location / {
        proxy_pass http://127.0.0.1:8501;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

### Process Management (systemd)

**Backend service** (`/etc/systemd/system/caretrace-backend.service`):
```ini
[Unit]
Description=CareTrace FastAPI Backend
After=network.target

[Service]
User=caretrace
WorkingDirectory=/opt/caretrace
EnvironmentFile=/opt/caretrace/.env
ExecStart=/opt/caretrace/.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

**Frontend service** (`/etc/systemd/system/caretrace-frontend.service`):
```ini
[Unit]
Description=CareTrace Streamlit Frontend
After=caretrace-backend.service

[Service]
User=caretrace
WorkingDirectory=/opt/caretrace
EnvironmentFile=/opt/caretrace/.env
ExecStart=/opt/caretrace/.venv/bin/streamlit run frontend/app.py \
          --server.port 8501 \
          --server.headless true \
          --server.address 127.0.0.1
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable caretrace-backend caretrace-frontend
sudo systemctl start caretrace-backend caretrace-frontend
```

---

## Docker (Optional)

A `Dockerfile` and `docker-compose.yml` are not currently included but can be
added. Key notes:

- Mount `/opt/caretrace/data/` as a volume to persist the SQLite database.
- Mount `/opt/caretrace/.env` from host secrets.
- Ollama must be reachable from the container; use `--network=host` or point
  `OLLAMA_BASE_URL` to the host IP.

---

## Environment Variable Reference

See [`.env.example`](../.env.example) for the full list with descriptions and
default values.

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | (required) | JWT signing key |
| `GEMINI_API_KEY` | `""` | Google Gemini API key (starts with `AIza`) |
| `AI_PRIMARY_PROVIDER` | `gemini` | Primary AI backend |
| `AI_FALLBACK_PROVIDER` | `ollama` | Fallback AI backend |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Ollama model for extraction/translation |
| `ASR_BACKEND` | `indic_conformer` | ASR engine |
| `DATABASE_URL` | `sqlite:///./data/caretrace.db` | Database connection string |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | JWT TTL in minutes |
