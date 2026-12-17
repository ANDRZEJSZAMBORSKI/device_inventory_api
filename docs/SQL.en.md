# SQL ↔ ORM — module S1 (Device Inventory API)

**EN** · [RU](SQL.md) · [PL](SQL.pl.md)

**Version:** 2026-11-30  
**Repository:** https://github.com/ANDRZEJSZAMBORSKI/device_inventory_api  
**Related docs:** [README.en.md](../README.en.md) (operations, tests), [PLAN.en.md](PLAN.en.md) (curriculum module S1)

This document is a **SQL study guide** on the project `inventory` schema plus **SQL ↔ Django ORM mapping tables**. It assumes PostgreSQL is enabled via `DB_ENGINE=postgresql` (see README).

---

## Table of contents

1. [Connection and commands](#1-connection-and-commands)
2. [Data model overview](#2-data-model-overview)
3. [SELECT and ORM equivalents](#3-select-and-orm-equivalents)
4. [JOINs and ForeignKey](#4-joins-and-foreignkey)
5. [GROUP BY, aggregates, HAVING](#5-group-by-aggregates-having)
6. [Transactions, locking, isolation](#6-transactions-locking-isolation)
7. [device_id counter (DeviceCounter)](#7-device_id-counter-devicecounter)
8. [Text normalization in the database](#8-text-normalization-in-the-database)
9. [Migrations and PostgreSQL objects](#9-migrations-and-postgresql-objects)
10. [Dual-engine test matrix](#10-dual-engine-test-matrix)
11. [Oral self-check](#11-oral-self-check)

---

## 1. Connection and commands

### Environment

| Variable | Role |
|----------|------|
| `DB_ENGINE` | set to `postgresql` for module S1 |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | connection parameters |

Template: `.env.example`. Secrets: `.env` (gitignored).

### Django

```bash
python manage.py check
python manage.py migrate
python manage.py dbshell    # psql when using postgresql
```

`manage.py test` creates `test_<DB_NAME>`, applies migrations `inventory.0001`–`0006`, then destroys the database — dev data stays untouched.

---

## 2. Data model overview

Domain app: **`inventory`** (module D2, full inventory model).

| Table (concept) | Model | Notes |
|-----------------|-------|--------|
| Reference data | `Manufacturer`, `Category`, `Office`, `Department` | CI unique names, non-blank CHECKs |
| People | `Employee` | FK → `Department`, `Office` |
| Devices | `Device` | PK `device_id`; required FK → `Category` |
| Operations | `Assignment`, `FirmwareUpdate`, `Maintenance` | FK → `Device`, `Employee` |
| Audit | `DeviceHistory`, `EmployeeHistory` | events with `actor` |
| ID counter | `DeviceCounter` | single row `pk=1`, field `next_value` |

HTTP diagnostics remain in **`core`**; REST arrives in D3–D5.

Default table names: `inventory_device`, `inventory_category`, … (`\dt inventory_*` in psql).

---

## 3. SELECT and ORM equivalents

### 3.1. Filter devices by state

**SQL:**

```sql
SELECT device_id, state, firmware_version
FROM inventory_device
WHERE state = 'offline'
ORDER BY device_id;
```

**ORM:**

```python
Device.objects.filter(state=DeviceStatus.OFFLINE).values(
    "device_id", "state", "firmware_version"
)
```

Numeric sort on the `device-NNN` suffix is defined in `Device.Meta.ordering` via `Substr` + `Cast` (`inventory/models.py`).

### 3.2. Row by primary key

**SQL:** `WHERE device_id = 'device-001';`  
**ORM:** `Device.objects.get(device_id="device-001")`

### 3.3. Limit and projection

**SQL:** `… WHERE last_seen_at IS NOT NULL LIMIT 10;`  
**ORM:** `Device.objects.exclude(last_seen_at__isnull=True).values(...)[:10]`

---

## 4. JOINs and ForeignKey

Django stores FK columns as `<field>_id`.

### Devices with category name

**SQL:** `INNER JOIN inventory_category c ON d.category_id = c.id`  
**ORM:** `Device.objects.select_related("category").values(..., category_name=F("category__name"))`

Use **`select_related`** for forward FK/OneToOne; **`prefetch_related`** for reverse/M2M collections.

### Open assignments

**ORM pattern:**

```python
Assignment.objects.filter(returned_at__isnull=True).select_related("device", "employee")
```

See `Assignment` in `inventory/models.py` for exact column names.

---

## 5. GROUP BY, aggregates, HAVING

### Count devices per state

**SQL:**

```sql
SELECT state, COUNT(*) AS cnt
FROM inventory_device
GROUP BY state
ORDER BY cnt DESC;
```

**ORM:**

```python
Device.objects.values("state").annotate(cnt=Count("device_id")).order_by("-cnt")
```

### Categories with more than N devices

**ORM:** `Category.objects.annotate(device_count=Count("devices")).filter(device_count__gt=5)`

Equivalent SQL uses `GROUP BY` + `HAVING COUNT(...) > 5`.

---

## 6. Transactions, locking, isolation

Labs live in **`tests/test_device_model.py`** (`TransactionTestCase`): READ COMMITTED, REPEATABLE READ, `FOR UPDATE`, `NOWAIT`, `SKIP LOCKED`, nested savepoints.

**Django:** `with transaction.atomic(): …`  
**PostgreSQL:** `BEGIN; … COMMIT;`

**Counter row (as in `Device.save()`):**

```python
counter = DeviceCounter.objects.select_for_update().get(pk=1)
```

SQLite tests use the alternate max-suffix branch in `save()` — see README module D2.

---

## 7. device_id counter (DeviceCounter)

| Topic | PostgreSQL | SQLite |
|-------|------------|--------|
| Seed migration | `0002_create_device_counter` | same table, different ID path in `save()` |
| Concurrency | `select_for_update()` inside `atomic()` | max annotated suffix + 1 |
| Tests | `DeviceCounterModelTest`, PG concurrency | PG-only cases skipped on sqlite |

```sql
SELECT * FROM inventory_devicecounter WHERE id = 1;
```

---

## 8. Text normalization in the database

| Engine | Mechanism | Location |
|--------|-----------|----------|
| **PostgreSQL** | `normalize_text(TEXT)` + `BEFORE INSERT/UPDATE` triggers | migrations `0003`–`0005` |
| **SQLite** | Python `normalize_text_re` + custom SQL functions/triggers | `core/sqlite_*.py`, `core/apps.py` |

ORM: `core/managers.py`, `core/querysets.py`; regression: **`tests/test_normalization.py`**.

```sql
SELECT normalize_text('  Foo   Bar  ');
```

---

## 9. Migrations and PostgreSQL objects

| Migration | Purpose |
|-----------|---------|
| `0001_initial` | full domain schema |
| `0002_create_device_counter` | seed counter row |
| `0003_create_normalize_text_function` | SQL function |
| `0004_normalize_text_trigger` | triggers on first table set |
| `0005_normalize_text_trigger_all_models` | triggers on remaining `inventory` models |
| `0006_firmwareupdate_unique_in_progress_firmware_update_per_device` | partial unique index: one `in_progress` `FirmwareUpdate` per `device` |

Inspect: `\df normalize_text` in psql after `migrate`.

---

## 10. Dual-engine test matrix

Set `DB_ENGINE` in `.env` before each run.

### T2.1 / S1 slice (ORM + normalization only)

```bash
python manage.py test tests.test_device_model tests.test_normalization -v 2
```

Recorded acceptance (2026-11-30):

| `DB_ENGINE` | Result | Skipped | Notes |
|-------------|--------|---------|-------|
| `sqlite` | **398 OK** | **46** | PostgreSQL-only tests skipped |
| `postgresql` | **398 OK** (two stable runs) | **36** | SQLite-only tests skipped |

### Full repository suite (after factory_boy, 2026-12-17)

```bash
pip install -r requirements.txt -r requirements-dev.txt
python manage.py test -v 2
pytest tests/ -v --tb=short
```

| Runner | PostgreSQL | SQLite |
|--------|------------|--------|
| `manage.py test` | 1294 OK, 40 skipped | 1270 OK, 64 skipped |
| `pytest tests/` | 2506 passed, 44 skipped | 2482 passed, 68 skipped |

Portfolio summary: [README.en.md](../README.en.md#repository-snapshot-portfolio).

**S1 goal:** green suite on **each** engine with intentional PG-only / SQLite-only splits — not zero skips on a single engine.

| File | Scope |
|------|--------|
| `tests/test_health.py`, `test_routing.py` | D1 |
| `tests/test_device_model.py` | D2 domain + transactions |
| `tests/test_normalization.py` | normalization stack |
| `tests/test_factories.py`, `test_factories_django.py` | T2.2 factories (pytest + `TestCase`, intentional duplicate) |

---

## 11. Oral self-check

1. `select_related` vs `prefetch_related` on `Device` + `Category`?
2. Why `DeviceCounter` + `FOR UPDATE` on Postgres but a different `save()` branch on SQLite?
3. Where is Postgres `normalize_text` defined and how is it tested?
4. Why 36 skips on PostgreSQL with 398 passing tests?
5. Write SQL + ORM for `COUNT` of devices grouped by `state`.

---

## References

- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [Django DB optimization](https://docs.djangoproject.com/en/5.2/topics/db/optimization/)
- Companion mock: [hp-qa-junior-prep `device_lab`](https://github.com/ANDRZEJSZAMBORSKI/hp-qa-junior-prep)