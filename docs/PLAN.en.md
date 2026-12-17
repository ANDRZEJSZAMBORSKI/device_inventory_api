# Curriculum: Device Inventory API

**EN** · [RU](PLAN.md) · [PL](PLAN.pl.md)

**Version:** 2026-12-17  
**Case repository:** https://github.com/ANDRZEJSZAMBORSKI/device_inventory_api  
**Prerequisite lab:** https://github.com/ANDRZEJSZAMBORSKI/hp-qa-junior-prep (`device_lab`)

---

## 0. Repository status (portfolio, 2026-12-17)

| Module | Status |
|--------|--------|
| D0, D1, D1.2, D1.3, T1 | implemented |
| D2 (`inventory` + `core`) | implemented, migrations **0001–0006** |
| T2.1 | implemented (398 OK slice, dual-engine skips) |
| S1 | implemented (`docs/SQL.*`) |
| **T2.2** | **implemented** (manual factories and factory_boy, dual-runner, PG concurrency) |
| D3–D6 | planned |

**Block A closed.** Next: **D3** (DRF).

| Runner | PostgreSQL | SQLite |
|--------|------------|--------|
| `pytest tests/` | 2506 passed, 44 skipped | 2482 passed, 68 skipped |
| `manage.py test` | 1294 OK, 40 skipped | 1270 OK, 64 skipped |

Commits: `0ba475a`, `1bd36d1`, `18ee7c0`.

---

## 1. Program objectives

Develop a complete Django web service lifecycle:

- HTTP API and routing design;
- schema design and migrations;
- PostgreSQL administration and SQL ↔ ORM mapping;
- DRF REST with authentication and authorization;
- layered testing (in-process and black-box HTTP);
- delivery via Docker Compose and GitHub Actions.

Domain: **device inventory** (online/offline, heartbeat, DFU), traceable to the `device_lab` mock specification.

---

## 2. Learning outcomes

| ID | Outcome |
|----|---------|
| LO-1 | Explain MTV, Django request lifecycle, middleware |
| LO-2 | Design modular urlconf with `include` and named routes |
| LO-3 | Implement views and JSON responses; justify DRF adoption |
| LO-4 | Design models, migrations, ORM and SQL equivalents |
| LO-5 | Test views with `Client`; test APIs with `APITestCase` |
| LO-6 | Deliver REST CRUD, auth, filters, error contracts |
| LO-7 | Automate device state flows (heartbeat, DFU) |
| LO-8 | Integrate httpx + Pydantic + Allure against deployed service |
| LO-9 | Build images, Compose stacks, CI pipelines with test artifacts |

---

## 3. Prerequisites

Python 3.11+, virtual environments, Git, HTTP/JSON, SQL basics, pytest and HTTP client experience (hp-qa-junior-prep).

---

## 4. Program structure

| Block | Modules | Topics |
|-------|---------|--------|
| **I** | D0, D1, T1 | Tooling, HTTP, Client tests |
| **II** | D2, T2.1, S1, **T2.2** | ORM, PostgreSQL, pytest-django, factories |
| **III** | D3–D5B, T3–T5 | DRF, auth, Inventory domain |
| **IV** | T6 | httpx, Pydantic, Allure |
| **V** | D6, T6b | Docker Compose, GitHub Actions |

Estimated workload: 200–280 hours of guided implementation and documentation.

---

## 5. Block I — HTTP and tooling

### D0 — Project bootstrap

venv, dependencies, `startproject`, migrations for built-in apps, VCS, tri-lingual docs. **Status: implemented.**

### D1 — HTTP layer

MTV, `HttpRequest`, `JsonResponse`, nested urlconf. Lab: `core` app, `/health/` diagnostic JSON (`status: ok` + request mirror). **Status: implemented** (`core/views.py`, `core/urls.py`, `config/urls.py`).

### T1 — View-level testing

`TestCase`, `Client`, test database, `QueryDict` semantics. Lab: `tests/test_health.py`. **Status: implemented.**

### D1.2 — Configuration

