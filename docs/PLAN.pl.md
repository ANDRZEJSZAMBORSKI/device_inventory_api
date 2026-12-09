# Program nauczania: Device Inventory API

**PL** · [RU](PLAN.md) · [EN](PLAN.en.md)

**Wersja:** 2026-12-09  
**Repozytorium:** https://github.com/ANDRZEJSZAMBORSKI/device_inventory_api  
**Praktykum wstępne:** https://github.com/ANDRZEJSZAMBORSKI/hp-qa-junior-prep (`device_lab`)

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
| II | D2, T2, S1 — ORM, pytest-django, Postgres |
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

**Zrealizowano:** **D2** (pełna domena `inventory`, `core`, migracje 0001–0005); **T2.1** (`test_device_model`, `test_normalization`, wycinek 398 testów); **S1** (`docs/SQL.*`, dual-engine); **T2.2** (fabryki, pytest-django, 2026-12-09). **Block A zamknięty.** **Kolejny:** D3 (DRF).

---

## 5. Blok II — D2 / T2 / S1 / T2.2

- App `inventory` (pełna domena), `core` (normalizacja), `DeviceStatus`, autogeneracja `device_id`, migracje do `0005`.
- `DB_ENGINE` sqlite/postgresql; wycinek T2.1: **398 OK** (skip 46 / 36).
- **S1:** `docs/SQL.md` (+ EN, PL), SQL ↔ ORM, transakcje.
- **T2.2:** `tests/factories/`, `conftest.py`, `requirements-dev.txt`, `pytest.ini`; fabryki ręczne (`BaseFactory`), `create_batch`; regressja dwoma runnerami.

### Macierz akceptacji T2.2 (2026-12-09)

| Runner | PostgreSQL | SQLite |
|--------|------------|--------|
| `pytest tests/` | 1223 passed, 44 skipped | 1213 passed, 54 skipped |
| `manage.py test` | 821 OK, 40 skipped | 821 OK, 50 skipped |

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
| orm-d2 | pełna domena `inventory`, migracje 0001–0005 |
| orm-t2.1 | test_device_model, test_normalization (wycinek 398) |
| s1-postgres | docs/SQL.* |
| t2.2-factories-pytest | fabryki, pytest-django (2026-12-09) |
| planned | D3 DRF, … |