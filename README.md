# sh-analyzer

Анализ зон самовосстановления (СВ) металлизированной плёнки по сканам образцов.

Проект принимает на вход изображения сканов, автоматически определяет масштаб
(линейка на скане или DPI), выделяет образцы, детектирует зоны СВ (spots/halo),
измеряет их геометрические параметры и сохраняет результаты в JSON,
оверлеи и отчёты (Excel).

## Возможности

- **Масштабирование**: автоопределение по линейке на скане (`auto_ruler`) либо
  явное задание `dpi` / `mm_per_px`.
- **Сегментация образцов**: выделение активной области, исключение маркеров и
  краёв, разделение слипшихся образцов.
- **Детекция зон СВ**: пятна (spots), ореолы (halo), морфологическая очистка,
  фильтрация по площади/диаметру/solidity.
- **Измерения**: площадь, диаметр и другие метрики зон и образцов в мм/мм².
- **Визуализация**: оверлеи поверх сканов, debug-маски, сравнение результатов (diff).
- **Результаты**: JSON, индексная SQLite-база, Excel-отчёты (openpyxl/pandas).
- **Очередь задач**: Huey с бэкендом SQLite или Redis.
- **Ingest**: обработка папки входящих файлов (watchdog) и приём со сканеров.

## Требования

- Python >= 3.10
- Зависимости: numpy, opencv-python, scipy, pydantic, pydantic-settings,
  PyYAML, huey, matplotlib, openpyxl, watchdog, pandas (см. `requirements.txt`).

## Установка

```bash
git clone <repo-url> && cd sh-analyzer
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements.txt
pip install -r requirements-dev.txt   # тесты и линтер (опционально)
pip install -e .                      # устанавливает консольную команду sh-analyzer
```

Скопируйте `.env.example` в `.env` и поправьте пути под себя
(можно использовать `scripts/make_env.bat` на Windows):

```bash
copy .env.example .env        # Windows
cp .env.example .env          # Linux/macOS
```

Основные переменные окружения:

| Переменная            | Назначение                          | Значение по умолчанию      |
|-----------------------|-------------------------------------|----------------------------|
| `SH_DATA_DIR`         | Корневая папка данных               | `data`                     |
| `SH_INBOX_DIR`        | Папка входящих сканов               | `data/inbox`               |
| `SH_ARCHIVE_DIR`      | Папка архива обработанных сканов    | `data/archive`             |
| `SH_RESULTS_DIR`      | Папка результатов                   | `data/results`             |
| `SH_GT_DIR`           | Папка ground truth (разметка)       | `data/gt`                  |
| `SH_QUEUE_BACKEND`    | Бэкенд очереди (`sqlite`/`redis`)   | `sqlite`                   |
| `SH_INDEX_DB`         | Индексная база SQLite               | `data/index.db`            |
| `SH_CONFIG_PATH`      | Путь к YAML конфигу                 | `config/default.yaml`      |
| `SH_DEFAULT_DPI`      | DPI по умолчанию                    | `300`                      |
| `SH_WORKERS`          | Число воркеров очереди              | `2`                        |
| `SH_LOG_LEVEL` / `SH_LOG_FILE` | Логирование               | `INFO` / `logs/sh_analyzer.log` |

## Конфигурация

Параметры алгоритма задаются в `config/default.yaml`: `scale` (масштаб),
`samples` (сегментация образцов), `spots` (детекция зон СВ), `halo` (ореолы)
и др. Все значения в мм/долях и пересчитываются в пиксели по масштабу.

## Использование

### Анализ одного скана

```bash
sh-analyzer one data/scans/sample_01.png --out data/results --debug
```

### Пакетная обработка папки

```bash
sh-analyzer batch data/scans --out data/results
```

Полезные флаги (для обеих команд):

- `--config path/to/config.yaml` — свой YAML-конфиг;
- `--dpi 600` — DPI сканера;
- `--mm-per-px 0.085` — явный масштаб мм/пиксель;
- `--expected 4` — ожидаемое число образцов;
- `--debug` — сохранять debug-маски.

Результаты сохраняются в `--out` (по умолчанию `data/results`): JSON
с метриками и PNG-оверлей для каждого скана.

## Структура проекта

```
sh_analyzer/
  cli.py          — точка входа CLI (команды one/batch)
  pipeline.py     — конвейер анализа скана
  settings.py     — настройки из окружения (pydantic-settings)
  contracts/      — модели конфигурации, заданий и результатов
  core/           — imaging, геометрия, морфология, компоненты
  detect/         — активная область, линейка, маркеры, образцы, spots, halo
  measure/        — кадрирование и метрики
  visualize/      — оверлеи и diff
  ingest/         — приём файлов, watch-папка, интеграция со сканерами
  queue/          — очередь задач (Huey, sqlite/redis)
  store/          — локальное хранилище, индексная БД, отчёты
  tools/          — калибровка, разметка, шаблонизатор, валидация, review
config/           — YAML-конфиги (default.yaml)
data/             — scans, results, inbox/archive/gt (создаются при работе)
scripts/          — bat-скрипты запуска и проверочные скрипты
tests/            — pytest-тесты (синтетика, геометрия, spots, pipeline)
```

## Тесты

```bash
pytest
```

Тесты генерируют синтетические изображения (`tests/synthetic.py`), реальные
сканы для запуска не требуются.

Линтер (ruff, конфиг в `pyproject.toml`):

```bash
ruff check sh_analyzer tests
```

## Лицензия

Внутренний проект. Все права защищены.
