# To-Do API — Package, Deploy and Observe

**ESOF401 Software Deployment and Maintenance — Final Assignment**
| Student | ID | GitHub |
|---|---|---|
| Faisal Farhan Ahmed Ghaleb | 20222022686 | @FaisalGhaleb2002 |
| Abdulrahman Alodaini | 20232022002 | @Ekon-ku |

Department: Software Engineering, Faculty of Engineering

A small To-Do REST API (Python / Flask) that is packaged with Docker, built, tested and
packaged by a GitHub Actions pipeline, and observed with Prometheus + Grafana (metrics)
and Grafana Loki (logs).

| Phase | Tool | Config file |
|---|---|---|
| Packaging | Docker + Docker Compose | `Dockerfile`, `docker-compose.yml` |
| Deployment (CI/CD) | GitHub Actions | `.github/workflows/ci-cd.yml` |
| Monitoring | Prometheus + Grafana | `monitoring/prometheus/*.yml`, `monitoring/grafana/**` |
| Logging (bonus) | Grafana Loki + Grafana Alloy | `logging/loki/loki-config.yml`, `logging/alloy/config.alloy` |

## Architecture

```
 developer ──git push──► GitHub ──► GitHub Actions: build → test → package ──► ghcr.io image
                                                                         
 ┌──────────────────────────── docker compose ─────────────────────────────┐
 │                                                                          │
 │  traffic ──► todo-api :8000 ──/metrics◄── scrape every 5s ── Prometheus :9090
 │                 │                                                 │      │
 │                 └─ JSON logs ─► app.log (shared volume)            │      │
 │                                      │                            ▼      │
 │                                      ▼                         Grafana :3000
 │                                Grafana Alloy ──push──► Loki :3100 ─┘      │
 └──────────────────────────────────────────────────────────────────────────┘
```

## API

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Application status (also shows the students' names and IDs) |
| GET | `/metrics` | Prometheus metrics |
| GET | `/todos` | List all to-dos |
| POST | `/todos` | Create a to-do — body `{"title": "..."}` |
| GET / PUT / DELETE | `/todos/<id>` | Read / update (`{"title": "...", "done": true}`) / delete one to-do |
| GET | `/simulate-error` | Always returns 500 — used to demo error logs and the alert |

Logs are written as one JSON object per line with `info`, `warning` (4xx) and `error` (5xx) levels.

## How to run

### Option A — GitHub Codespaces (no installation needed, recommended for weak laptops)

1. On the GitHub page of this repository click **Code → Codespaces → Create codespace on main**.
2. Wait until the terminal opens (the dev container installs Docker and Python automatically).
3. Start everything:
   ```bash
   docker compose up -d --build
   docker compose ps          # all 5 containers should be "running"
   ```
4. Open the **PORTS** tab and click the globe icon next to:
   - **3000** → Grafana (user `admin`, password `admin`, or the values in your `.env`)
   - **9090** → Prometheus
   - **8000** → the API (try `/health`)
5. Generate traffic (normal requests + some errors):
   ```bash
   python scripts/generate_traffic.py --seconds 180
   ```
6. In Grafana open **Dashboards → ESOF401 → To-Do API - Faisal Ghaleb (20222022686) & Abdulrahman Alodaini (20232022002)**.

### Option B — any computer with Docker

```bash
git clone https://github.com/<your-user>/esof401-todo-app.git
cd esof401-todo-app
cp .env.example .env            # optional: set your own Grafana password
docker compose up -d --build
python3 scripts/generate_traffic.py
```

### Run the tests without Docker

```bash
pip install -r requirements-dev.txt
pytest -v
```

### Stop everything

```bash
docker compose down        # add -v to also delete stored metrics and logs
```

## Useful queries

**Prometheus** (http://localhost:9090)
- `sum by (endpoint) (rate(http_requests_total[1m]))` — requests per second
- `histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[1m])))` — p95 latency
- **Alerts** tab → `HighErrorRate`, `TodoApiDown`

**Loki** (Grafana → Explore → Loki)
- `{service="todo-api"}` — all logs
- `{service="todo-api", level="error"}` — filter by level
- `{service="todo-api"} |= "simulate-error"` — text search
- `{service="todo-api"} | json | status >= 400` — filter on a JSON field

## CI/CD pipeline

`.github/workflows/ci-cd.yml` runs on every push to `main`:

1. **Build** – install dependencies and compile the code
2. **Test** – run `pytest` and upload the test report
3. **Package** – build the Docker image, push it to `ghcr.io/<user>/esof401-todo-app`
   (tags `latest` and `sha-<commit>`), then start it and call `/health` as a smoke test

No secrets are stored in the repository: the registry login uses the automatic
`GITHUB_TOKEN`, and the Grafana password comes from the `.env` file (ignored by git).

## Project structure

```
app/                     Flask application (main.py, logging_config.py)
tests/                   pytest tests
scripts/                 traffic generator
Dockerfile               image for the application
docker-compose.yml       starts app + Prometheus + Grafana + Loki + Alloy
.github/workflows/       GitHub Actions pipeline
monitoring/prometheus/   scrape config + alert rules
monitoring/grafana/      data sources, dashboard provisioning, dashboard JSON
logging/loki/            Loki server config
logging/alloy/           Alloy log-shipping pipeline
.devcontainer/           GitHub Codespaces setup
```
