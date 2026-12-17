# Program nauczania: Device Inventory API

**PL** · [RU](PLAN.md) · [EN](PLAN.en.md)

**Wersja:** 2026-12-17  
**Repozytorium:** https://github.com/ANDRZEJSZAMBORSKI/device_inventory_api  
**Praktykum wstępne:** https://github.com/ANDRZEJSZAMBORSKI/hp-qa-junior-prep (`device_lab`)

---

## 0. Status repozytorium (portfolio, 2026-12-17)

| Moduł | Status |
|-------|--------|
| D0–D1.3, T1 | zrealizowane |
| D2 | pełna domena, migracje **0001–0006** |
| T2.1, S1 | zrealizowane (wycinek 398 OK + `docs/SQL.*`) |
| **T2.2** | **zrealizowane** (fabryki ręczne i factory_boy, duble runnerów, concurrency na PG) |
| D3–D6 | plan |

**Block A zamknięty.** Kolejny: **D3** (DRF).

| Runner | PostgreSQL | SQLite |
|--------|------------|--------|
| `pytest tests/` | 2506 passed, 44 skipped | 2482 passed, 68 skipped |
| `manage.py test` | 1294 OK, 40 skipped | 1270 OK, 64 skipped |

Commity: `0ba475a`, `1bd36d1`, `18ee7c0`.

---

## 1. Cele programu

Pełny cykl usługi webowej Django: HTTP, schemat danych, PostgreSQL, DRF, testy warstwowe, Docker Compose, GitHub Actions. Domena: **inwentaryzacja urządzeń** (online/offline, heartbeat, DFU), zgodna ze specyfikacją mock `device_lab`.

---

## 2. Efekty uczenia się

MTV i cykl żądania; urlconf modułowy; views i JSON; ORM i SQL; Client i APITestCase; REST i auth; scenariusze DFU; httpx/Allure; Compose i CI.

---

## 3. Struktura

| Blok | Moduły |
|------|--------|
| I | D0, D1, T1 — infrastruktura, HTTP, Client |
| II | D2, T2.1, S1, **T2.2** — ORM, Postgres, pytest-django, fabryki |
| III | D3–D5B, T3–T5 — DRF, domena |
| IV | T6 — httpx, Pydantic, Allure |
| V | D6, T6b — kontenery, GHA |

Szacowany nakład: 200–280 godzin pracy z kodem i dokumentacją.

---

## 4. Blok I — zrealizowane elementy

- **D0:** projekt `config`, zależności, dokumentacja trójjęzyczna.
- **D1:** `core`, endpoint `/health/`, `JsonResponse`, routing `include`.
- **T1:** `tests/test_health.py`, `QueryDict`, Client.
- **D1.2 / D1.3:** config z `.env`, nazwane trasy, `test_routing`.

**Zrealizowano:** **D2** (pełna domena `inventory`, `core`, migracje 0001–0006); **T2.1** (`test_device_model`, `test_normalization`, wycinek 398 testów); **S1** (`docs/SQL.*`, dual-engine); **T2.2** (fabryki ręczne i factory_boy, 2026-12-17). **Block A zamknięty.** **Kolejny:** D3 (DRF).

---

## 5. Blok II — D2 / T2 / S1 / T2.2

- App `inventory` (pełna domena), `core` (normalizacja), `DeviceStatus`, autogeneracja `device_id`, migracje do `0006` (w tym `0006` — unikalny `in_progress` FW na device).
- `DB_ENGINE` sqlite/postgresql; wycinek T2.1: **398 OK** (skip 46 / 36).
- **S1:** `docs/SQL.md` (+ EN, PL), SQL ↔ ORM, transakcje.
- **T2.2:** ręczne `tests/factories/` i factory_boy w `tests/factory_boy_factories/` (11 modeli); fixture `factory_boy_factories`; pytest i `TestCase`; `test_factory_boy_concurrency.py` tylko na PostgreSQL; `factory-boy==3.3.3`.

### Macierz akceptacji T2.2 (2026-12-17)

| Runner | PostgreSQL | SQLite |
|--------|------------|--------|
| `pytest tests/` | 2506 passed, 44 skipped | 2482 passed, 68 skipped |
| `manage.py test` | 1294 OK, 40 skipped | 1270 OK, 64 skipped |

---

## 6. Blok III–V (plan)

D3–D5B REST i DFU; T6 httpx; D6 Compose; T6b Actions.

---

## 7. Artefakty

README/PLAN (RU/EN/PL), `docs/API.md`, `docs/SQL.md`, `docker-compose.yml`, workflow CI, Allure.

---

## 8. Metodyka

Wersjonowanie w Git; aktualizacja dokumentacji po każdym bloku; regresja: `manage.py test`, pytest, CI.

---

## 9. Literatura

Dokumentacja Django 5.2, DRF, PostgreSQL.

---

## 10. Chronologia repozytorium

| Rewizja | Zawartość |
|---------|-----------|
| bootstrap | D0 |
| http-d1 | D1/T1 |
| orm-d2 | pełna domena `inventory`, migracje 0001–0006 |
| orm-t2.1 | test_device_model, test_normalization (wycinek 398) |
| s1-postgres | docs/SQL.* |
| t2.2-factories-pytest | fabryki ręczne, factory_boy (2026-12-17) |
| planned | D3 DRF, … |