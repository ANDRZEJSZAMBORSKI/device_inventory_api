# SQL ↔ ORM — модуль S1 (Device Inventory API)

**RU** · [EN](SQL.en.md) · [PL](SQL.pl.md)

**Версия:** 2026-11-30  
**Репозиторий:** https://github.com/ANDRZEJSZAMBORSKI/device_inventory_api  
**Связанные материалы:** [README.md](../README.md) (эксплуатация, тесты), [PLAN.md](PLAN.md) (модуль S1 в программе)

Документ — **учебный конспект по SQL** на схеме проекта `inventory` + **таблицы соответствия** запросов SQL и Django ORM. Предполагается, что PostgreSQL уже подключён через `DB_ENGINE=postgresql` (см. README).

---

## Содержание

1. [Подключение и рабочие команды](#1-подключение-и-рабочие-команды)
2. [Схема данных (обзор)](#2-схема-данных-обзор)
3. [SELECT и эквиваленты ORM](#3-select-и-эквиваленты-orm)
4. [JOIN и связи ForeignKey](#4-join-и-связи-foreignkey)
5. [GROUP BY, агрегаты, HAVING](#5-group-by-агрегаты-having)
6. [Транзакции, блокировки, изоляция](#6-транзакции-блокировки-изоляция)
7. [Счётчик device_id (DeviceCounter)](#7-счётчик-device_id-devicecounter)
8. [Нормализация текста в БД](#8-нормализация-текста-в-бд)
9. [Миграции и объекты PostgreSQL](#9-миграции-и-объекты-postgresql)
10. [Матрица тестов (два движка)](#10-матрица-тестов-два-движка)
11. [Самопроверка (устно)](#11-самопроверка-устно)

---

## 1. Подключение и рабочие команды

### Переменные окружения

| Переменная | Назначение |
|------------|------------|
| `DB_ENGINE` | `postgresql` для модуля S1 |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | параметры подключения |

Шаблон: `.env.example`. Локальные секреты: `.env` (не коммитить).

### Django

```bash
python manage.py check
python manage.py migrate
python manage.py dbshell    # psql при postgresql
```

### Пример прямого psql (опционально)

```bash
psql -h 127.0.0.1 -U django_user -d device_inventory
```

`manage.py test` создаёт отдельную БД `test_<DB_NAME>`, накатывает миграции `inventory.0001`–`0006` и уничтожает её после прогона — dev-данные не затрагиваются.

---

## 2. Схема данных (обзор)

Домен разнесён по приложению **`inventory`** (модуль D2, расширение до полного инвентаря). Базовые сущности:

| Таблица (логика) | Модель | Ключевые связи |
|------------------|--------|----------------|
| Справочники | `Manufacturer`, `Category`, `Office`, `Department` | уникальность имён (CI), CHECK «не пусто» |
| Персонал | `Employee` | FK → `Department`, `Office` |
| Устройства | `Device` | PK `device_id`; FK → `Category` (обяз.), `Manufacturer` (опц.) |
| Операции | `Assignment`, `FirmwareUpdate`, `Maintenance` | FK → `Device`, `Employee` |
| Аудит | `DeviceHistory`, `EmployeeHistory` | события с `actor` |
| Счётчик id | `DeviceCounter` | одна строка `pk=1`, поле `next_value` |

HTTP-слой по-прежнему в **`core`**; REST появится в D3–D5.

Имена таблиц Django по умолчанию: `inventory_device`, `inventory_category`, `inventory_employee`, … (проверка: `\dt inventory_*` в psql).

---

## 3. SELECT и эквиваленты ORM

### 3.1. Фильтр по состоянию устройства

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

Сортировка по **числовому суффиксу** id (не лексикографически) задана в `Meta.ordering` модели `Device` — в SQL это потребовало бы `SUBSTRING` + `CAST`, в ORM — `Substr` + `Cast` (см. `inventory/models.py`).

### 3.2. Один объект по первичному ключу

**SQL:**

```sql
SELECT *
FROM inventory_device
WHERE device_id = 'device-001';
```

**ORM:**

```python
Device.objects.get(device_id="device-001")
# или Device.objects.filter(device_id="device-001").first()
```

### 3.3. Ограничение выборки и проекция

**SQL:**

```sql
SELECT device_id, last_seen_at
FROM inventory_device
WHERE last_seen_at IS NOT NULL
LIMIT 10;
```

**ORM:**

```python
Device.objects.exclude(last_seen_at__isnull=True).values(
    "device_id", "last_seen_at"
)[:10]
```

---

## 4. JOIN и связи ForeignKey

Django создаёт столбцы `<model>_id` для каждого `ForeignKey`.

### 4.1. Устройства с названием категории

**SQL:**

```sql
SELECT d.device_id,
       d.state,
       c.name AS category_name
FROM inventory_device AS d
INNER JOIN inventory_category AS c
    ON d.category_id = c.id
WHERE d.state = 'online';
```

**ORM:**

```python
Device.objects.filter(state=DeviceStatus.ONLINE).select_related("category").values(
    "device_id", "state", category_name=F("category__name")
)
```

`select_related` — один SQL с JOIN (для FK и OneToOne); для обратных M2M/FK с множеством строк используйте `prefetch_related`.

### 4.2. Активные назначения (assignment без возврата)

**SQL (идея):**

```sql
SELECT a.id, d.device_id, e.first_name, e.last_name
FROM inventory_assignment AS a
JOIN inventory_device AS d ON a.device_id = d.device_id
JOIN inventory_employee AS e ON a.employee_id = e.id
WHERE a.returned_at IS NULL;
```

**ORM:**

```python
Assignment.objects.filter(returned_at__isnull=True).select_related(
    "device", "employee"
)
```

Точные имена полей `returned_at` / обязательность — см. модель `Assignment` в `inventory/models.py`.

---

## 5. GROUP BY, агрегаты, HAVING

### 5.1. Число устройств по состоянию

**SQL:**

```sql
SELECT state, COUNT(*) AS cnt
FROM inventory_device
GROUP BY state
ORDER BY cnt DESC;
```

**ORM:**

```python
from django.db.models import Count

Device.objects.values("state").annotate(cnt=Count("device_id")).order_by("-cnt")
```

### 5.2. Категории с более чем N устройствами

**SQL:**

```sql
SELECT c.name, COUNT(d.device_id) AS device_count
FROM inventory_category AS c
LEFT JOIN inventory_device AS d ON d.category_id = c.id
GROUP BY c.id, c.name
HAVING COUNT(d.device_id) > 5;
```

**ORM:**

```python
Category.objects.annotate(device_count=Count("devices")).filter(device_count__gt=5)
```

---

## 6. Транзакции, блокировки, изоляция

Модуль S1 опирается на лабораторию в **`tests/test_device_model.py`** (`TransactionTestCase`): READ COMMITTED, REPEATABLE READ, `SELECT … FOR UPDATE`, `NOWAIT`, `SKIP LOCKED`, вложенные savepoint.

### 6.1. Явная транзакция в psql

```sql
BEGIN;
-- изменения
COMMIT;
-- или ROLLBACK;
```

В Django эквивалент верхнего уровня:

```python
from django.db import transaction

with transaction.atomic():
    ...
```

### 6.2. Блокировка строки счётчика (как в `Device.save()`)

**SQL (упрощённо):**

```sql
BEGIN;
SELECT next_value FROM inventory_devicecounter WHERE id = 1 FOR UPDATE;
UPDATE inventory_devicecounter SET next_value = next_value + 1 WHERE id = 1;
COMMIT;
```

**ORM (фрагмент из `Device.save`):**

```python
with transaction.atomic():
    counter = DeviceCounter.objects.select_for_update().get(pk=1)
    counter.next_value += 1
    counter.save(update_fields=["next_value"])
```

На **SQLite** в тестах используется другая ветка генерации id (max по аннотированному номеру) — см. README, раздел D2.

### 6.3. Уровни изоляции

Настройка и проверки — в тестах `DeviceIsolationTest`, `DeviceSerializableIsolationTest`. В PostgreSQL уровень задаётся на соединение/транзакцию; Django проксирует через `connection.set_autocommit` / raw SQL в учебных тестах — **не production-паттерн**, а демонстрация поведения СУБД.

---

## 7. Счётчик device_id (DeviceCounter)

| Аспект | PostgreSQL | SQLite |
|--------|------------|--------|
| Модель | `DeviceCounter` (миграция `0002_create_device_counter`) | таблица есть, ветка id в `save()` не использует счётчик |
| Конкуренция | `select_for_update()` внутри `atomic()` | отдельная стратегия max+1 в транзакции |
| Тесты | классы `DeviceCounterModelTest`, concurrency PG | часть тестов `skipTest` без postgres |

Проверка данных после миграций:

```sql
SELECT * FROM inventory_devicecounter WHERE id = 1;
```

---

## 8. Нормализация текста в БД

Два параллельных контура (dual-engine):

| Движок | Механизм | Код / миграции |
|--------|----------|----------------|
| **PostgreSQL** | SQL-функция `normalize_text(TEXT)` + триггеры `BEFORE INSERT/UPDATE` | `0003_create_normalize_text_function`, `0004`, `0005` |
| **SQLite** | Python `normalize_text_re` + custom functions/triggers | `core/sqlite_functions.py`, `core/sqlite_triggers.py`, `core/apps.py` |

ORM-уровень: `core.normalization`, `NormalizedQuerySet` / `NormalizedManager` (`core/querysets.py`, `core/managers.py`), тесты — **`tests/test_normalization.py`**.

Пример вызова функции в psql:

```sql
SELECT normalize_text('  Foo   Bar  ');
```

Ожидание: схлопывание Unicode-пробелов и `btrim`, согласованно с учебной семантикой проекта (детали — тесты и тело функции в миграции `0003`).

---

## 9. Миграции и объекты PostgreSQL

| Файл | Содержание |
|------|------------|
| `0001_initial` | полная схема домена + `DeviceCounter` |
| `0002_create_device_counter` | data migration: seed `pk=1`, `next_value=0` |
| `0003_create_normalize_text_function` | `CREATE FUNCTION normalize_text` |
| `0004_normalize_text_trigger` | триггеры на выбранных таблицах |
| `0005_normalize_text_trigger_all_models` | расширение триггеров на модели inventory |
| `0006_firmwareupdate_unique_in_progress_firmware_update_per_device` | частичный уникальный индекс: один `in_progress` `FirmwareUpdate` на `device` (SQLite и PostgreSQL) |

После `migrate` на Postgres имеет смысл проверить:

```sql
\df normalize_text
\df normalize_table_text_fields
```

---

## 10. Матрица тестов (два движка)

Перед прогоном задайте `DB_ENGINE` в `.env`.

### Срез T2.1 / S1 (только ORM и нормализация)

```bash
python manage.py test tests.test_device_model tests.test_normalization -v 2
```

Зафиксированные результаты (2026-11-30):

| `DB_ENGINE` | Итог | Skipped | Комментарий |
|-------------|------|---------|-------------|
| `sqlite` | **398 OK** | **46** | пропуски — PostgreSQL-only |
| `postgresql` | **398 OK** (2 стабильных прогона) | **36** | пропуски — SQLite-only |

### Полный контур репозитория (после factory_boy, 2026-12-17)

```bash
pip install -r requirements.txt -r requirements-dev.txt
python manage.py test -v 2
pytest tests/ -v --tb=short
```

| Раннер | PostgreSQL | SQLite |
|--------|------------|--------|
| `manage.py test` | 1294 OK, 40 skipped | 1270 OK, 64 skipped |
| `pytest tests/` | 2506 passed, 44 skipped | 2482 passed, 68 skipped |

Сводка для портфолио: [README.md](../README.md#снимок-репозитория-портфолио).

**Цель S1:** зелёный suite на **каждом** движке с осознанным PG-only / SQLite-only — не «ноль skip» на одном движке.

Основные файлы:

| Файл | Назначение |
|------|------------|
| `tests/test_health.py`, `tests/test_routing.py` | D1 / T1 |
| `tests/test_device_model.py` | D2 домен + транзакции |
| `tests/test_normalization.py` | нормализация ORM/SQL/triggers |
| `tests/test_factories.py`, `test_factories_django.py` | T2.2 фабрики (pytest + `TestCase`, учебное дублирование) |

---

## 11. Самопроверка (устно)

Ответь без подглядывания в код:

1. Чем `select_related` отличается от `prefetch_related` на примере `Device` + `Category`?
2. Зачем `DeviceCounter` и `FOR UPDATE` на PostgreSQL, а на SQLite — другая ветка в `save()`?
3. Где в репозитории живёт функция `normalize_text` для Postgres и чем покрыта в тестах?
4. Почему на `postgresql` остаётся 36 skipped при 398 OK?
5. Напиши SQL и ORM для `COUNT` устройств по `state`.

---

## Ссылки

- [PostgreSQL 16+ Documentation](https://www.postgresql.org/docs/)
- [Django Database optimization](https://docs.djangoproject.com/en/5.2/topics/db/optimization/)
- Сопутствующий mock: [hp-qa-junior-prep `device_lab`](https://github.com/ANDRZEJSZAMBORSKI/hp-qa-junior-prep)