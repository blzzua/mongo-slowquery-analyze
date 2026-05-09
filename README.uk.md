# MongoDB Slow Query Analyzer

Інструмент для аналізу MongoDB slow query логів у Linux консолі. Групує запити за типом, IP-адресою, namespace. Обчислює статистику: кількість, середнє, p50, p90, мін/макс тривалість та інші метрики.

## Встановлення

```bash
pip install -r requirements.txt
```

Вимоги: Python 3.10+ та бібліотеки textual rich для TUI та таблиць


## Швидкий старт

```bash
# CLI режим (таблиці Rich)
python3 analyze.py mongodb.log

# TUI режим (інтерактивний)
python3 analyze.py mongodb.log --tui

# Групування за IP
python3 analyze.py mongodb.log --group ip --limit 10

# Часовий розріз (по годинам, дефолтно по хвилинах)
python3 analyze.py mongodb.log --time-bucket hour

# З фільтруванням
python3 analyze.py mongodb.log --ns dbname --group shape

# Piping з jq
jq -c 'select(.attr.durationMillis > 1000)' mongodb.log | python3 analyze.py -
```

## Аргументи CLI

### Обов'язкові

- `FILE` — шлях до лог-файла (або `-` для stdin)

### Групування та сортування

| Аргумент | Значення | Описання |
|----------|----------|---------|
| `--group` | shape (за замовч.), ip, ns, app | Розріз даних |
| `--sort` | count (за замовч.), p50, p90, max, avg | Сортування |
| `--sort-asc` | - | По зростанню (за замовч. спадання) |
| `--limit` | число (за замовч. 20) | Топ N рядків |

### Фільтрування

| Аргумент | Значення | Описання |
|----------|----------|---------|
| `--ns` | рядок | Фільтр namespace (підстрока) |
| `--ip` | IP адреса | Фільтр за IP (точна відповідність) |
| `--app` | рядок | Фільтр appName (підстрока) |
| `--op` | операція | Фільтр за типом команди (find, aggregate, update...) |
| `--from` | ISO дата | Від часу (2026-05-09T00:00:00) |
| `--to` | ISO дата | До часу |
| `--min-duration` | мс | Мінімальна тривалість |

### Часові серії

| Аргумент | Значення | Описання |
|----------|----------|---------|
| `--time-bucket` | minute, hour, day | Групування за часом |

### Інтерфейс

| Аргумент | Описання |
|----------|---------|
| `--tui` | Запустити інтерактивний TUI |
| `--no-tui` | Використовувати тільки CLI (таблиці) |

## Скріншоти

Тип запиту (Shape) — tab 1:

![image](screenshots/screen1.png)

Колекція (Namespace.CollectionName):

![image](screenshots/screen2.png)

За IP-адресою:

![image](screenshots/screen3.png)

Часові сегменти:

![image](screenshots/screen4.png)

## Приклади

Приклад рядка з Slow Query логом:
```
{"t":{"$date":"2026-05-09T10:56:07.828+03:00"},"s":"I",  "c":"COMMAND",  "id":51803,   "ctx":"conn68082","msg":"Slow query","attr":{"type":"command","ns":"dbname.CollectionName","appName":"ApplicationName","command":{"aggregate":"CollectionName","pipeline":[{"$project":{"IsActive":1,"subcategories":{"$objectToArray":"$ItemsBySubcategory"}}},{"$unwind":"$subcategories"},{"$match":{"subcategories.v":"3528142","IsActive":true}},{"$group":{"_id":null,"accessoryFilterIds":{"$addToSet":"$_id"}}},{"$lookup":{"from":"MainItemFilters","let":{"accessoryFilterIds":"$accessoryFilterIds"},"pipeline":[{"$match":{"$expr":{"$and":[{"$anyElementTrue":{"$map":{"input":"$$accessoryFilterIds","as":"filterId","in":{"$in":["$$filterId","$AccessoryFilterIds"]}}}},{"$eq":["$IsActive",true]}]}}}],"as":"mainFilters"}},{"$unwind":"$mainFilters"},{"$replaceRoot":{"newRoot":"$mainFilters"}},{"$unwind":"$ItemIds"},{"$group":{"_id":null,"uniqueItemIds":{"$addToSet":"$ItemIds"}}},{"$lookup":{"from":"Items","localField":"uniqueItemIds","foreignField":"_id","as":"items"}},{"$unwind":"$items"},{"$project":{"uniqueItemId":"$items._id","SubcategoryId":"$items.SubcategoryId"}},{"$group":{"_id":"$SubcategoryId","ItemIds":{"$addToSet":"$uniqueItemId"}}},{"$project":{"SubcategoryId":"$_id","ItemIds":1,"_id":0}}],"cursor":{},"$db":"dbname","lsid":{"id":{"$uuid":"abcdef00-1122-3344-5566-0123456789ab"}},"$clusterTime":{"clusterTime":{"$timestamp":{"t":1778313367,"i":2}},"signature":{"hash":{"$binary":{"base64":"ylslCpxdie7cyiglHNVd2cSNKc8=","subType":"0"}},"keyId":7604165921699004418}}},"planSummary":"IXSCAN { IsActive: 1 }","planningTimeMicros":116,"keysExamined":2791191,"docsExamined":12942,"cursorExhausted":true,"numYields":2791,"nreturned":9,"queryHash":"EABDCEBF","planCacheKey":"6B72B91E","queryFramework":"classic","reslen":31023,"locks":{"FeatureCompatibilityVersion":{"acquireCount":{"r":2800}},"Global":{"acquireCount":{"r":2800}},"Mutex":{"acquireCount":{"r":9}}},"readConcern":{"level":"local","provenance":"implicitDefault"},"writeConcern":{"w":1,"wtimeout":0,"provenance":"customDefault"},"storage":{},"remote":"172.16.0.249:51856","protocol":"op_msg","durationMillis":776}}
```
Наявні метрики:
- `durationMillis` — тривалість запиту (мс)
- `keysExamined` — індексних ключів переглянуто
- `docsExamined` — документів переглянуто
- `numYields` — виходів з блокування
- `nreturned` — документів повернуто (на читаннях)
- `reslen` — розмір відповіді (байти)

