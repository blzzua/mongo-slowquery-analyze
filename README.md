# MongoDB Slow Query Analyzer

Інструмент для аналізу MongoDB slow query логів у Linux консолі. Групує запити за типом, IP-адресою, namespace. Обчислює статистику: кількість, середнє, p50, p90, мін/макс тривалість та інші метрики.

## Встановлення

```bash
pip install -r requirements.txt
```

Вимоги: Python 3.10+

## Швидкий старт

```bash
# CLI режим (таблиці Rich)
python3 analyze.py sq-ucp.log

# TUI режим (інтерактивний)
python3 analyze.py sq-ucp.log --tui

# Групування за IP
python3 analyze.py sq-ucp.log --group ip --limit 10

# Часовий розріз (по годинам)
python3 analyze.py sq-ucp.log --time-bucket hour

# З фільтруванням
python3 analyze.py sq-ucp.log --ns Accessories --group shape

# Піпінг з jq
jq -c 'select(.attr.durationMillis > 1000)' sq-ucp.log | python3 analyze.py -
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

## Приклади

### По запитам (за замовчуванням)

```bash
python3 analyze.py sq-ucp.log --limit 10
```

Показує топ 10 query shapes з метриками: count, p50/p90/max тривалість, загальна к-ть переглянутих документів.

### За IP-адресами

```bash
python3 analyze.py sq-ucp.log --group ip --sort max --limit 5
```

Знайти IP, у яких найбільша тривалість запитів.

### За namespace + часовий розріз

```bash
python3 analyze.py sq-ucp.log --ns assortment --time-bucket hour
```

Показати динаміку slow queries з бази assortment по годинам.

### Фільтр: довгі запити до однієї DB

```bash
python3 analyze.py sq-ucp.log --app AccessoriesScheduler --min-duration 500 --group shape --limit 15
```

Топ запитів AccessoriesScheduler, які довше 500 ms.

### Піп від jq

```bash
# Тільки операції remove/update
jq -c 'select(.attr.type == "remove" or .attr.type == "update")' sq-ucp.log | python3 analyze.py - --group ns

# Тільки aggregation на MainItemFilters
jq -c 'select(.attr.ns == "Accessories.MainItemFilters" and (.attr.command | keys[0] == "aggregate"))' sq-ucp.log | python3 analyze.py -

# Запити довше 1 сек
jq -c 'select(.attr.durationMillis > 1000)' sq-ucp.log | python3 analyze.py - --group shape --limit 20
```

## TUI режим

Запуск:
```bash
python3 analyze.py sq-ucp.log --tui
```

Гарячі клавіші:
- `1` — Розріз за Shape (query type)
- `2` — Розріз за IP
- `3` — Розріз за Namespace
- `4` — Розріз за часом
- `q` — Вихід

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
- Рекомендується піпінг через `jq` для великих фільтрування

## Notes

- Slow query logs — це NDJSON (по одній JSON на рядок)
- Query shape = `(namespace, queryHash)` — ідентифікує тип запиту
- WRITE-layer entries (update/remove) дублюються з COMMAND layer — автоматично пропускаються
- `queryHash` відсутній на getMore, insert, commitTransaction — групуються окремо
- Stdin: за замовчуванням піпуються нефільтровані дані, фільтрування можна робити jq або аргументами CLI
