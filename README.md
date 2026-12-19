# ESOF401 Software Deployment - Final Project

**Task API** - a small REST service deployed with Docker, tested and packaged by
GitHub Actions, monitored with Prometheus and Grafana, with its logs collected by
Promtail into Loki.

| | |
|---|---|
| **Student** | Shahd Moftah |
| **Student ID** | 20232022118 |
| **Course** | ESOF401 Software Deployment |
| **Project** | Final project - "From Code to Production" |

Architecture diagram: [docs/architecture.png](docs/architecture.png)

---

## 1. What the project does

The Task API is a small task list service. It keeps tasks in memory and offers four
REST endpoints plus a health endpoint. The application itself is intentionally simple:
the goal of this project is the deployment and monitoring around it, not the business
logic.

Every request is logged to standard output as one JSON object and counted as a Prometheus
metric, so the same running service can be observed in three ways:

* **Logs** - printed by the application as structured JSON lines (INFO, WARNING, ERROR), collected by Promtail, stored in Loki, searched and filtered by level in Grafana.
* **Metrics** - exposed on `/metrics`, scraped by Prometheus, drawn in Grafana.
* **Health** - `/health` is used by Docker's health check and by the CI pipeline.

## 2. Endpoints

| Method | Path | Description | Example answer |
|---|---|---|---|
| `GET` | `/health` | Health check + service metadata | `{"status":"ok","service":"esof401-task-api",...}` |
| `GET` | `/tasks` | List all tasks | `{"count":2,"tasks":[...]}` |
| `POST` | `/tasks` | Create a task, body `{"title":"..."}` | `201` with the created task |
| `GET` | `/tasks/<id>` | Get one task | `200` or `404` |
| `DELETE` | `/tasks/<id>` | Delete one task | `200` or `404` |

`GET /metrics` also exists, but it is an infrastructure endpoint for Prometheus,
not part of the API.

## 3. Project structure

```
esof401-final/
â”œâ”€â”€ app.py                      # the Flask application
â”œâ”€â”€ load_test.py                # small traffic generator (standard library only)
â”œâ”€â”€ requirements.txt            # Python dependencies
â”œâ”€â”€ pytest.ini                  # test configuration
â”œâ”€â”€ Dockerfile                  # image definition for the app
â”œâ”€â”€ docker-compose.yml          # app, Prometheus, Grafana, Loki, Promtail
â”œâ”€â”€ tests/
â”‚   â””â”€â”€ test_app.py             # 10 automated tests (pytest)
â”œâ”€â”€ .github/
â”‚   â””â”€â”€ workflows/
â”‚       â””â”€â”€ ci.yml              # CI: 1 build -> 2 test -> 3 package
â”œâ”€â”€ docs/
â”‚   â””â”€â”€ architecture.png        # architecture diagram
â””â”€â”€ monitoring/
    â”œâ”€â”€ prometheus/prometheus.yml
    â”œâ”€â”€ prometheus/alert-rules.yml
    â”œâ”€â”€ grafana/provisioning/datasources/datasources.yml
    â”œâ”€â”€ grafana/provisioning/dashboards/dashboards.yml
    â”œâ”€â”€ grafana/dashboards/task-api-dashboard.json
    â”œâ”€â”€ loki/loki-config.yml
    â””â”€â”€ promtail/promtail-config.yml
```

## 4. How to run it

Requirements: Docker Desktop with at least 8 GB of RAM on the machine (16 GB if you
add a heavy logging stack such as ELK). Nothing else needs to be installed.

```bash
# 1. build and start everything
docker compose up -d --build

# 2. check the containers
docker compose ps
```

Then open:

| Service | URL | Login |
|---|---|---|
| Task API | http://localhost:5000/health | - |
| Prometheus | http://localhost:9090 | - |
| Prometheus alerts | http://localhost:9090/alerts | - |
| Grafana | http://localhost:3000 | `admin` / `admin` |
| Loki (API only) | http://localhost:3100/ready | - |

The Grafana dashboard **"ESOF401 Task API - request count, response time and logs"**
is provisioned automatically in the `ESOF401` folder, together with the Prometheus and
Loki data sources. No manual setup is needed. Its main panels are **Request count
(total)**, **Response time p95 (ms)**, **Request rate (per second)**, **Errors per
second**, two time series per endpoint and a logs panel.

Generate some traffic so the graphs show data:

```bash
python load_test.py 300
```

Stop everything:

```bash
docker compose down
```

## 5. Tests

```bash
python -m pytest -q
```

or, without installing anything on the host, inside the running container:

```bash
docker compose exec app python -m pytest -q
```

The same tests run automatically in GitHub Actions on every push.

## 6. Tools used (three phases plus one bonus)

| Phase | Tool | What it does in this project |
|---|---|---|
| Packaging | **Docker** (Dockerfile + Docker Compose) | Packages the app in an image and starts the whole stack with one command |
| Deployment | **GitHub Actions** | Pipeline with three stages: build, test, package (image build and smoke test) |
| Monitoring | **Prometheus + Grafana** (one tool) | Scrapes `/metrics` every 5 s, evaluates alert rules, draws request count and response time |
| Logging (bonus) | **Loki + Promtail** | Collects the container logs and makes them searchable in Grafana |

## 7. Notes and limits

* Tasks are stored in memory, so they disappear when the container restarts. This is
  deliberate: the project is about deployment, not persistence.
* Gunicorn runs with **one worker** so the Prometheus counters stay consistent (they
  live in the process memory).
* No passwords, tokens or keys are committed. The Grafana admin password `admin` is a
  local demo value set in `docker-compose.yml`; in a real deployment it would come from
  a secret or an environment file.
* Pushing the image to a registry (GHCR) is prepared as a commented optional step at the
  end of the `package` job in `.github/workflows/ci.yml`.
