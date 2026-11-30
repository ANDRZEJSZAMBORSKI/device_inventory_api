# Program nauczania: Device Inventory API

**PL** · [RU](PLAN.md) · [EN](PLAN.en.md)

**Wersja:** 2026-11-11  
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
| II | D2, T2, S1 — ORM, Postgres |
| III | D3–D5B, T3–T5 — DRF, domena |
| IV | T6 — httpx, Pydantic, Allure |
| V | D6, T6b — kontenery, GHA |

Szacowany nakład: 200–280 godzin pracy z kodem i dokumentacją.

---

## 4. Blok I — zrealizowane elementy

- **D0:** projekt `config`, zależności, dokumentacja trójjęzyczna.
- **D1:** `core`, endpoint `/health/`, `JsonResponse`, routing `include`.
- **T1:** `tests/test_health.py`, `QueryDict`, Client.

**Zrealizowano:** D1.2 config, D1.3 routing; **D2** (pełna domena `inventory`, `core`, migracje 0001–0005); **T2.1** (`test_device_model`, `test_normalization`, 398 testów); **S1** (`docs/SQL.*`, Postgres acceptance). **Kolejny:** T2.2 pytest-django, potem D3 DRF.

---

## 5. Blok II — D2/T2/S1 (zrealizowane)

- App `inventory` (pełna domena), `core` (normalizacja), `DeviceStatus`, autogeneracja `device_id`, migracje do `0005`.
- `DB_ENGINE` sqlite/postgresql, dual-engine testy: **398 OK** (skip 46 / 36).
- **S1:** `docs/SQL.md` (+ EN, PL), dwa zielone przebiegi na Postgres.

## 6. Blok II–V (plan)

T2.2 pytest-django; D3–D5B REST i DFU; T6 httpx; D6 Compose; T6b Actions.

---

## 6. Artefakty

README/PLAN (RU/EN/PL), `docs/API.md`, `docs/SQL.md`, `docker-compose.yml`, workflow CI, Allure.

---

## 7. Metodyka

Wersjonowanie w Git; aktualizacja dokumentacji po każdym bloku; regresja testami.

---

## 8. Literatura

Dokumentacja Django 5.2, DRF, PostgreSQL.
