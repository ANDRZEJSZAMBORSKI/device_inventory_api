# SQL ↔ ORM — moduł S1 (Device Inventory API)

**PL** · [RU](SQL.md) · [EN](SQL.en.md)

**Wersja:** 2026-11-30  
**Repozytorium:** https://github.com/ANDRZEJSZAMBORSKI/device_inventory_api  
**Powiązane:** [README.pl.md](../README.pl.md) (eksploatacja, testy), [PLAN.pl.md](PLAN.pl.md) (program modułu S1)

Dokument to **konspekt SQL** na schemacie `inventory` oraz **tabelaryczne mapowanie SQL ↔ Django ORM**. Zakłada `DB_ENGINE=postgresql` (patrz README).

---

## Spis treści

1. [Połączenie i polecenia](#1-połączenie-i-polecenia)
2. [Przegląd schematu](#2-przegląd-schematu)
3. [SELECT i odpowiedniki ORM](#3-select-i-odpowiedniki-orm)
4. [JOIN i ForeignKey](#4-join-i-foreignkey)
5. [GROUP BY, agregaty, HAVING](#5-group-by-agregaty-having)
6. [Transakcje, blokady, izolacja](#6-transakcje-blokady-izolacja)
7. [Licznik device_id (DeviceCounter)](#7-licznik-device_id-devicecounter)
8. [Normalizacja tekstu w bazie](#8-normalizacja-tekstu-w-bazie)
9. [Migracje i obiekty PostgreSQL](#9-migracje-i-obiekty-postgresql)
10. [Macierz testów (dwa silniki)](#10-macierz-testów-dwa-silniki)
11. [Samokontrola ustna](#11-samokontrola-ustna)

---

## 1. Połączenie i polecenia

| Zmienna | Rola |
|---------|------|
| `DB_ENGINE` | `postgresql` w module S1 |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | parametry połączenia |

Szablon: `.env.example`. Sekrety: `.env` (poza Gitem).

```bash
python manage.py check
python manage.py migrate
python manage.py dbshell
```

`manage.py test` tworzy `test_<DB_NAME>`, stosuje migracje `0001`–`0006`, po teście usuwa bazę.

---

## 2. Przegląd schematu

Aplikacja **`inventory`** — pełna domena inwentaryzacji (moduł D2).

| Obszar | Modele | Uwagi |
|--------|--------|--------|
| Słowniki | `Manufacturer`, `Category`, `Office`, `Department` | unikalność CI, CHECK |
| Kadry | `Employee` | FK → `Department`, `Office` |
| Urządzenia | `Device` | PK `device_id`, wymagana `Category` |
| Operacje | `Assignment`, `FirmwareUpdate`, `Maintenance` | powiązania z `Device`, `Employee` |
| Audyt | `DeviceHistory`, `EmployeeHistory` | pole `actor` |
| Licznik | `DeviceCounter` | wiersz `pk=1`, `next_value` |

Warstwa HTTP: **`core`**. REST: D3–D5.

Tabele: `inventory_device`, `inventory_category`, … (`\dt inventory_*`).

---

## 3. SELECT i odpowiedniki ORM

### Filtr po stanie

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

Sortowanie numeryczne sufiksu id — `Device.Meta.ordering` (`Substr` + `Cast`).

### PK, LIMIT, projekcja

- **GET by PK:** `Device.objects.get(device_id="device-001")`
- **LIMIT 10:** `…values(...)[:10]` ↔ `LIMIT 10` w SQL

---

## 4. JOIN i ForeignKey

Kolumny FK: `category_id`, `employee_id`, …

### Urządzenie + nazwa kategorii

**SQL:** `JOIN inventory_category ON d.category_id = c.id`  
**ORM:** `select_related("category")` + `F("category__name")`

- **`select_related`** — JOIN w jednym zapytaniu (FK w przód)
- **`prefetch_related`** — osobne zapytania (wstecz / M2M)

### Otwarte przypisania

```python
Assignment.objects.filter(returned_at__isnull=True).select_related("device", "employee")
```

Szczegóły pól: `inventory/models.py`.

---

## 5. GROUP BY, agregaty, HAVING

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

Kategorie z > N urządzeń: `annotate(device_count=Count("devices")).filter(device_count__gt=5)` ↔ `HAVING`.

---

## 6. Transakcje, blokady, izolacja

Laboratorium: **`tests/test_device_model.py`** — `TransactionTestCase`, poziomy izolacji, `FOR UPDATE`, `NOWAIT`, `SKIP LOCKED`, savepointy.

**Django:** `transaction.atomic()`  
**Postgres:** `BEGIN` / `COMMIT` / `ROLLBACK`

**Licznik (jak w `Device.save()`):**

```python
DeviceCounter.objects.select_for_update().get(pk=1)
```

Na **SQLite** inna gałąź w `save()` — README, moduł D2.

---

## 7. Licznik device_id (DeviceCounter)

| Temat | PostgreSQL | SQLite |
|-------|------------|--------|
| Migracja seed | `0002_create_device_counter` | ta sama tabela, inna logika id |
| Współbieżność | `select_for_update()` | max sufiksu + 1 |
| Testy | PG-only (skip na sqlite) | sqlite-only (skip na PG) |

```sql
SELECT * FROM inventory_devicecounter WHERE id = 1;
```

---

## 8. Normalizacja tekstu w bazie

| Silnik | Mechanizm | Kod |
|--------|-----------|-----|
| **PostgreSQL** | funkcja `normalize_text` + triggery | migracje `0003`–`0005` |
| **SQLite** | `normalize_text_re` + funkcje/triggery SQLite | `core/sqlite_*.py` |

ORM: `core/managers.py`, `core/querysets.py`; testy: **`tests/test_normalization.py`**.

```sql
SELECT normalize_text('  Foo   Bar  ');
```

---

## 9. Migracje i obiekty PostgreSQL

| Plik | Treść |
|------|--------|
| `0001_initial` | pełny schemat |
| `0002_create_device_counter` | seed licznika |
| `0003` | funkcja SQL |
| `0004_normalize_text_trigger` | triggery (pierwszy zestaw tabel) |
| `0005_normalize_text_trigger_all_models` | triggery na pozostałych modelach |
| `0006_firmwareupdate_unique_in_progress_firmware_update_per_device` | jeden `in_progress` FW na `device` |

Po `migrate`: `\df normalize_text` w psql.

---

## 10. Macierz testów (dwa silniki)

Ustaw `DB_ENGINE` w `.env`.

### Wycinek T2.1 / S1 (tylko ORM + normalizacja)

```bash
python manage.py test tests.test_device_model tests.test_normalization -v 2
```

Wynik akceptacyjny (2026-11-30):

| `DB_ENGINE` | Wynik | Pominięte | Uwagi |
|-------------|-------|-----------|--------|
| `sqlite` | **398 OK** | **46** | testy tylko PostgreSQL |
| `postgresql` | **398 OK** (dwa stabilne przebiegi) | **36** | testy tylko SQLite |

### Pełny zestaw repozytorium (po factory_boy, 2026-12-17)

```bash
pip install -r requirements.txt -r requirements-dev.txt
python manage.py test -v 2
pytest tests/ -v --tb=short
```

| Runner | PostgreSQL | SQLite |
|--------|------------|--------|
| `manage.py test` | 1294 OK, 40 skipped | 1270 OK, 64 skipped |
| `pytest tests/` | 2506 passed, 44 skipped | 2482 passed, 68 skipped |

Portfolio: [README.pl.md](../README.pl.md#migawka-repozytorium-portfolio).

**Cel S1:** zielony pełny zestaw na **każdym** silniku ze świadomym podziałem PG-only / SQLite-only.

| Plik | Zakres |
|------|--------|
| `test_health.py`, `test_routing.py` | D1 |
| `test_device_model.py` | D2 + transakcje |
| `test_normalization.py` | normalizacja |
| `test_factories.py`, `test_factories_django.py` | T2.2 fabryki (duble runnerów) |

---

## 11. Samokontrola ustna

1. `select_related` vs `prefetch_related`?
2. Po co `DeviceCounter` i `FOR UPDATE` na Postgresie?
3. Gdzie zdefiniowano `normalize_text` i jak jest testowane?
4. Skąd 36 skip na PostgreSQL przy 398 OK?
5. SQL + ORM: `COUNT` urządzeń wg `state`.

---

## Odnośniki

- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [Django — optymalizacja zapytań](https://docs.djangoproject.com/en/5.2/topics/db/optimization/)
- Mock: [hp-qa-junior-prep `device_lab`](https://github.com/ANDRZEJSZAMBORSKI/hp-qa-junior-prep)