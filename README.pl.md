# Device Inventory API

**PL** · [RU](README.md) · [EN](README.en.md)

<!-- readme-preamble -->

**Device Inventory API** to repozytorium **Django** obejmujące pełny cykl: warstwa HTTP, baza danych (SQLite → PostgreSQL), **DRF**, domena inwentaryzacji urządzeń, testy automatyczne, kontenery i CI. Kontynuacja [`hp-qa-junior-prep`](https://github.com/ANDRZEJSZAMBORSKI/hp-qa-junior-prep): mock `device_lab` realizowany jako **backend** (stany urządzeń, heartbeat, DFU).

Dokument: **instrukcja eksploatacji** oraz **podręcznik** architektury Django powiązany z kodem. Języki: [RU](README.md), [EN](README.en.md), **PL** (ten plik). Program kursu: [docs/PLAN.pl.md](docs/PLAN.pl.md).

## Migawka repozytorium (portfolio)

**Rewizja:** 2026-12-17 · **Block A:** zamknięty · **Następny krok:** **D3** (DRF)

| Obszar | Zrealizowane na `main` |
|--------|------------------------|
| **HTTP (D1, T1)** | `core/`, `/health/`, `/version/`, testy `Client` |
| **Konfiguracja** | `.env`, sekrety, nazwane trasy `reverse` / `resolve` |
| **Domena (D2)** | app `inventory` (pełny model), `core` — normalizacja |
| **Migracje** | **0001–0006** (m.in. `normalize_text` na Postgres, reguła DFU `in_progress`) |
| **T2.1 + S1** | `test_device_model`, `test_normalization`, `docs/SQL.pl.md` (+ RU, EN) |
| **T2.2** | ręczne `tests/factories/` i **factory_boy** w `tests/factory_boy_factories/` (11 modeli); fixture `factory_boy_factories`; pytest i `TestCase`; concurrency factory_boy tylko na PostgreSQL |

### Regresja (2026-12-17; ustaw `DB_ENGINE` w `.env`)

| Runner | PostgreSQL | SQLite |
|--------|------------|--------|
| `pytest tests/` | **2506** passed, 44 skipped | **2482** passed, 68 skipped |
| `manage.py test` | **1294** OK, 40 skipped | **1270** OK, 64 skipped |

Wycinek T2.1: **398 OK**, skip **46** / **36**. Commity: `0ba475a`, `1bd36d1`, `18ee7c0`.

---

### Cel systemu

| Warstwa | Odpowiedzialność |
|---------|------------------|
| **Django (MTV)** | routing HTTP, widoki, ORM, admin |
| **PostgreSQL** | docelowy silnik po module S1 |
| **DRF** | REST, serializacja, uwierzytelnianie |
| **Testy** | `Client`, `APITestCase`, pytest-django, httpx |
| **Dostawa** | Docker Compose, GitHub Actions |

### Powiązanie z hp-qa-junior-prep

| hp-qa | To repozytorium |
|-------|-----------------|
| Pydantic `Device`, `InMemoryInventory` | model Django `inventory.Device` |
| `device_lab` testy mock HTTP | `tests/test_device_model.py`, później API |
| MockTransport | ORM + transakcje Postgres |

### Wymagania

Python ≥ 3.11, Django 5.2.x, Git. PostgreSQL opcjonalnie (`DB_ENGINE=postgresql`). Docker — moduł D6.

### Mapa dokumentacji

| Rozdział | Temat | Kod |
|----------|-------|-----|
| [Szybki start](#szybki-start) | venv, migrate, testy | katalog główny |
| [Struktura](#struktura-repozytorium) | `inventory`, `tests` | — |
| [D2 — model Device](#moduł-d2--orm-i-model-device) | ORM, migracje | `inventory/models.py` |
| [T2 — testy ORM](#moduł-t21--testowanie-orm) | dual-engine | `test_device_model.py`, `test_normalization.py` |
| [S1 — PostgreSQL](#moduł-s1--postgresql-i-sql--orm) | SQL ↔ ORM | `docs/SQL.pl.md` |
| [T2.2 — pytest i fabryki](#moduł-t22--pytest-django-i-fabryki-danych) | pytest-django, fixtures | `tests/factories/` |
| [Migawka repozytorium](#migawka-repozytorium-portfolio) | status Block A, macierz testów | — |
| [Baza danych](#konfiguracja-bazy-db_engine) | `DB_ENGINE` | `.env.example` |

### Spis treści

1. [Migawka repozytorium (portfolio)](#migawka-repozytorium-portfolio)
2. [Szybki start](#szybki-start)
3. [Struktura repozytorium](#struktura-repozytorium)
4. [Moduł D1 — HTTP i MTV](#moduł-d1--http-i-mtv)
5. [Kontrakt GET /health/](#kontrakt-get-health)
6. [Routing](#routing)
7. [django.test.Client](#djangotestclient)
8. [Moduł D1.2 — konfiguracja](#moduł-d12--konfiguracja-12-factor)
9. [Moduł D1.3 — nazwane trasy](#moduł-d13--nazwane-trasy)
10. [Kontrakt GET /version/](#kontrakt-get-version)
11. [Konfiguracja bazy](#konfiguracja-bazy-db_engine)
12. [Moduł D2 — ORM i model Device](#moduł-d2--orm-i-model-device)
13. [Moduł T2.1 — testowanie ORM](#moduł-t21--testowanie-orm)
14. [Moduł S1 — PostgreSQL i SQL ↔ ORM](#moduł-s1--postgresql-i-sql--orm)
15. [Moduł T2.2 — pytest-django i fabryki danych](#moduł-t22--pytest-django-i-fabryki-danych)
16. [Polecenia testów](#polecenia-testów)
17. [Status programu](#status-programu-nauczania)
18. [Kolejne kroki](#kolejne-kroki)

---

## Szybki start

```bash
cd /d/pyton_2/git/device_inventory_api
source .venv/Scripts/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt   # pytest (T2.2)
cp .env.example .env   # DJANGO_SECRET_KEY, DB_ENGINE
python manage.py check
python manage.py migrate
python manage.py runserver
```

Pełny zestaw testów Django (SQLite):

```bash
python manage.py test -v 2
```

Pełny zestaw pytest:

```bash
pytest tests/ -v --tb=short
```

Po module **T2.2** — [macierz akceptacji](#macierz-akceptacji-t22-2026-12-17). Wycinek **T2.1** (`test_device_model` + `test_normalization`): **398 OK**, skip **46** / **36**.

Shell — utworzenie urządzenia:

```bash
python manage.py shell -c "from inventory.models import Device; d=Device.objects.create(category=category); print(d.device_id, d.state)"
```

Bez `DJANGO_SECRET_KEY` lub poprawnego `DB_ENGINE` start się nie powiedzie (`ValueError`).

---

## Struktura repozytorium

```text
config/       — ustawienia projektu
core/         — HTTP; BaseModel; normalizacja (ścieżka SQLite)
inventory/    — pełna domena; migracje 0001–0006
tests/        — health, routing, device_model, normalization,
                factories/, conftest.py, test_factories*.py (T2.2)
requirements-dev.txt, pytest.ini
docs/         — PLAN + SQL (RU/EN/PL)
```

W `config/urls.py` zarezerwowano prefiks **`inventory/`** (`include("inventory.urls")`); endpointy REST — w D3–D5.

---

## Moduł D1 — HTTP i MTV

**MTV:** Model (dane), Template, View. Obecnie widoki w `core`; model domenowy — **`inventory.Device`**.

**HttpRequest** — metoda, ścieżka, query, nagłówki, użytkownik. `/health/` — JSON diagnostyczny.

**JsonResponse** na etapie D1; **DRF** w modułach CRUD.

### Kontrakt GET /health/

Ścieżka `/health/`, status 200, nagłówek `X-API-Version: 1.0`, pole `status: ok`, odbicie pól żądania.

### Routing

`core/urls.py`: `health/`, `version/` z `name=`. Testy: `tests/test_routing.py`.

### django.test.Client

Pełny stos Django in-process. **httpx** — później przeciw prawdziwemu HTTP.

### Moduł D1.2 — konfiguracja (12-factor)

`load_dotenv` w `config/settings.py`. Zmienne: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`. Szablon: `.env.example`.

### Moduł D1.3 — nazwane trasy

`reverse`, `resolve`, różnica `NoReverseMatch` / HTTP 404. `GET /version/` — metadane API.

---

## Kontrakt GET /version/

JSON: `api`, `module` — stub przed OpenAPI (D5).

---

## Konfiguracja bazy (`DB_ENGINE`)

| Wartość | Silnik | Zastosowanie |
|---------|--------|--------------|
| `sqlite` | SQLite | dev, szybkie testy ORM |
| `postgresql` | PostgreSQL | S1, blokady, izolacja transakcji |

Zmienne Postgres: `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` (patrz `.env.example`).

SQLite: `transaction_mode: IMMEDIATE`, osobna baza testowa `TEST.NAME`. Zależność **`psycopg`** w `requirements.txt`.

```bash
python manage.py migrate    # 0001 … 0006
python manage.py dbshell
```

Konspekt SQL: **[docs/SQL.pl.md](docs/SQL.pl.md)**.

---

## Moduł D2 — ORM i model Device

### Cel

Persystencja domeny **inwentarz urządzeń**: migracje, ORM, zgodność wartości `state` z mockiem **`device_lab`**.

### Pydantic vs Django

| | mock `device_lab` | `inventory.Device` |
|---|-------------------|---------------------|
| Rola | walidacja dict | wiersz w bazie + ORM |
| ID | podawane przy rejestracji | **autogeneracja** `device-NNN` w `save()` |
| Stany | StrEnum | `DeviceStatus` (TextChoices) |

### Pola modelu

| Pole | Znaczenie |
|------|-----------|
| `device_id` | PK, np. `device-001` |
| `firmware_version` | domyślnie `1.0.0` |
| `category`, `manufacturer` | FK; kategoria wymagana |
| `state` | `online`, `offline`, `dfu_in_progress`, `under_maintenance`, `retired` |
| `last_seen_at` | nullable, do heartbeat w D5 |
| `created_at`, `updated_at` | audyt |

**`Meta.ordering`** — sortowanie po części numerycznej id.

**`DeviceQuerySet.ordered_by_device_number()`** — materiał dydaktyczny (jawne sortowanie querysetu).

### Generacja `device_id`

W **`transaction.atomic()`**:

- **SQLite:** maks. numer + 1;
- **PostgreSQL:** `DeviceCounter` + `select_for_update`.

### Migracje

| Plik | Zawartość |
|------|-----------|
| `0001_initial` | pełna domena (`Device`, słowniki, operacje, historia) + `DeviceCounter` |
| `0002_create_device_counter` | `RunPython`: seed `DeviceCounter` pk=1 |
| `0003_create_normalize_text_function` | PostgreSQL: funkcja `normalize_text(TEXT)` |
| `0004_normalize_text_trigger` | PostgreSQL: triggery normalizacji (pierwszy zestaw tabel) |
| `0005_normalize_text_trigger_all_models` | PostgreSQL: triggery na pozostałych modelach `inventory` |
| `0006_firmwareupdate_unique_in_progress_firmware_update_per_device` | częściowy indeks unikalny: co najwyżej jeden `FirmwareUpdate` `in_progress` na `device` (SQLite i PostgreSQL) |

Na **SQLite** normalizacja w bazie: `core/sqlite_*.py`, nie migracje `0003`–`0005`.

---

## Moduł T2.1 — testowanie ORM

Pliki: **`test_device_model.py`**, **`test_normalization.py`** — **398** testów, dual-engine skip.

| Klasa bazowa | Zastosowanie |
|--------------|--------------|
| **TestCase** | szybkie testy ORM, `setUpTestData`, `IntegrityError` |
| **TransactionTestCase** | wątki, `select_for_update`, savepointy |

`manage.py test` używa **osobnej bazy testowej** — nie niszczy dev `db.sqlite3`.

| `DB_ENGINE` | Oczekiwanie (2026-11-30) |
|-------------|-------------------------|
| `sqlite` | 398 OK, skipped **46** |
| `postgresql` | 398 OK, skipped **36** |

---

## Moduł S1 — PostgreSQL i SQL ↔ ORM

Cel: Postgres produkcyjny, SQL ↔ ORM, transakcje, obiekty z migracji (`normalize_text`, triggery).

Artefakt: **`docs/SQL.pl.md`** (+ RU, EN). W `.env`: `DB_ENGINE=postgresql`, `migrate`, `python manage.py test -v 2`.

Akceptacja S1: dual-engine, wycinek 398 OK. Moduł **T2.2** zamyka **Block A** (poniżej).

---

## Moduł T2.2 — pytest-django i fabryki danych

**Cel:** pytest-django obok `manage.py test`, fabryki danych dla `inventory`, regressja na SQLite i PostgreSQL.

- **Ręczne:** `tests/factories/` — własne `BaseFactory` (`create`, `create_batch`).
- **factory_boy:** `tests/factory_boy_factories/` — `DjangoModelFactory` dla tych samych 11 modeli, własne `_create` i powtórka przy `IntegrityError`. Fixture `factory_boy_factories` w `tests/conftest.py`.
- **Dwa runnery:** factory_boy jest w pytest (`test_*_factory.py`) i w `TestCase` (`test_*_factory_django.py`). Ręczny kontur zostaje w `test_factories.py` / `test_factories_django.py`.
- **PostgreSQL:** `tests/test_factory_boy_concurrency.py` — równoległe tworzenie. Na SQLite te testy są pomijane.

| Artefakt | Rola |
|----------|------|
| `requirements-dev.txt` | `pytest`, `pytest-django`, `factory-boy==3.3.3` |
| `tests/factory_boy_factories/` | factory_boy, 11 modeli |
| `inventory/migrations/0006_…` | jeden `in_progress` FW na `device` |
| `pytest.ini`, `tests/conftest.py` | pytest, fixture `factories` i `factory_boy_factories` |
| `tests/factories/*` | ręczne fabryki, 11 modeli |
| `tests/test_factories.py` | pytest, ręczny kontur |
| `tests/test_factories_django.py` | ten sam zestaw — Django runner |
| `tests/test_factory_boy_concurrency.py` | równoległe tworzenie, tylko PostgreSQL |

**Przykład — 50 urządzeń, jedna kategoria:**

```python
from tests.factories.category_factory import CategoryFactory
from tests.factories.device_factory import DeviceFactory

category = CategoryFactory().create()
DeviceFactory().create_batch(50, category=category)
```

**Fixture pytest:** `factories[Device].create()` — patrz `tests/conftest.py`.

### Macierz akceptacji T2.2 (2026-12-17)

Ustaw `DB_ENGINE` w `.env` przed każdym przebiegiem. Ręczne fabryki i factory_boy wchodzą w jeden pełny przebieg. Błędów nie było.

| Runner | PostgreSQL | SQLite |
|--------|------------|--------|
| `pytest tests/` | 2506 passed, 44 skipped | 2482 passed, 68 skipped |
| `manage.py test` | 1294 OK, 40 skipped | 1270 OK, 64 skipped |

| | `manage.py test` | `pytest` |
|--|------------------|----------|
| Pełny `tests/` (2026-12-17) | **1270–1294** | **2482–2506** |

Różne liczby testów między runnerami są **zamierzone** (duble fabryk, subtests, dual-engine skip). Na SQLite jest więcej skip: concurrency factory_boy działa tylko na PostgreSQL. Wycinek T2.1 zostaje **398 OK**, skip **46** / **36**.

**Block A zamknięty.** **Kolejny moduł:** **D3** (DRF).

---

## Polecenia testów

| Polecenie | Cel |
|-----------|-----|
| `pip install -r requirements-dev.txt` | stos pytest (T2.2) |
| `pytest tests/ -v --tb=short` | pełny zestaw pytest (macierz T2.2) |
| `python manage.py test -v 2` | pełny Django runner (macierz T2.2) |
| `python manage.py test tests.test_health tests.test_routing -v 2` | tylko D1 |
| `python manage.py test tests.test_device_model -v 2` | wycinek T2.1 |
| `python manage.py test tests.test_normalization -v 2` | normalizacja |
| `pytest tests/test_factories.py -v` | tylko fabryki |
| `python manage.py dbshell` | SQL ręcznie (S1) |

---

## Status programu nauczania

Szczegóły: **[docs/PLAN.pl.md](docs/PLAN.pl.md)**.

| Moduł | Artefakt |
|-------|----------|
| D0–D1.3, T1 | `core`, health, routing, config |
| **D2** | pełna domena `inventory`, `core`, migracje 0001–0006 |
| **T2.1** | `test_device_model`, `test_normalization` (wycinek 398) |
| **S1** | `docs/SQL.*`, dual-engine |
| **T2.2** | fabryki ręczne i factory_boy; macierz 2026-12-17 |

**Block A:** zamknięty. **Kolejny:** D3 (DRF).

---

## Kolejne kroki

| Etap | Treść |
|------|--------|
| **D3** | DRF — serializers, ViewSet |
| D4–D5B | REST, auth, DFU jak w `device_lab` |
| T6 | httpx, Allure |
| D6/T6b | Compose, GHA |

---

## Odnośniki

https://github.com/ANDRZEJSZAMBORSKI/device_inventory_api · https://github.com/ANDRZEJSZAMBORSKI/hp-qa-junior-prep · https://docs.djangoproject.com/en/5.2/