`python-dotenv`, secrets, `ALLOWED_HOSTS`. **Done.**

### D1.3 — Named routes

`reverse`, `resolve`, `/version/`, routing tests. **Done.**

---

## 6. Block II — Data

### D2 — Device ORM

App `inventory`, full domain, migrations **`0001`–`0006`**, `DB_ENGINE` (sqlite/postgresql), auto `device_id`, `DeviceCounter` on Postgres, partial unique DFU rule (`0006`). **Status: implemented.**

| Migration | Purpose |
|-----------|---------|
| `0001_initial` | full domain + `DeviceCounter` |
| `0002_create_device_counter` | seed counter row |
| `0003`–`0005` | PostgreSQL `normalize_text` + triggers |
| `0006_firmwareupdate_unique_in_progress_firmware_update_per_device` | one `in_progress` FW per `device` |

### T2 — Model tests

`tests/test_device_model.py`: `TestCase`, `setUpTestData`, `IntegrityError`, `TransactionTestCase` (concurrency, isolation on PostgreSQL). **Status: T2.1 implemented.**

### T2.2 — pytest-django and data factories

Manual `BaseFactory` classes and factory_boy `DjangoModelFactory` classes for the same 11 models (`tests/factory_boy_factories/`), fixture `factory_boy_factories`, `IntegrityError` retry inside `_create`. Pytest and `TestCase` suites for both stacks. `tests/test_factory_boy_concurrency.py` runs on PostgreSQL and skips on SQLite. `requirements-dev.txt` pins `factory-boy==3.3.3`.

**Acceptance matrix (repository, 2026-12-17):**

| Runner | PostgreSQL | SQLite |
|--------|------------|--------|
| `pytest tests/` | 2506 passed, 44 skipped | 2482 passed, 68 skipped |
| `manage.py test` | 1294 OK, 40 skipped | 1270 OK, 64 skipped |

T2.1-only slice (`test_device_model` + `test_normalization`) remains **398 OK** (46 / 36 skips). **Block A closed.** Next: **D3** DRF.

### S1 — PostgreSQL

`docs/SQL.md` (+ EN, PL), SQL ↔ ORM, transactions, dual-engine test matrix (T2.1 slice **398 OK**; **46** skips on sqlite, **36** on postgresql). **Status: implemented.** Block II completed in the repository with **T2.2** (above).

---

## 7. Block III — REST

D3/T3 DRF CRUD; D4/T4 auth and isolation; D5/T5 API hardening; D5B traceability to `device_lab`.

---

## 8. Block IV — External automation

T6 httpx, Pydantic schemas, Allure reports.

---

## 9. Block V — Delivery

D6 Dockerfile and Compose (web, db, migrate, test job); T6b GitHub Actions + Allure artifacts.

---

## 10. Deliverables matrix

| Artifact | Module |
|----------|--------|
| `README*.md` | D0+, updated per block |
| `docs/API.md` | D5 |
| `docs/SQL.md` | S1 |
| `docker-compose.yml` | D6 |
| `.github/workflows/` | T6b |

---

## 11. Pedagogy

Git commits per module; documentation in RU/EN/PL; regression via `manage.py test` → pytest → CI.

---

## 12. Target architecture

Client → WSGI → middleware → DRF → ORM → PostgreSQL; CI runs Compose + tests + Allure.

---

## 13. References

Django 5.2, DRF, PostgreSQL docs, OWASP API Security (auth module).

---

## 14. Repository timeline

| Revision | Content |
|----------|---------|
| bootstrap | D0 |
| http-d1 | D1/T1 `core`, `/health/`, tests |
| config-d1.2 | dotenv, env `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` |
| routing-d1.3 | named URLs, test_routing |
| orm-d2 | full inventory domain, core normalization, migrations 0001–0006 |
| orm-t2.1 | test_device_model, test_normalization (398 slice) |
| s1-postgres | docs/SQL.*, Postgres acceptance |
| t2.2-factories-pytest | manual factories, factory_boy, dual-runner matrix (2026-12-17) |
| planned | D3 DRF, D4 auth, … |
