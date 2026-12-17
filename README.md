# Device Inventory API

**RU** · [EN](README.en.md) · [PL](README.pl.md)

<!-- readme-preamble -->

**Device Inventory API** — учебно-производственный репозиторий полного цикла разработки веб-сервиса на **Django**: HTTP-слой, персистентность (SQLite → PostgreSQL), **Django REST Framework**, доменная модель инвентаризации устройств, автоматизированное тестирование, контейнеризация и непрерывная интеграция. Проект логически продолжает [`hp-qa-junior-prep`](https://github.com/ANDRZEJSZAMBORSKI/hp-qa-junior-prep): mock-слой `device_lab` здесь реализуется как **реальный backend** с той же предметной областью (состояния устройств, heartbeat, обновление прошивки).

Документ одновременно **эксплуатационная инструкция** (команды, структура, тесты) и **учебное пособие по архитектуре Django** с привязкой к исходному коду. Три языка: **RU** (этот файл), [EN](README.en.md), [PL](README.pl.md). Детальный учебный план курса: [docs/PLAN.md](docs/PLAN.md).

## Снимок репозитория (портфолио)

**Ревизия:** 2026-12-17 · **Block A:** закрыт (D0–D2, T1–T2.2, S1) · **Следующий этап:** **D3** (Django REST Framework)

| Область | Реализовано в `main` |
|---------|----------------------|
| **HTTP (D1, T1)** | `core/`, `GET /health/`, `GET /version/`, `django.test.Client`, `tests/test_health.py`, `tests/test_routing.py` |
| **Конфигурация (D1.2–D1.3)** | `python-dotenv`, `SECRET_KEY` / `DEBUG` / `ALLOWED_HOSTS`, именованные URL, `reverse` / `resolve` |
| **Домен (D2)** | app `inventory` — справочники, `Device`, `Assignment`, `FirmwareUpdate`, история; `core` — нормализация текста |
| **Миграции `inventory`** | **0001–0006** (схема, `DeviceCounter`, `normalize_text` + триггеры на PostgreSQL, ограничение DFU `in_progress`) |
| **ORM и SQL (T2.1, S1)** | `tests/test_device_model.py`, `tests/test_normalization.py`, **`docs/SQL.md`** (+ EN, PL), переключатель `DB_ENGINE` |
| **Фабрики и pytest (T2.2)** | два контура: ручные `tests/factories/` и **factory_boy** в `tests/factory_boy_factories/` (11 моделей); fixture `factory_boy_factories`; pytest и `TestCase` на оба контура; concurrency factory_boy — PostgreSQL |

### Регрессия (2026-12-17, перед прогоном задайте `DB_ENGINE` в `.env`)

| Раннер | PostgreSQL | SQLite |
|--------|------------|--------|
| `pytest tests/` | **2506** passed, 44 skipped | **2482** passed, 68 skipped |
| `python manage.py test` | **1294** OK, 40 skipped | **1270** OK, 64 skipped |

Срез **T2.1** (только `test_device_model` + `test_normalization`): **398 OK**, skip **46** (sqlite) / **36** (postgresql). Числа полного контура выше — за счёт фабрик, parametrized/subtests и dual-engine skip; это ожидаемо.

Опорные коммиты: `0ba475a` (ограничение DFU + миграция 0006), `1bd36d1` (фабрики, pytest), `18ee7c0` (документация T2.2).

---

### Назначение системы

| Компонент | Роль |
|-----------|------|
| **Django (MTV)** | Маршрутизация HTTP, views, ORM, административный слой |
| **PostgreSQL** | Производственное хранилище после модуля персистентности |
| **DRF** | REST API, сериализация, аутентификация, пагинация |
| **Тестовый контур** | `django.test.Client`, `APITestCase`, `pytest-django`, внешний **httpx** |
| **Инфраструктура** | Docker Compose (приложение + БД), GitHub Actions |

### Связь с hp-qa-junior-prep

| Mock / automation (hp-qa) | Backend (этот репозиторий) |
|---------------------------|----------------------------|
| `InMemoryInventory`, `MockTransport` | ORM + транзакции Postgres |
| Pydantic `Device`, FSM состояний | DRF serializers + бизнес-правила |
| `tests/device_lab/` | `tests/api/`, интеграционный слой httpx |
| Compose, MockServer, GHA | Compose web+db, workflow pytest |

### Требования к окружению

| Компонент | Версия / примечание |
|-----------|---------------------|
| Python | ≥ 3.11 |
| Django | 5.2.x (см. `requirements.txt`) |
| Git | история изменений и CI |
| Docker Desktop | модуль контейнеризации (поздний этап) |
| PostgreSQL | модуль SQL/ORM (контейнер или локальный инстанс) |

### Карта документации

| Раздел README | Содержание | Код |
|---------------|------------|-----|
| [Быстрый старт](#быстрый-старт) | venv, check, migrate, runserver, тесты | корень репозитория |
| [Структура](#структура-репозитория) | пакеты `config`, `core`, каталог `tests` | — |
| [Модуль D1 — HTTP и MTV](#модуль-d1--http-слой-и-mtv) | `HttpRequest`, `JsonResponse`, маршруты | `core/views.py`, `core/urls.py` |
| [Эндпоинт /health/](#контракт-get-health) | диагностический JSON | `core/views.py` |
| [Тестирование Client](#тестирование-djangotestclient) | in-process HTTP без сокета | `tests/test_health.py` |
| [Модуль D1.2 — конфигурация](#модуль-d12--конфигурация-и-12-factor) | `.env`, секреты, `ALLOWED_HOSTS` | `config/settings.py` |
| [Модуль D1.3 — маршрутизация](#модуль-d13--именованные-url-reverse-resolve) | `name=`, `reverse`, 404 | `core/urls.py`, `tests/test_routing.py` |
| [Конфигурация БД](#конфигурация-бд-db_engine) | SQLite / PostgreSQL, `DB_ENGINE` | `config/settings.py`, `.env.example` |
| [Модуль D2 — ORM и домен](#модуль-d2--orm-и-модель-device) | модели, миграции, нормализация | `inventory/`, `core/` |
| [Модуль T2 — тесты ORM](#модуль-t21--тестирование-orm) | `TestCase`, транзакции, dual-engine | `tests/test_device_model.py`, `tests/test_normalization.py` |
| [Модуль S1 — PostgreSQL](#модуль-s1--postgresql-и-sql--orm) | SQL ↔ ORM, два движка, acceptance | `docs/SQL.md` |
| [Модуль T2.2 — pytest и фабрики](#модуль-t22--pytest-django-и-фабрики-данных) | `pytest-django`, `conftest`, фабрики | `tests/factories/`, `requirements-dev.txt` |
| [Снимок репозитория](#снимок-репозитория-портфолио) | Block A, матрица тестов, миграции 0001–0006 | — |
| [Учебный план](#учебная-программа) | полная программа курса | `docs/PLAN.md` |

### Содержание

1. [Снимок репозитория (портфолио)](#снимок-репозитория-портфолио)
2. [Быстрый старт](#быстрый-старт)
3. [Структура репозитория](#структура-репозитория)
4. [Модуль D1 — HTTP-слой и MTV](#модуль-d1--http-слой-и-mtv)
5. [Контракт GET /health/](#контракт-get-health)
6. [Маршрутизация URL](#маршрутизация-url)
7. [Тестирование django.test.Client](#тестирование-djangotestclient)
8. [Модуль D1.2 — конфигурация и 12-factor](#модуль-d12--конфигурация-и-12-factor)
9. [Модуль D1.3 — именованные URL](#модуль-d13--именованные-url-reverse-resolve)
10. [Контракт GET /version/](#контракт-get-version)
11. [Конфигурация БД](#конфигурация-бд-db_engine)
12. [Модуль D2 — ORM и модель Device](#модуль-d2--orm-и-модель-device)
13. [Модуль T2.1 — тестирование ORM](#модуль-t21--тестирование-orm)
14. [Модуль S1 — PostgreSQL и SQL ↔ ORM](#модуль-s1--postgresql-и-sql--orm)
15. [Модуль T2.2 — pytest-django и фабрики данных](#модуль-t22--pytest-django-и-фабрики-данных)
16. [Команды тестирования](#команды-тестирования)
17. [Учебная программа](#учебная-программа)
18. [Дальнейшее развитие](#дальнейшее-развитие)

---

## Быстрый старт

```bash
cd /d/pyton_2/git/device_inventory_api
source .venv/Scripts/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt   # pytest / pytest-django (модуль T2.2)

cp .env.example .env
# Заполните DJANGO_SECRET_KEY и DB_ENGINE (см. разделы «Конфигурация» и «БД»)

python manage.py check
python manage.py migrate
python manage.py runserver
```

Проверка API:

```bash
curl -s http://127.0.0.1:8000/health/ | head
```

Полный набор Django-тестов (SQLite, быстрый dev-прогон):

```bash
python manage.py test -v 2
```

Полный набор pytest (тот же каталог `tests/`, нужен `requirements-dev.txt`):

```bash
pytest tests/ -v --tb=short
```

Ожидание для **полного** контура после модуля **T2.2** — см. [матрицу acceptance T2.2](#матрица-acceptance-t22-2026-12-17). Срез **T2.1** (только ORM и нормализация): `tests.test_device_model` + `tests.test_normalization` — **398 OK**, skip **46** (sqlite) / **36** (postgresql); см. [модуль S1](#модуль-s1--postgresql-и-sql--orm).

Проверка модели в shell (после `migrate`):

```bash
python manage.py shell -c "from inventory.models import Device; d=Device.objects.create(category=category); print(d.device_id, d.state)"
```

Проверка маршрутов в shell:

```bash
python manage.py shell -c "from django.urls import reverse; print(reverse('health'), reverse('version'))"
```

Без файла `.env` и `DJANGO_SECRET_KEY` проект **не стартует** (`ValueError` в `settings.py`) — намеренная защита от запуска без секретов.

---

## Структура репозитория

```text
device_inventory_api/
  config/                 # настройки проекта, корневой urlconf, WSGI/ASGI
  core/                   # HTTP: health, version; BaseModel; нормализация (SQLite path)
    normalization.py
    managers.py / querysets.py
    sqlite_functions.py / sqlite_triggers.py
  inventory/              # домен инвентаризации (модуль D2)
    models.py             # Device, справочники, Assignment, DFU, история, …
    migrations/           # 0001 … 0006 (PG normalize_text + триггеры + FW constraint)
  tests/                  # проектные тесты (вне startapp)
    test_health.py        # D1 / T1
    test_routing.py       # D1.3
    test_device_model.py  # D2 / T2: ORM, транзакции, полный домен
    test_normalization.py # нормализация ORM/SQL/triggers (dual-engine)
    test_factories.py     # T2.2: pytest, ручные фабрики
    test_factories_django.py  # T2.2: те же сценарии через TestCase
    test_*_factory.py     # T2.2: pytest, factory_boy
    test_*_factory_django.py  # T2.2: factory_boy через TestCase
    test_factory_boy_concurrency.py  # T2.2: параллельное создание, PostgreSQL
    conftest.py           # fixtures: factories и factory_boy_factories
    factories/            # ручные фабрики
    factory_boy_factories/  # factory_boy, 11 моделей
      base.py
      *_factory.py
  .env.example            # шаблон env (копия → .env локально)
  docs/
    PLAN.md               # учебная программа (RU/EN/PL)
    SQL.md                # модуль S1: SQL ↔ ORM (RU/EN/PL)
  manage.py
  requirements.txt
  requirements-dev.txt    # pytest, pytest-django, factory-boy (T2.2)
  pytest.ini
  README.md
```

Пакет **`config`** — точка конфигурации Django (`settings`, `urls`, `wsgi`, `asgi`). Пакет **`core`** — первая прикладная app с HTTP views. Каталог **`tests`** — единая точка регрессии на уровне проекта.

---

## Модуль D1 — HTTP-слой и MTV

### Архитектура MTV

**MTV** (Model – Template – View) — организационная модель Django:

| Слой | Ответственность | В текущей ревизии |
|------|-----------------|-------------------|
| **Model** | Схема данных, ORM, бизнес-инварианты у данных | `inventory.Device`; встроенные apps (`auth`, …) |
| **Template** | Представление (HTML и др.) | не используется |
| **View** | Обработка `HttpRequest`, выбор ответа | `core.views.health`, `core.views.version` |

Поток обработки GET `/health/`:

```mermaid
sequenceDiagram
  participant C as Client / TestClient
  participant U as URL resolver
  participant M as Middleware chain
  participant V as health view
  participant R as JsonResponse

  C->>M: HTTP GET /health/
  M->>U: resolve path
  U->>V: views.health(request)
  V->>R: JSON body
  R->>C: HttpResponse
```

### HttpRequest

View получает объект **`HttpRequest`**: метод, путь, `GET`/`POST` (`QueryDict`), тело, заголовки, `META`, пользователь, сессия. Диагностический эндпоинт `/health/` сериализует срез этих атрибутов в JSON для наблюдаемости при разработке и в тестах.

### JsonResponse vs DRF

**`JsonResponse`** достаточен для детерминированного JSON и учебной диагностики. **Django REST Framework** подключается на этапе CRUD API: serializers, validation, auth, browsable API, routers.

---

## Контракт GET /health/

| Элемент | Значение |
|---------|----------|
| Метод | `GET` |
| Путь | `/health/` |
| Имя маршрута | `health` (`reverse("health")`) |
| Статус | `200` |
| Content-Type | `application/json` |
| Заголовок ответа | `X-API-Version: 1.0` |
| Тело | JSON: поле `status: "ok"` + структурированное отражение `request`, `GET`, `POST`, `headers`, `META`, `user`, `session`, … |

Повторяющиеся query-параметры отражаются списками в `GET` (семантика `QueryDict.getlist`). Эндпоинт предназначен для **среды разработки и тестов**; в production health обычно минимизируют до `{"status":"ok"}` без раскрытия метаданных запроса.

Пример (сокращённо):

```json
{
    "status": "ok",
    "request": {
        "method": "GET",
        "path": "/health/",
        "path_info": "/health/",
        "scheme": "http"
    },
    "GET": {},
    "user": {
        "is_authenticated": false,
        "is_anonymous": true
    }
}
```

Реализация: `core/views.py`, функция `health`.

---

## Маршрутизация URL

**Корень** (`config/urls.py`):

```text
admin/  → django.contrib.admin
''      → include("core.urls")
```

**Приложение** (`core/urls.py`):

```text
health/  → views.health  (name="health")
version/ → views.version (name="version")
```

`include()` делегирует разбор остатка пути дочернему `urlpatterns`, сохраняя модульность: каждое приложение владеет своими маршрутами. Префикс `api/` в будущем вынесет REST под единый namespace без изменения views внутри apps.

### Именованные маршруты и стабильные ссылки

Параметр **`name`** в `path()` регистрирует логическое имя маршрута в пространстве имён Django. **`reverse("health")`** возвращает актуальный путь (`/health/`); при смене шаблона URL (например, на `system/health/`) обновляется одна запись в `urlpatterns`, а не все вхождения строки в коде, тестах и шаблонах.

**`resolve(path)`** выполняет обратную операцию: по пути находит `url_name`, шаблон `route` и callable view — используется в тестах для проверки связи маршрут ↔ view.

Синтаксис **`path()`** (Django 2+) опирается на конвертеры (`int`, `slug`, `uuid`); устаревший **`url(regex=...)`** требовал регулярных выражений и был менее читаем.

---

## Тестирование django.test.Client

**`django.test.Client`** выполняет полный внутренний цикл Django (middleware, resolver, view) **без** TCP-сервера. Это не mock view: вызывается тот же код, что и под WSGI.

| Критерий | `django.test.Client` | `httpx` (внешний клиент) |
|----------|----------------------|---------------------------|
| Транспорт | in-process WSGI | HTTP по сети |
| Сервер | не нужен | `runserver` / `live_server` / Compose |
| Типичное применение | unit/integration view layer | контрактное и E2E тестирование |
| Middleware | да | да (через реальный сервер) |

Файл **`tests/test_health.py`** проверяет:

- базовый GET без query string;
- query-параметры и повторяющиеся ключи;
- поведение `QueryDict` (`get`, `getlist`, immutability, `copy`, `mutable=True`);
- заголовки ответа и структуру JSON.

Запуск:

```bash
python manage.py test tests.test_health
```

Тестовая БД создаётся автоматически (`TestCase`); для текущих тестов персистентность не задействована, но механизм изоляции уже активен.

---

## Модуль D1.2 — конфигурация и 12-factor

### Принцип III (Config)

Конфигурация **отделена от кода**: одни и те же артефакты Git работают в development, test и production; различаются только значения окружения. Секреты и флаги среды **не коммитятся**.

### Загрузка переменных

В `config/settings.py` сразу после `BASE_DIR`:

```python
load_dotenv(BASE_DIR / ".env")
```

Явный путь к файлу в корне репозитория исключает неоднозначность рабочей директории. Точка загрузки — **settings**, а не `manage.py`, потому что приложение поднимается также через **WSGI/ASGI** (Gunicorn, Uvicorn). Если `.env` отсутствует, `load_dotenv` не падает, но без `DJANGO_SECRET_KEY` инициализация останавливается на `ValueError`.

### Переменные окружения

| Переменная | Назначение | Пример |
|------------|------------|--------|
| `DJANGO_SECRET_KEY` | подпись сессий, CSRF, криптография Django | длинная случайная строка |
| `DJANGO_DEBUG` | отладка: `1` или `TRUE` → `DEBUG=True`, иначе `False` | `1` (локально), `0` (prod) |
| `DJANGO_ALLOWED_HOSTS` | разрешённые значения HTTP-заголовка `Host` (без схемы и порта) | `127.0.0.1,localhost` |

Шаблон: **`.env.example`** (в git). Локальные значения: **`.env`** (в `.gitignore`).

Генерация ключа:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

### `DEBUG` и `ALLOWED_HOSTS`

При **`DEBUG=True`** Django может показать диагностическую страницу с traceback и контекстом запроса — недопустимо в production. **`ALLOWED_HOSTS`** ограничивает поддельные `Host` (в т.ч. при проксировании через nginx); для `runserver` на `127.0.0.1:8000` в списке достаточно `127.0.0.1`.

### Реализация в коде

- `SECRET_KEY` — обязателен, иначе `raise ValueError`.
- `DEBUG` — явная проверка строки (`1` / `TRUE`).
- `ALLOWED_HOSTS` — split по запятой с `strip`; пустое значение → `[]`.

Файл: `config/settings.py`.

### CI (перспектива)

В GitHub Actions те же имена переменных задаются через **secrets / workflow env**, без файла `.env` в репозитории (модуль T6b).

---

## Модуль D1.3 — именованные URL, reverse, resolve

### Цель модуля

Закрепить **декларативную маршрутизацию**: имена маршрутов, генерация URL в коде и тестах, обработка отсутствующих путей и неверных имён.

### Паттерны

| API | Назначение |
|-----|------------|
| `path(..., name="...")` | регистрация имени маршрута |
| `reverse(name)` | URL по имени; при ошибке — **`NoReverseMatch`** |
| `resolve(path)` | match по HTTP-пути; при ошибке — **`Resolver404`** |
| `Client.get(unknown)` | HTTP **404 Not Found** (стандартная страница Django) |

Три уровня ошибки **не эквивалентны**: `reverse` не ходит в сеть; 404 — ответ приложения на HTTP-запрос.

### Тестовый контур

Файл **`tests/test_routing.py`**:

- `reverse("health")` / `reverse("version")` и согласованность с `client.get`;
- **`resolve`**: `url_name`, `func`, `route`;
- 404 для несуществующего пути;
- `NoReverseMatch` для неверного аргумента `reverse` (имя, не путь).

### DoD модуля

- Именованные маршруты `health`, `version`.
- Регрессия маршрутизации и совместимость с `tests.test_health`.

---

## Контракт GET /version/

| Элемент | Значение |
|---------|----------|
| Метод | `GET` |
| Путь | `/version/` |
| Имя | `version` |
| Статус | `200` |
| Тело JSON | `{"api": "device-inventory", "module": "core"}` |

Учебный эндпоинт метаданных API; в production позже сменится или объединится со схемой OpenAPI (модуль D5).

Реализация: `core/views.py`, функция `version`.

---

## Конфигурация БД (`DB_ENGINE`)

Персистентность выбирается **явно** через переменную окружения (без «магии» в коде приложений).

| `DB_ENGINE` | Движок | Типичное использование |
|-------------|--------|-------------------------|
| `sqlite` | `django.db.backends.sqlite3` | локальная разработка, быстрые тесты ORM |
| `postgresql` | `django.db.backends.postgresql` | модуль S1, транзакции, блокировки, прод-профиль |

Обязательные переменные (см. **`.env.example`**):

| Переменная | Роль |
|------------|------|
| `DB_ENGINE` | `sqlite` или `postgresql` (иначе `ValueError` при старте) |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | подключение Postgres при `DB_ENGINE=postgresql` |

Для SQLite в настройках заданы:

- **`OPTIONS.transaction_mode: IMMEDIATE`** — согласованность с учебными сценариями конкурентной записи;
- **`TEST.NAME`** — отдельный файл тестовой БД (`test_db.sqlite3`), не смешивается с dev `db.sqlite3`.

Зависимость **`psycopg`** (v3) указана в `requirements.txt` для PostgreSQL.

```bash
python manage.py migrate    # inventory.0001 … 0006
python manage.py dbshell    # psql / sqlite3 — по выбранному движку
```

Подробные запросы, JOIN, транзакции и матрица skip: **[docs/SQL.md](docs/SQL.md)** (EN/PL: `docs/SQL.en.md`, `docs/SQL.pl.md`).

---

## Модуль D2 — ORM и модель `Device`

### Цель модуля

Закрепить **Django Model** как слой персистентности домена **device inventory**: схема таблицы, миграции, ORM-запросы, согласование полей с mock **`device_lab`** из hp-qa-junior-prep.

### Pydantic vs Django (граница ответственности)

| Аспект | `device_lab.Device` (Pydantic) | `inventory.Device` (Django) |
|--------|--------------------------------|-----------------------------|
| Назначение | валидация dict/JSON → Python-объект in-memory | строка в БД + ORM |
| Сохранение | нет | `save()`, `QuerySet`, миграции |
| Состояния | `DeviceState` (StrEnum) | `DeviceStatus` (`TextChoices`), в БД — строка |
| Идентификатор | передаётся при `register(device_id)` | **автоген** `device-NNN` в `save()` (учебное отличие; в D5B зафиксируем API) |

### Приложение `inventory`

Домен вынесен из `core`: HTTP-диагностика остаётся в `core`, **инвентарь устройств** — в `inventory`.

Префикс URL **`/inventory/`** зарезервирован в `config/urls.py` (`include("inventory.urls")`); маршруты REST появятся в блоке D3–D5.

### Схема модели

| Поле | Тип ORM | Семантика |
|------|---------|-----------|
| `device_id` | `CharField`, **PK**, `editable=False` | бизнес-id вида `device-001` |
| `firmware_version` | `CharField`, default `"1.0.0"` | как в mock после `register` |
| `category` | `ForeignKey` → `Category` | обязательная классификация устройства |
| `manufacturer` | `ForeignKey` → `Manufacturer`, nullable | опционально |
| `state` | `CharField` + `choices` | `online`, `offline`, `dfu_in_progress`, `under_maintenance`, `retired` |
| `last_seen_at` | `DateTimeField`, `null=True` | до heartbeat — `None` |
| `created_at` / `updated_at` | `auto_now_add` / `auto_now` | аудит |

**`DeviceStatus`** (`models.TextChoices`) — единый набор допустимых значений в коде; в PostgreSQL поле остаётся `VARCHAR` (строгость на уровне БД — опционально `CheckConstraint` в S1).

**`Meta.ordering`** — сортировка по числовой части id (`device-998` … `device-1001`), не лексикографически по строке.

### Генерация `device_id` в `save()`

При создании без заданного PK логика внутри **`transaction.atomic()`**:

```text
SQLite:
  max(число из device_id) + 1  →  device-{NNN} с динамической шириной (001, 1000, …)

PostgreSQL:
  DeviceCounter (pk=1) + select_for_update  →  next_value  →  device-{NNN}
```

Вспомогательная модель **`DeviceCounter`** и data-миграция `0002_create_device_counter` обеспечивают счётчик на Postgres. Учебный **`DeviceQuerySet.ordered_by_device_number()`** демонстрирует явную аннотацию сортировки (queryset-level; `Meta.ordering` — default для `Device.objects.all()`).

### Миграции

| Файл | Содержание |
|------|------------|
| `0001_initial` | полная схема домена (`Device`, справочники, операции, история) + `DeviceCounter` |
| `0002_create_device_counter` | `RunPython`: seed `DeviceCounter` pk=1 |
| `0003_create_normalize_text_function` | PostgreSQL: функция `normalize_text(TEXT)` |
| `0004_normalize_text_trigger` | PostgreSQL: триггеры нормализации (первый набор таблиц) |
| `0005_normalize_text_trigger_all_models` | PostgreSQL: триггеры на остальных моделях `inventory` |
| `0006_firmwareupdate_unique_in_progress_firmware_update_per_device` | частичный уникальный индекс: не более одного `FirmwareUpdate` со статусом `in_progress` на одно `device` (SQLite и PostgreSQL) |

На **SQLite** эквивалент нормализации в БД подключается через `core.apps` (`sqlite_functions`, `sqlite_triggers`), не через миграции `0003`–`0005`.

Команды: `makemigrations inventory`, `migrate`.

### DoD модуля D2

- App `inventory`, миграции **0001–0006**, поля совпадают с device_lab по значениям `state`;
- автогенерация id, дефолт `offline` + `1.0.0`;
- переключатель `DB_ENGINE`, `psycopg` в зависимостях.

---

## Модуль T2.1 — тестирование ORM

Файлы **`tests/test_device_model.py`** и **`tests/test_normalization.py`** — регрессия домена D2, **транзакций** и **нормализации** (ORM + SQL/triggers, dual-engine).

### Уровни тестов

| Класс Django | Назначение в проекте |
|--------------|----------------------|
| **`TestCase`** | быстрые ORM-тесты: дефолты, `IntegrityError`, filter, `setUpTestData`, ordering |
| **`TransactionTestCase`** | реальные commit, потоки, `select_for_update`, isolation, savepoints |

При `python manage.py test` Django создаёт **отдельную тестовую БД**, применяет миграции и **не портит** dev `db.sqlite3`.

### Покрытие (обзор)

| Группа | Примеры проверок |
|--------|------------------|
| **DeviceModelTest** | последовательные id, `device-1000`, duplicate PK, aware `last_seen_at`, `__str__` |
| **DeviceSharedDataTest** | `setUpTestData`, filter по `state` |
| **DeviceConcurrencyTest** | 5 потоков, уникальные id (SQLite) |
| **DeviceIsolationTest** / **SkipLocked** / **Deadlock** | уровни изоляции, `F()`, `NOWAIT`, `SKIP LOCKED` — **только PostgreSQL** |
| **DeviceAtomicSavepointTest** | вложенные `atomic`, откат savepoint |
| **Serialization retry** | `SerializationFailure`, декоратор retry — Postgres |

**Dual-engine:** тесты с `skipTest` при «чужом» движке — **намеренно**. Цель — **398 OK** на каждом `DB_ENGINE`, не ноль skip на одном движке.

| `DB_ENGINE` | Ожидание (2026-11-30) |
|-------------|------------------------|
| `sqlite` | 398 OK, **skipped=46** (PostgreSQL-only) |
| `postgresql` | 398 OK, **skipped=36** (SQLite-only) |

### Согласованность с T1

Минимальный пакет HTTP (без полного D2):

```bash
python manage.py test tests.test_health tests.test_routing -v 2
```

Полный suite — `python manage.py test -v 2` (см. S1).

---

## Модуль S1 — PostgreSQL и SQL ↔ ORM

### Цель модуля

Закрепить **производственный профиль** персистентности: реальный PostgreSQL, ручной SQL, соответствие **SQL ↔ Django ORM**, транзакции и блокировки, объекты БД из миграций (`normalize_text`, триггеры).

### Артефакты

| Артефакт | Назначение |
|----------|------------|
| `docs/SQL.md` (+ EN, PL) | SELECT/JOIN/GROUP BY, транзакции, `DeviceCounter`, нормализация, матрица тестов |
| `.env` + `DB_ENGINE=postgresql` | подключение к Postgres |
| Два стабильных прогона `manage.py test` | acceptance S1 |

### Настройка Postgres (кратко)

1. Создать роль/БД (пример имён — в `.env.example`).
2. В `.env`: `DB_ENGINE=postgresql`, заполнить `DB_*`.
3. `python manage.py migrate`
4. `python manage.py test -v 2` — для **полного** контура см. [матрицу T2.2](#матрица-acceptance-t22-2026-12-17); срез S1/T2.1 (ORM+SQL): **398 OK**, skip **36** (postgresql) / **46** (sqlite).

Учебный конспект с примерами запросов: **[docs/SQL.md](docs/SQL.md)**.

### DoD модуля S1 (репозиторий)

- Документация SQL на трёх языках;
- зелёный полный test suite на SQLite и PostgreSQL;
- README/PLAN отражают dual-engine skip-стратегию.

Модуль **T2.2** завершает **Block A** (см. следующий раздел).

---

## Модуль T2.2 — pytest-django и фабрики данных

### Цель модуля

Рядом с **`python manage.py test`** поднять контур **pytest-django**, ввести фабрики данных для домена `inventory` и зафиксировать регрессию на **SQLite** и **PostgreSQL**.

- **Ручной контур:** `tests/factories/` — свои классы `BaseFactory` (`create`, `create_batch`).
- **factory_boy:** `tests/factory_boy_factories/` — `DjangoModelFactory` на те же 11 моделей, свой `_create` с подготовкой полей и повтором при `IntegrityError`. Fixture `factory_boy_factories` в `tests/conftest.py`.
- **Два раннера:** сценарии factory_boy есть и в pytest (`test_*_factory.py`), и в `TestCase` (`test_*_factory_django.py`). Ручной контур по-прежнему в `test_factories.py` / `test_factories_django.py`.
- **PostgreSQL:** `tests/test_factory_boy_concurrency.py` — параллельное создание через factory_boy. На SQLite эти тесты пропускаются.

### Артефакты

| Артефакт | Назначение |
|----------|------------|
| `requirements-dev.txt` | `pytest`, `pytest-django`, `factory-boy==3.3.3` |
| `tests/factory_boy_factories/` | factory_boy для 11 моделей домена |
| `tests/conftest.py` | fixtures `factories` (ручные) и `factory_boy_factories` |
| `tests/test_factory_boy_concurrency.py` | параллельное создание, только PostgreSQL |
| `inventory/migrations/0006_…` | ограничение «один `in_progress` FW на device» (см. таблицу миграций D2) |
| `pytest.ini` | `DJANGO_SETTINGS_MODULE=config.settings`, `testpaths = tests` |
| `tests/factories/base.py` | `create_batch`, валидация размера batch и списков полей |
| `tests/factories/*_factory.py` | по одной фабрике на модель домена (слои FK 0→1→2) |
| `tests/conftest.py` | `api_client`, словарь **`factories`** (все модели → экземпляр фабрики) |
| `tests/test_factories.py` | pytest: create, batch, edge cases, dual-engine device_id |
| `tests/test_factories_django.py` | **те же** сценарии через `django.test.TestCase` (второй раннер; дублирование задумано) |
| `tests/test_base_factory.py` | unit pytest для `BaseFactory.create_batch` |
| README / PLAN (RU, EN, PL) | acceptance, команды, Block A |

`DeviceCounter` как доменная фабрика **не** выделяется — счётчик обеспечивается миграциями/движком (см. D2, S1).

### Модели и порядок FK

| Слой | Модели |
|------|--------|
| 0 | `Manufacturer`, `Category`, `Office`, `Department` |
| 1 | `Employee`, `Device` |
| 2 | `Assignment`, `FirmwareUpdate`, `Maintenance`, `DeviceHistory`, `EmployeeHistory` |

Вложенные фабрики в `__init__` (аналог **SubFactory**): например `DeviceFactory` создаёт `Manufacturer` и `Category`, если не переданы в `create(**overrides)`.

### Примеры использования

**Пакет записей и общая категория:**

```python
from inventory.models import Device
from tests.factories.category_factory import CategoryFactory
from tests.factories.device_factory import DeviceFactory

category = CategoryFactory().create()
devices = DeviceFactory().create_batch(50, category=category)
assert all(d.category_id == category.pk for d in devices)
```

**Вне pytest (`TestCase` / shell):**

```python
from tests.factories.manufacturer_factory import ManufacturerFactory

ManufacturerFactory().create(name="Acme")
```

**Fixture `factories` в pytest** (см. `tests/conftest.py`):

```python
from inventory.models import Device

def test_device_persisted(factories):
    device = factories[Device].create()
    assert device.pk is not None
    assert device.category_id is not None
```

Зависимость fixture **`factories`** от **`db`** включает доступ к БД (`pytest-django`); отдельный `@pytest.mark.django_db` нужен на классах без этой fixture (например часть PG/SQLite-only тестов `device_id`).

### pytest vs `manage.py test`

| Аспект | `manage.py test` | `pytest` |
|--------|------------------|----------|
| Discovery | пакеты/модули Django `unittest` | все `tests/test_*.py` по `pytest.ini` |
| БД | тестовая БД Django, транзакции `TestCase` | fixture `db` / `django_db` |
| Объём (полный `tests/`, 2026-12-17) | **1270–1294** OK | **2482–2506** passed |
| Когда использовать | регрессия «как в Django docs», CI-совместимость | фабрики, fixtures, быстрые unit-срезы |

Разное число **passed** и **skipped** между раннерами и между `DB_ENGINE` — **нормально**: dual-engine `skipif` / `skipTest` и разный учёт подтестов.

### Матрица acceptance T2.2 (2026-12-17)

Перед каждым прогоном зафиксируйте `DB_ENGINE` в `.env`. Ручные фабрики и factory_boy входят в один полный прогон.

| Раннер | PostgreSQL | SQLite |
|--------|------------|--------|
| **pytest** `tests/` | **2506 passed**, 44 skipped | **2482 passed**, 68 skipped |
| **`manage.py test`** | **1294** OK, 40 skipped | **1270** OK, 64 skipped |

Ошибок нет. На SQLite больше skip: concurrency-тесты factory_boy помечены как PostgreSQL-only. Срез **T2.1** (только `test_device_model` + `test_normalization`) по-прежнему **398 OK**, skip **46** / **36**.

Команды приёмки:

```bash
pip install -r requirements.txt -r requirements-dev.txt
python manage.py check

# SQLite или PostgreSQL — по .env
python manage.py test -v 2
pytest tests/ -v --tb=short
```

### DoD модуля T2.2 (репозиторий)

- Dev-зависимости и `pytest.ini`;
- фабрики для всех перечисленных моделей, `create_batch`;
- `conftest.py` + pytest-тесты с fixture `factories`;
- зелёная матрица SQLite + PostgreSQL (таблица выше);
- документация RU / EN / PL.

**Block A закрыт** (D0–D2, T1–T2.2, S1). **Следующий модуль:** **D3** (DRF) — по [docs/PLAN.md](docs/PLAN.md).

---

## Команды тестирования

| Команда | Назначение |
|---------|------------|
| `python manage.py check` | системные проверки конфигурации |
| `pip install -r requirements-dev.txt` | pytest-контур (T2.2) |
| `pytest tests/ -v --tb=short` | **полный** набор pytest (см. матрицу T2.2) |
| `python manage.py test -v 2` | **полный** Django Test Runner (см. матрицу T2.2) |
| `python manage.py test tests.test_health tests.test_routing -v 2` | только D1 / T1 |
| `python manage.py test tests.test_device_model -v 2` | домен Device + транзакции (срез T2.1) |
| `python manage.py test tests.test_normalization -v 2` | нормализация (dual-engine) |
| `pytest tests/test_factories.py -v` | только фабрики (pytest) |
| `python manage.py dbshell` | psql / sqlite3 для ручного SQL (S1) |

---

## Учебная программа

Последовательность модулей: **D0** → **D1/T1** → **D2/T2.1** → **S1** → **T2.2** → **D3–D5B** → **T6** → **D6/T6b**. Block **A** (до D3) завершён модулем T2.2.

Полное описание модулей, результатов обучения и артефактов: **[docs/PLAN.md](docs/PLAN.md)** (также EN/PL).

### Статус реализации (ревизия репозитория)

| Модуль | Артефакт |
|--------|----------|
| D0 | `config/`, `manage.py`, `requirements.txt`, документация |
| D1 | `core/`, `GET /health/`, `include` routing |
| D1.2 | `load_dotenv`, `SECRET_KEY` / `DEBUG` / `ALLOWED_HOSTS` из env |
| D1.3 | `version/`, `reverse`, `resolve`, 404 |
| T1 | `tests/test_health.py`, `tests/test_routing.py` |
| D2 | `inventory` (полный домен), `core` (нормализация), миграции `0001`–`0006`, `DB_ENGINE` |
| T2.1 | `test_device_model.py`, `test_normalization.py` (срез 398, dual-engine skip) |
| **S1** | `docs/SQL.*`, Postgres acceptance (срез 398 OK) |
| **T2.2** | ручные фабрики и factory_boy; матрица acceptance 2026-12-17 |

**Block A:** закрыт.

---

## Дальнейшее развитие

| Этап | Содержание |
|------|------------|
| **D3** | DRF: serializers, ViewSet, первая HTTP-регрессия |
| API | аутентификация, фильтрация (D4–D5) |
| Домен | heartbeat, DFU — паритет с `device_lab` |
| Качество | pytest-django, покрытие API, Allure |
| Доставка | Dockerfile, `docker-compose.yml`, workflow CI |

---

## Ссылки

- Репозиторий: https://github.com/ANDRZEJSZAMBORSKI/device_inventory_api  
- Сопутствующий QA / mock API: https://github.com/ANDRZEJSZAMBORSKI/hp-qa-junior-prep  
- Django 5.2 documentation: https://docs.djangoproject.com/en/5.2/
