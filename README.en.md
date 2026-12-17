# Device Inventory API

**EN** · [RU](README.md) · [PL](README.pl.md)

<!-- readme-preamble -->

**Device Inventory API** is an end-to-end **Django** codebase: HTTP layer, persistence (SQLite → PostgreSQL), **Django REST Framework**, device inventory domain, automated testing, containerization, and continuous integration. It continues [`hp-qa-junior-prep`](https://github.com/ANDRZEJSZAMBORSKI/hp-qa-junior-prep): the mock `device_lab` layer becomes a **real backend** (device states, heartbeat, firmware update flows).

This document is both a **runbook** (commands, layout, tests) and a **technical guide** to Django architecture tied to source files. Languages: [RU](README.md), **EN** (this file), [PL](README.pl.md). Full curriculum: [docs/PLAN.en.md](docs/PLAN.en.md).

## Repository snapshot (portfolio)

**Revision:** 2026-12-17 · **Block A:** closed (D0–D2, T1–T2.2, S1) · **Next:** **D3** (Django REST Framework)

| Area | Delivered on `main` |
|------|---------------------|
| **HTTP (D1, T1)** | `core/`, `GET /health/`, `GET /version/`, `django.test.Client`, routing tests |
| **Config (D1.2–D1.3)** | `python-dotenv`, env-driven secrets and hosts, `reverse` / `resolve` |
| **Domain (D2)** | `inventory` app — lookups, `Device`, assignments, firmware updates, history; `core` text normalization |
| **`inventory` migrations** | **0001–0006** (schema, `DeviceCounter`, PostgreSQL `normalize_text` + triggers, DFU `in_progress` rule) |
| **ORM & SQL (T2.1, S1)** | `test_device_model.py`, `test_normalization.py`, **`docs/SQL.en.md`** (+ RU, PL), `DB_ENGINE` switch |
| **Factories & pytest (T2.2)** | manual `tests/factories/` and **factory_boy** in `tests/factory_boy_factories/` (11 models); fixture `factory_boy_factories`; pytest and `TestCase` for both; factory_boy concurrency on PostgreSQL |

### Regression (2026-12-17; set `DB_ENGINE` in `.env` first)

| Runner | PostgreSQL | SQLite |
|--------|------------|--------|
| `pytest tests/` | **2506** passed, 44 skipped | **2482** passed, 68 skipped |
| `python manage.py test` | **1294** OK, 40 skipped | **1270** OK, 64 skipped |

T2.1-only slice (`test_device_model` + `test_normalization`): **398 OK**, skip **46** / **36**. Full-suite counts differ by design (factories, parametrized/subtests).

Reference commits: `0ba475a`, `1bd36d1`, `18ee7c0`.

---

### System purpose

| Layer | Responsibility |
|-------|----------------|
| **Django (MTV)** | HTTP routing, views, ORM, admin |
| **PostgreSQL** | Primary store after the persistence module |
| **DRF** | REST, serialization, authentication, pagination |
| **Test stack** | `Client`, `APITestCase`, `pytest-django`, **httpx** |
| **Delivery** | Docker Compose, GitHub Actions |

### hp-qa-junior-prep alignment

| hp-qa (mock / QA) | This repository |
|-------------------|-----------------|
| `InMemoryInventory`, `MockTransport` | ORM + Postgres transactions |
| Pydantic `Device`, state FSM | Django `Device` + DRF rules (later) |
| `tests/device_lab/` | `tests/test_device_model.py`, later `tests/api/` |
| Compose, GHA | web + db Compose, CI workflows |

### Requirements

| Component | Version / note |
|-----------|----------------|
| Python | ≥ 3.11 |
| Django | 5.2.x (`requirements.txt`) |
| Git | versioning and CI |
| PostgreSQL | optional until module S1 (`DB_ENGINE=postgresql`) |
| Docker | late module D6 |

### Documentation map

| README section | Topic | Code |
|----------------|-------|------|
| [Quick start](#quick-start) | venv, migrate, tests | repo root |
| [Layout](#repository-layout) | `config`, `core`, `inventory`, `tests` | — |
| [D1 — HTTP / MTV](#module-d1--http-and-mtv) | views, `JsonResponse` | `core/` |
| [D1.2 — config](#module-d12--configuration-12-factor) | `.env`, secrets | `config/settings.py` |
| [D1.3 — routing](#module-d13--named-routes) | `reverse`, `resolve` | `tests/test_routing.py` |
| [Database](#database-configuration-db_engine) | `DB_ENGINE` | `.env.example` |
| [D2 — domain ORM](#module-d2--orm-and-device-model) | models, migrations, normalization | `inventory/`, `core/` |
| [T2 — ORM tests](#module-t21--orm-testing) | dual-engine suite | `test_device_model.py`, `test_normalization.py` |
| [S1 — PostgreSQL](#module-s1--postgresql-and-sql--orm) | SQL ↔ ORM, acceptance | `docs/SQL.en.md` |
| [T2.2 — pytest and factories](#module-t22--pytest-django-and-data-factories) | pytest-django, fixtures | `tests/factories/`, `requirements-dev.txt` |
| [Repository snapshot](#repository-snapshot-portfolio) | Block A status, test matrix | — |

### Table of contents

1. [Repository snapshot (portfolio)](#repository-snapshot-portfolio)
2. [Quick start](#quick-start)
3. [Repository layout](#repository-layout)
4. [Module D1 — HTTP and MTV](#module-d1--http-and-mtv)
5. [GET /health/ contract](#get-health-contract)
6. [URL routing](#url-routing)
7. [django.test.Client](#djangotestclient)
8. [Module D1.2 — configuration](#module-d12--configuration-12-factor)
9. [Module D1.3 — named routes](#module-d13--named-routes)
10. [GET /version/ contract](#get-version-contract)
11. [Database configuration](#database-configuration-db_engine)
12. [Module D2 — ORM and Device](#module-d2--orm-and-device-model)
13. [Module T2.1 — ORM testing](#module-t21--orm-testing)
14. [Module S1 — PostgreSQL and SQL ↔ ORM](#module-s1--postgresql-and-sql--orm)
15. [Module T2.2 — pytest-django and data factories](#module-t22--pytest-django-and-data-factories)
16. [Test commands](#test-commands)
17. [Curriculum status](#curriculum-status)
18. [Next steps](#next-steps)

---

## Quick start

```bash
cd /d/pyton_2/git/device_inventory_api
source .venv/Scripts/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt   # pytest / pytest-django (module T2.2)

cp .env.example .env
# Set DJANGO_SECRET_KEY and DB_ENGINE (see configuration sections)

python manage.py check
python manage.py migrate
python manage.py runserver
```

Smoke HTTP:

```bash
curl -s http://127.0.0.1:8000/health/ | head
```

Full Django test suite (SQLite dev profile):

```bash
python manage.py test -v 2
```

Full pytest suite (`tests/`, requires `requirements-dev.txt`):

```bash
pytest tests/ -v --tb=short
```

After module **T2.2**, see the [T2.2 acceptance matrix](#t22-acceptance-matrix-2026-12-17). T2.1-only slice (`test_device_model` + `test_normalization`): **398 OK**, skip **46** (sqlite) / **36** (postgresql) — [module S1](#module-s1--postgresql-and-sql--orm).

ORM smoke in shell:

```bash
python manage.py shell -c "from inventory.models import Device; d=Device.objects.create(category=category); print(d.device_id, d.state)"
```

The project **refuses to start** without `DJANGO_SECRET_KEY` or valid `DB_ENGINE` (`ValueError` in settings) by design.

---

## Repository layout

```text
device_inventory_api/
  config/                 # settings, root urlconf, WSGI/ASGI
  core/                   # HTTP: health, version; normalization (SQLite path)
  inventory/              # full inventory domain (D2)
    models.py
    migrations/           # 0001 … 0006
  tests/
    test_health.py        # D1 / T1
    test_routing.py       # D1.3
    test_device_model.py  # D2 / T2.1: ORM, transactions
    test_normalization.py # normalization, dual-engine
    test_factories.py     # T2.2: pytest + factories
    test_factories_django.py  # T2.2: same scenarios, TestCase (teaching duplicate)
    conftest.py           # T2.2: fixtures
    factories/            # T2.2: manual BaseFactory per model
  docs/                   # PLAN*, SQL* (RU/EN/PL)
  requirements.txt
  requirements-dev.txt    # pytest, pytest-django, factory-boy (T2.2+)
  pytest.ini
  manage.py
```

`config/` — project configuration. `core/` — infrastructure HTTP. `inventory/` — device domain. `tests/` — project-level regression (not inside `startapp`).

Root urlconf reserves **`/inventory/`** via `include("inventory.urls")`; REST routes arrive in D3–D5.

---

## Module D1 — HTTP and MTV

**MTV:** Model (data), Template (presentation), View (request handling). Current revision: views in `core`; domain **Model** lives in `inventory.Device`.

| Layer | Role in this revision |
|-------|------------------------|
| Model | `inventory.Device` (+ Django built-ins) |
| Template | unused |
| View | `core.views.health`, `core.views.version` |

**HttpRequest** carries method, path, query (`QueryDict`), body, headers, `META`, user, session. `/health/` exposes a structured snapshot for development and regression tests.

**JsonResponse** for deterministic JSON; **DRF** follows in CRUD modules.

---

## GET /health/ contract

| Item | Value |
|------|--------|
| Method | GET |
| Path | `/health/` |
| Route name | `health` |
| Status | 200 |
| Header | `X-API-Version: 1.0` |
| Body | `status: ok` plus structured request mirror |

Implementation: `core/views.py` — `health`.

---

## URL routing

`config/urls.py`:

```text
admin/
''          → include("core.urls")
inventory/  → include("inventory.urls")   # reserved; views in D3+
```

`core/urls.py`:

| Path | View | `name` |
|------|------|--------|
| `health/` | `health` | `health` |
| `version/` | `version` | `version` |

**`reverse(name)`** builds URLs; **`resolve(path)`** maps paths back to view callables — covered in `tests/test_routing.py`.

---

## django.test.Client

Runs the full Django stack **in-process** (no listening TCP socket). Contrasts with **httpx** against `runserver`, `live_server`, or Compose.

`tests/test_health.py`: GET, query parameters, repeated keys, `QueryDict` semantics.

---

## Module D1.2 — configuration (12-factor)

`load_dotenv(BASE_DIR / ".env")` in **`config/settings.py`** so WSGI/ASGI see the same env as `manage.py`.

| Variable | Role |
|----------|------|
| `DJANGO_SECRET_KEY` | required |
| `DJANGO_DEBUG` | `1` / `TRUE` → debug on |
| `DJANGO_ALLOWED_HOSTS` | comma-separated hosts |

Template: `.env.example` (committed). Secrets: `.env` (ignored).

---

## Module D1.3 — named routes

| Mechanism | Failure mode |
|-----------|----------------|
| `reverse(name)` | `NoReverseMatch` |
| `resolve(path)` | `Resolver404` |
| `Client.get("/unknown/")` | HTTP **404** |

`GET /version/` → `{"api": "device-inventory", "module": "core"}`.

Tests: `tests/test_routing.py`.

---

## GET /version/ contract

| Item | Value |
|------|--------|
| Path | `/version/` |
| Name | `version` |
| Body | `api`, `module` metadata JSON |

---

## Database configuration (`DB_ENGINE`)

| `DB_ENGINE` | Engine | Typical use |
|-------------|--------|-------------|
| `sqlite` | SQLite | local dev, fast ORM tests |
| `postgresql` | PostgreSQL | S1, locking/isolation labs, production profile |

Required in `.env` (see `.env.example`):

| Variable | Role |
|----------|------|
| `DB_ENGINE` | `sqlite` or `postgresql` |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Postgres when `DB_ENGINE=postgresql` |

SQLite options in settings:

- **`transaction_mode: IMMEDIATE`** — concurrency-friendly defaults for teaching;
- **`TEST.NAME`** — separate test database file from dev `db.sqlite3`.

**`psycopg`** v3 is listed in `requirements.txt`.

```bash
python manage.py migrate    # inventory.0001 … 0006
python manage.py dbshell
```

SQL study guide (SELECT/JOIN, transactions, dual-engine tests): **[docs/SQL.en.md](docs/SQL.en.md)**.

---

## Module D2 — ORM and Device model

### Objective

Persist the **device inventory** domain: schema, migrations, ORM, field alignment with **`device_lab`** mock.

### Pydantic vs Django

| Aspect | `device_lab.Device` | `inventory.Device` |
|--------|---------------------|---------------------|
| Role | validate dict → in-memory object | table row + ORM |
| Persistence | none | `save()`, migrations |
| States | `DeviceState` StrEnum | `DeviceStatus` TextChoices (stored as strings) |
| ID | supplied at `register()` | **auto-generated** `device-NNN` in `save()` (API contract clarified in D5B) |

### Model schema

| Field | ORM | Semantics |
|-------|-----|-----------|
| `device_id` | `CharField`, **PK**, `editable=False` | e.g. `device-001` |
| `firmware_version` | default `"1.0.0"` | matches mock |
| `category` | FK → `Category` | required |
| `manufacturer` | FK → `Manufacturer`, nullable | optional |
| `state` | choices | `online`, `offline`, `dfu_in_progress`, `under_maintenance`, `retired` |
| `last_seen_at` | nullable `DateTimeField` | `None` until heartbeat (D5) |
| `created_at` / `updated_at` | auto timestamps | audit |

**`Meta.ordering`** sorts by numeric suffix (`device-998` … `device-1001`), not raw string order.

**`DeviceQuerySet.ordered_by_device_number()`** is kept for teaching (explicit queryset ordering vs default `Meta.ordering`).

### ID generation in `save()`

Inside **`transaction.atomic()`**:

- **SQLite:** `max(numeric suffix) + 1`, dynamic zero-padding;
- **PostgreSQL:** `DeviceCounter` row pk=1 with **`select_for_update()`**.

### Migrations

| File | Purpose |
|------|---------|
| `0001_initial` | full domain schema (`Device`, lookups, operations, history) + `DeviceCounter` |
| `0002_create_device_counter` | `RunPython`: seed `DeviceCounter` pk=1 |
| `0003_create_normalize_text_function` | PostgreSQL: `normalize_text(TEXT)` |
| `0004_normalize_text_trigger` | PostgreSQL: normalization triggers (first table set) |
| `0005_normalize_text_trigger_all_models` | PostgreSQL: triggers on remaining `inventory` models |
| `0006_firmwareupdate_unique_in_progress_firmware_update_per_device` | partial unique constraint: at most one `in_progress` `FirmwareUpdate` per `device` (SQLite and PostgreSQL) |

On **SQLite**, DB normalization is wired in `core.apps` (`sqlite_functions`, `sqlite_triggers`), not via migrations `0003`–`0005`.

### D2 definition of done

- `inventory` app registered;
- migrations applied;
- state values match `device_lab`;
- `DB_ENGINE` switch + `psycopg` in requirements.

---

## Module T2.1 — ORM testing

Files: **`tests/test_device_model.py`**, **`tests/test_normalization.py`** (398 tests, dual-engine skips).

| Base class | Use in this repo |
|------------|------------------|
| **TestCase** | defaults, `IntegrityError`, filters, `setUpTestData`, ordering |
| **TransactionTestCase** | threads, `select_for_update`, isolation, savepoints |

`manage.py test` creates a **dedicated test database** and does not corrupt dev `db.sqlite3`.

**Overview**

- **DeviceModelTest / DeviceSharedDataTest** — core D2 acceptance;
- **DeviceConcurrencyTest** — parallel `create()` on SQLite;
- **DeviceIsolationTest**, **SkipLocked**, **Deadlock**, serialization retry — **PostgreSQL only** (`skipTest` when `connection.vendor != "postgresql"`).

| `DB_ENGINE` | Expected (2026-11-30) |
|-------------|------------------------|
| `sqlite` | 398 OK, **skipped=46** |
| `postgresql` | 398 OK, **skipped=36** |

HTTP-only slice:

```bash
python manage.py test tests.test_health tests.test_routing -v 2
```

---

## Module S1 — PostgreSQL and SQL ↔ ORM

**Goal:** production-style persistence — real Postgres, hand-written SQL mapped to ORM, transactions/locking, DB objects from migrations.

| Deliverable | Role |
|-------------|------|
| `docs/SQL.en.md` (+ RU, PL) | SELECT/JOIN/GROUP BY, `DeviceCounter`, normalization, test matrix |
| `DB_ENGINE=postgresql` | run full suite on Postgres |
| Two stable green `manage.py test` runs | S1 acceptance (recorded 2026-11-30) |

Setup: fill `DB_*` in `.env`, `migrate`, then `python manage.py test -v 2`. Details: **[docs/SQL.en.md](docs/SQL.en.md)**.

Module **T2.2** closes **Block A** (see below).

---

## Module T2.2 — pytest-django and data factories

### Objective

Run **pytest-django** alongside **`manage.py test`**, add domain test factories, and record regression on **SQLite** and **PostgreSQL**.

- **Manual stack:** `tests/factories/` — hand-written `BaseFactory` (`create`, `create_batch`).
- **factory_boy:** `tests/factory_boy_factories/` — `DjangoModelFactory` for the same 11 models, custom `_create` with field preparation and an `IntegrityError` retry. Fixture `factory_boy_factories` in `tests/conftest.py`.
- **Two runners:** factory_boy scenarios live in pytest (`test_*_factory.py`) and in `TestCase` (`test_*_factory_django.py`). The manual stack stays in `test_factories.py` / `test_factories_django.py`.
- **PostgreSQL:** `tests/test_factory_boy_concurrency.py` creates rows in parallel. Those tests skip on SQLite.

### Deliverables

| Artifact | Role |
|----------|------|
| `requirements-dev.txt` | `pytest`, `pytest-django`, `factory-boy==3.3.3` |
| `tests/factory_boy_factories/` | factory_boy for 11 domain models |
| `tests/test_factory_boy_concurrency.py` | parallel creates, PostgreSQL only |
| `inventory/migrations/0006_…` | at most one `in_progress` `FirmwareUpdate` per `device` (see D2 migrations table) |
| `pytest.ini` | `DJANGO_SETTINGS_MODULE=config.settings`, `testpaths = tests` |
| `tests/factories/` | one factory per inventory model (FK layers 0→1→2) |
| `tests/conftest.py` | `api_client`, **`factories`**, **`factory_boy_factories`** |
| `tests/test_factories.py` | pytest regression for factories |
| `tests/test_factories_django.py` | **same** scenarios via `TestCase` (intentional duplicate) |
| `tests/test_base_factory.py` | unit tests for `create_batch` |
| README / PLAN (RU, EN, PL) | acceptance matrix, commands |

### Examples

```python
from tests.factories.category_factory import CategoryFactory
from tests.factories.device_factory import DeviceFactory

category = CategoryFactory().create()
devices = DeviceFactory().create_batch(50, category=category)
```

```python
def test_device_persisted(factories):
    from inventory.models import Device
    device = factories[Device].create()
    assert device.category_id is not None
```

### pytest vs Django runner

| Aspect | `manage.py test` | `pytest` |
|--------|------------------|----------|
| Discovery | Django `unittest` | all `tests/test_*.py` via `pytest.ini` |
| Full `tests/` volume (2026-12-17) | **1270–1294** OK | **2482–2506** passed |
| Typical use | Django-docs style regression | fixtures, parametrized tests, factory lab |

Different **passed** / **skipped** counts between runners and engines are expected (dual-engine skips, parametrized/subtests under pytest).

### T2.2 acceptance matrix (2026-12-17)

Set `DB_ENGINE` in `.env` before each run. Manual factories and factory_boy are in the same full run. No failures.

| Runner | PostgreSQL | SQLite |
|--------|------------|--------|
| `pytest tests/` | 2506 passed, 44 skipped | 2482 passed, 68 skipped |
| `manage.py test` | 1294 OK, 40 skipped | 1270 OK, 64 skipped |

SQLite skips more tests: factory_boy concurrency is PostgreSQL-only. The T2.1 slice (`test_device_model` + `test_normalization`) is still **398 OK**, skip **46** / **36**.

```bash
pip install -r requirements.txt -r requirements-dev.txt
python manage.py check
python manage.py test -v 2
pytest tests/ -v --tb=short
```

**Block A closed** (through T2.2 + S1). **Next:** **D3** (DRF) — [docs/PLAN.en.md](docs/PLAN.en.md).

---

## Test commands

| Command | Purpose |
|---------|---------|
| `python manage.py check` | system checks |
| `pip install -r requirements-dev.txt` | pytest stack (T2.2) |
| `pytest tests/ -v --tb=short` | full pytest suite (T2.2 matrix) |
| `python manage.py test -v 2` | full Django runner (T2.2 matrix) |
| `python manage.py test tests.test_health tests.test_routing -v 2` | D1 only |
| `python manage.py test tests.test_device_model -v 2` | T2.1 domain slice |
| `python manage.py test tests.test_normalization -v 2` | normalization stack |
| `pytest tests/test_factories.py -v` | factories only (pytest) |
| `python manage.py dbshell` | manual SQL (S1) |

---

## Curriculum status

Sequence: **D0** → **D1/T1** → **D2/T2** → **S1** → **D3–D5B** → **T6** → **D6/T6b**. Details: **[docs/PLAN.en.md](docs/PLAN.en.md)**.

| Module | Artifact |
|--------|----------|
| D0 | bootstrap, docs |
| D1 | `core/`, `/health/` |
| D1.2 | env-driven settings |
| D1.3 | `/version/`, `test_routing` |
| T1 | `test_health` |
| **D2** | full `inventory` domain, `core` normalization, migrations `0001`–`0006` |
| **T2.1** | `test_device_model.py`, `test_normalization.py` (398 slice) |
| **S1** | `docs/SQL.*`, Postgres acceptance (398 slice) |
| **T2.2** | manual factories and factory_boy; acceptance 2026-12-17 |

**Block A:** closed.

---

## Next steps

| Stage | Content |
|-------|---------|
| **D3** | DRF fundamentals |
| D4–D5 | auth, inventory HTTP API |
| D5B | traceability to `device_lab` routes and 409 transitions |
| T6 | httpx + Pydantic + Allure |
| D6/T6b | Compose, GitHub Actions |

---

## References

- https://github.com/ANDRZEJSZAMBORSKI/device_inventory_api  
- https://github.com/ANDRZEJSZAMBORSKI/hp-qa-junior-prep  
- https://docs.djangoproject.com/en/5.2/