### По запитам (за замовчуванням)

```bash
python3 analyze.py mongodb.log --limit 10
```

Показує топ 10 query shapes з метриками: count, p50/p90/max тривалість, загальна к-ть переглянутих документів.

### За IP-адресами

```bash
python3 analyze.py mongodb.log --group ip --sort max --limit 5
```

Знайти IP, у яких найбільша тривалість запитів.

### За namespace + часовий розріз

```bash
python3 analyze.py mongodb.log --ns assortment --time-bucket hour
```

Показати динаміку slow queries з бази assortment по годинам.

### Фільтр: довгі запити до однієї DB

```bash
python3 analyze.py mongodb.log --app dbnameScheduler --min-duration 500 --group shape --limit 15
```

Топ запитів dbnameScheduler, які довше 500 ms.

### PIPE від jq

```bash
# Тільки операції remove/update
jq -c 'select(.attr.type == "remove" or .attr.type == "update")' mongodb.log | python3 analyze.py - --group ns

# Тільки aggregation на MainItemFilters
jq -c 'select(.attr.ns == "dbname.MainItemFilters" and (.attr.command | keys[0] == "aggregate"))' mongodb.log | python3 analyze.py -

# Запити довше 1 сек
jq -c 'select(.attr.durationMillis > 1000)' mongodb.log | python3 analyze.py - --group shape --limit 20
```

## TUI режим

Запуск:
```bash
python3 analyze.py mongodb.log --tui
```

### Основні клавіші:
- `1` — Розріз за типом запиту (Shape)
- `2` — Розріз за колекцією (Namespace)
- `3` — Розріз за IP
- `4` — Розріз за часом
- `q` — Вихід

### Детальний перегляд (Shape rows):
Натисніть `Enter` на будь-якому рядку у Shape-поглядові щоб відкрити модальне вікно з деталями запиту:

```
┌── Деталі Shape ─────────────────────────────────┐
│ NS: db.Col   Op: aggregate   Hash: 7ECA  3/7   │
│ План: IXSCAN { IsActive: 1 }   App: MyApp      │
│─────────────────────────────────────────────────│
│ {                                                │
│   "aggregate": "CollectionName",                 │
│   "pipeline": [ ... ]                            │
│ }                                                │
│─────────────────────────────────────────────────│
│ [c] Копія  [p] План+запит  [←/→] Навіг  [Esc]  │
└─────────────────────────────────────────────────┘
```

**Клавіші детального перегляду:**
- `←` / `→` — Навігація між збереженими прикладами запитів (до 10 per shape)
- `c` — Копіювати JSON запиту в буфер обміну
- `p` — Копіювати план + object запиту в буфер обміну
- `Esc` / `q` — Закрити детальний перегляд

**Примітка:** Детальний перегляд показує до 10 реальних прикладів запитів per shape. Кожна shape групує запити з однаковим namespace та структурою (queryHash). Значення запитів різниться, але структура однакова (наприклад, різні `$in`-листи або значення фільтрів для одного й того ж паттерну запиту).

## Метрики

Для кожної групи обчислюються:

| Метрика | Описання |
|---------|---------|
| Count | Кількість запитів |
| p0 (min) | Мінімальна тривалість |
| p50 (медіана) | 50-й перцентиль тривалості |
| p90 | 90-й перцентиль тривалості |
| p100 (max) | Максимальна тривалість |
| Sum | Сумарне значення (для docs/keys) |
| Avg | Середнє значення |

Метрики:
- `durationMillis` — тривалість запиту (мс)
- `keysExamined` — індексних ключів переглянуто
- `docsExamined` — документів переглянуто
- `numYields` — виходів з блокування
- `nreturned` — документів повернуто (на читаннях)
- `reslen` — розмір відповіді (байти)

## Структура

```
mqa/
  __init__.py     — Package init
  models.py       — QueryRecord, Stats dataclasses
  parser.py       — NDJSON parser
  aggregator.py   — Grouping + statistics
  display.py      — Rich table rendering
  tui.py          — Textual TUI app
analyze.py        — Entry point
requirements.txt  — Dependencies
```

## Performance

- Парсинг 280MB лога (~38k запитів): ~3.2 sec
- Пам'ять: ~300-500MB (зберігаються списки метрик для перцентилів)
- Рекомендується pipe-ing через `jq` для великих фільтрування

## Notes

- Slow query logs — це NDJSON (по одній JSON на рядок)
- Query shape = `(namespace, queryHash)` — ідентифікує тип запиту
- WRITE-layer entries (update/remove) дублюються з COMMAND layer — автоматично пропускаються
- `queryHash` відсутній на getMore, insert, commitTransaction — групуються окремо
- Stdin: за замовчуванням піпуються нефільтровані дані, фільтрування можна робити jq або аргументами CLI
