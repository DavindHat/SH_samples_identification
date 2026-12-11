# sh-analyzer

Анализ зон самовосстановления (СВ) металлизированной плёнки по сканам образцов.
Десктопное приложение для Windows: графический интерфейс (PySide6, тёмная тема) +
командная строка + фоновая очередь задач (Huey).

Проект принимает на вход изображения сканов, автоматически определяет масштаб
(линейка на скане или DPI), выделяет образцы, детектирует зоны СВ (spots/halo),
измеряет их геометрические параметры и сохраняет результаты в JSON, оверлеи и
отчёты (CSV/Excel).

## Возможности

- **Графический интерфейс** (вкладки «Анализ», «Результаты», «История»):
  выбор сканов, редактор всех параметров конфига, просмотр оверлея и таблиц,
  сохранение CSV/XLSX, журнал ранее обработанных сканов из SQLite.
- **Масштабирование**: автоопределение по линейке на скане (`auto_ruler`) либо
  явное задание `dpi` / `mm_per_px`.
- **Сегментация образцов**: выделение активной области, исключение маркеров и
  краёв, разделение слипшихся образцов.
- **Детекция зон СВ**: пятна (spots), ореолы (halo), морфологическая очистка,
  фильтрация по площади/диаметру/solidity.
- **Измерения**: площадь, диаметр и другие метрики зон и образцов в мм/мм².
- **Визуализация**: оверлеи поверх сканов, debug-маски.
- **Результаты**: JSON, индексная SQLite-база (история), CSV/XLSX-отчёты.
- **Очередь задач**: Huey с бэкендом SQLite или Redis; GUI ставит задачи,
  отдельный процесс-воркер их выполняет.
- **Ingest**: слежение за папкой входящих файлов (watchdog) — новые сканы
  автоматически встают в очередь и архивируются.

## Требования к системе пользователя

- **ОС**: Windows 10/11 (x64).
- **Python 3.10 – 3.12** (64-bit). Скачать: https://www.python.org/downloads/
  При установке обязательно отметить **«Add python.exe to PATH»**.
- Microsoft Visual C++ Redistributable обычно уже присутствует в Windows 10/11;
  если OpenCV не импортируется — установите [VC++ 2015-2022 x64](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist).
- Диск: ~500 МБ (виртуальное окружение с PySide6 и OpenCV).
- Redis **не требуется** (по умолчанию используется SQLite-очередь).

### Используемые Python-пакеты

| Пакет | Назначение |
|---|---|
| numpy, scipy | числовые вычисления, морфология |
| opencv-python | чтение изображений, обработка |
| matplotlib | рендеринг оверлеев |
| pandas, openpyxl | таблицы, отчёты CSV/XLSX |
| pydantic==2.9.2, pydantic-core==2.23.4 | модели конфигурации/результатов (устанавливаются строго парой и только бинарными wheels, см. «Устранение неполадок») |
| pydantic-settings, python-dotenv | настройки из `.env` |
| PyYAML | YAML-конфиги |
| huey | очередь задач (SQLite/Redis) |
| watchdog | слежение за папкой inbox |
| python-dotenv | чтение `.env` |
| **PySide6** | графический интерфейс (доп. зависимость `[gui]`) |

Полные версии — в `requirements.txt` (ядро) и `requirements-dev.txt`
(ядро + GUI + тесты/линтеры).

## Быстрый старт с GUI (пошагово)

Ниже — полная инструкция для пользователя Windows. Команда выполняются в
обычном `cmd` (или PowerShell) из корня проекта. Отключать антивирус НЕ нужно.

### Шаг 0. Что должно быть установлено на компьютере

| Компонент | Требования | Где взять |
|---|---|---|
| ОС | Windows 10/11, 64-бит | — |
| Python | **3.10 – 3.12, обязательно 64-бит** (3.13+ не поддерживается — нужны сборки pydantic-core) | https://www.python.org/downloads/ , при установке отметьте «Add python.exe to PATH» |
| Microsoft Visual C++ Redistributable 2015-2022 (x64) | обычно уже есть в системе | https://aka.ms/vs/17/release/vc_redist.x64.exe (нужен для PySide6/matplotlib) |
| Компиляторы (Rust, MSVC) | **НЕ требуются** | все пакеты ставятся готовыми бинарными wheels |

Проверка разрядности и версии Python:

```bat
py -3 -c "import sys, struct; print(sys.version, struct.calcsize('P')*8, 'bit')"
```

Должно быть: версия 3.10–3.12 и `64 bit`. Если вывод `32 bit` — переустановите
Python, выбрав 64-битный установщик.

### Шаг 1. Получите проект

Склонируйте репозиторий или скопируйте папку проекта, например, в
`C:\SH_samples_identification`, и откройте командную строку в этой папке:

```bat
cd C:\SH_samples_identification
```

### Шаг 2. Установите окружение (один раз)

Дважды щёлкните **`scripts\make_env.bat`** (или выполните его из консоли).
Скрипт сам:

1. находит подходящий Python 3.10–3.12 (64-бит) через py-launcher и проверяет
   его скриптом `scripts\_python_ok.py`; если подходящего Python нет — установка
   не начнётся, и скрипт подскажет, что скачать;
2. пересоздаёт виртуальное окружение `.venv` на найденном интерпретаторе;
3. обновляет pip;
4. ставит ВСЕ зависимости **только бинарными wheels**
   (`pip install --only-binary=:all: -e ".[gui]"` — numpy, opencv-python, scipy,
   pydantic 2.9.2 + pydantic-core 2.23.4, pydantic-settings, PyYAML, huey,
   matplotlib, openpyxl, watchdog, pandas, python-dotenv, PySide6);
5. копирует `.env.example` → `.env`, создаёт папку `logs`;
6. запускает самопроверку `python scripts\_smoke.py` — в выводе не должно быть
   строк `[FAIL]` / `[MISSING]` (проверяются импорты pydantic, numpy/opencv/scipy,
   huey, pandas, matplotlib, watchdog, PySide6 и модулей sh_analyzer).

Ручной эквивалент (если предпочитаете консоль):

```bat
REM *** ВАЖНО: нужен Python 3.10-3.12 (64-bit)! Проверка:
py -3.12 -c "import sys; print(sys.version)"

py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install --only-binary=:all: -e ".[gui]"
.venv\Scripts\python scripts\_smoke.py
copy .env.example .env
```

> **Почему именно Python 3.10–3.12.** В закреплённой паре версий
> (`pydantic==2.9.2` + `pydantic-core==2.23.4`) последние готовые бинарные
> wheels для Windows выпущены только под CPython ≤3.12. Если создать `.venv`
> на Python 3.13/3.14/3.15, pip не найдёт колёс (`ERROR: Could not find a
> version that satisfies the requirement pydantic-core==2.23.4`) или полезёт
> собирать пакет из исходников (`Failed building wheel for pydantic-core`,
> требуется Rust), а установленные «наугад» cp313-сборки numpy/pydantic_core
> не импортируются под другим интерпретатором. Это НЕ проблема антивируса.
>
> Флаг `--only-binary=:all:` обязателен: он запрещает pip собирать пакеты из
> исходников. В `pyproject.toml` дополнительно ограничено
> `requires-python = ">=3.10,<3.13"`, поэтому на неподходящем Python pip
> откажет сразу с понятным сообщением.

Если на шаге 5 проверка падает по pydantic — выполните **Шаг 5** ниже.

### Шаг 3. Настройте пути (по желанию)

Откройте `.env` в блокноте. По умолчанию всё лежит внутри папки проекта и
менять не обязательно:

```ini
SH_DATA_DIR=data            # корень данных
SH_INBOX_DIR=data/inbox     # сюда складывают новые сканы (watchdog)
SH_RESULTS_DIR=data/results # результаты
SH_INDEX_DB=data/index.db   # история задач (SQLite)
SH_QUEUE_DB=data/sh_queue.db# очередь Huey (SQLite)
SH_CONFIG_PATH=config/default.yaml
```

Основные параметры анализа (сегментация, детекция, порог площади зоны и т.п.)
настраиваются без правки файлов — через вкладку «Анализ» → «Редактор настроек…»
(можно сохранить свой YAML, например `config\my.yaml`, и выбрать его там же).

### Шаг 4. Запустите GUI

Проще всего — двойной щелчок по **`scripts\run_gui.bat`** (откроется окно без
консоли). Из консоли:

```bat
.venv\Scripts\activate
sh-analyzer-gui        :: или: python -m sh_analyzer.gui
```

Интерфейс тёмный, на русском. Вкладки:

- **Анализ** — выбор файла/папки сканов, выходная папка, кнопки
  «Редактор настроек…» (полный редактор полей Config, можно сохранить YAML),
  «Поставить в очередь» / «Обработать сейчас», прогресс.
- **Результаты** — оверлей, сводка по образцам, таблица зон; кнопки
  «Сохранить CSV…», «Сохранить XLSX…», «Открыть папку результатов».
- **История** — журнал задач из SQLite (`data/index.db`) **плюс автоматически
  найденные результаты из папки вывода** (`data/results/*.json`): статус, число
  образцов/зон; открытие результатов двойным кликом, отмена queued-задач,
  очистка журнала. Список обновляется каждые 4 секунды, поэтому готовые файлы
  из `results` появляются в интерфейсе без перезапуска GUI (даже если воркер
  запущен из другой папки и пишет в свой `index.db`).

Для проверки достаточно нажать «Обработать сейчас» — воркер для этого не нужен.

### Шаг 5. (Только если что-то упало) Починка и самопроверка

При ошибках `cannot import name 'ArgsKwargs' ...`,
`No module named 'pydantic_core._pydantic_core'` или
`Failed building wheel for pydantic-core`:

```bat
scripts\fix_pydantic.bat      :: переустанавливает пару pydantic бинарными wheels
.venv\Scripts\python scripts\_smoke.py   :: самопроверка, не должно быть строк [FAIL] / [MISSING]
```

Отключать антивирус не требуется. Если `fix_pydantic.bat` снова падает — файл
`_pydantic_core.pyd` мог блокироваться защитником Windows: откройте
«Безопасность Windows → Защита от вирусов → Журнал защиты», восстановите файл и
добавьте папку проекта в исключения, затем повторите. Крайний случай —
`rmdir /s /q .venv` и заново `scripts\make_env.bat`. Подробности — в разделе
«Устранение неполадок».

### Шаг 6. Очередь и автообработка папки inbox (опционально)

Кнопка «Поставить в очередь» только ставит задачу; выполнять её должен воркер.
Запустите отдельным окном **`scripts\run_worker.bat`** (держите открытым; можно
запустить несколько копий параллельно). Для автоматической обработки сканов,
которые складывают в `data\inbox`, дополнительно запустите
**`scripts\run_watch.bat`**.

Типичный рабочий день оператора:

```text
1. scripts\run_worker.bat   (оставить открытым)
2. scripts\run_watch.bat    (если сканеры скидывают файлы в data\inbox)
3. scripts\run_gui.bat      (основная работа: Анализ -> Результаты -> История)
```

## Запуск без GUI (CLI) и вспомогательные скрипты

Только CLI-версия (без PySide6):

```bat
py -3 -m venv .venv
.venv\Scripts\activate
pip install --only-binary=:all: -r requirements.txt
pip install --only-binary=:all: -e .
```

### Скрипты в `scripts/`

| Скрипт | Что делает |
|---|---|
| `make_env.bat` | Первичная установка: подбор Python 3.10–3.12, venv + все пакеты + `.env` |
| `run_gui.bat` | Запуск графического интерфейса |
| `run_worker.bat` | Запуск воркера очереди Huey (нужен для задач из GUI) |
| `run_watch.bat` | Слежение за `data/inbox`: новые сканы → очередь → архив |
| `run_batch.bat <папка> [результаты]` | Синхронная пакетная обработка без GUI |
| `fix_pydantic.bat` | Починка повреждённой/рассогласованной пары pydantic в `.venv` (см. «Устранение неполадок») |

### Командная строка (CLI)

```bat
.venv\Scripts\activate

:: один скан
sh-analyzer one data\scans\sample_01.png --out data\results --debug

:: пакетная обработка папки
sh-analyzer batch data\scans --out data\results

:: слежение за inbox (аналог run_watch.bat)
sh-analyzer watch
```

Флаги `one`/`batch`: `--config config\my.yaml`, `--dpi 600`,
`--mm-per-px 0.085`, `--expected 4`, `--debug`.

Результаты складываются в `--out` (по умолчанию `data/results`): JSON с
метриками, PNG-оверлей, CSV/XLSX-отчёты (включаются в конфиге, секция `output`).

## Конфигурация

- **Параметры алгоритма** — `config/default.yaml`: секции `scale`, `samples`,
  `spots`, `halo`, `ruler`, `frame`, `output`, `perf`. Все размеры в мм/долях.
  Правится через редактор настроек в GUI или вручную.
- **Инфраструктура (пути, очередь, логи)** — файл `.env` (см.
  `.env.example`):

| Переменная | Назначение | По умолчанию |
|---|---|---|
| `SH_DATA_DIR` | Корневая папка данных | `data` |
| `SH_INBOX_DIR` | Папка входящих сканов | `data/inbox` |
| `SH_ARCHIVE_DIR` | Архив обработанных сканов | `data/archive` |
| `SH_RESULTS_DIR` | Папка результатов | `data/results` |
| `SH_GT_DIR` | Ground truth (разметка) | `data/gt` |
| `SH_QUEUE_BACKEND` | Очередь: `sqlite` или `redis` | `sqlite` |
| `SH_QUEUE_DB` | Файл очереди SQLite | `data/sh_queue.db` |
| `SH_REDIS_URL` | URL Redis (при redis-бэкенде) | `redis://localhost:6379/0` |
| `SH_INDEX_DB` | Журнал истории (SQLite) | `data/index.db` |
| `SH_CONFIG_PATH` | YAML конфигурации | `config/default.yaml` |
| `SH_DEFAULT_DPI` | DPI по умолчанию | `300` |
| `SH_WORKERS` | Потребителей очереди | `2` |
| `SH_LOG_LEVEL` / `SH_LOG_FILE` | Логирование | `INFO` / `logs/sh_analyzer.log` |

## Структура проекта

```
sh_analyzer/
  cli.py          — CLI (one/batch/watch)
  pipeline.py     — конвейер анализа скана
  settings.py     — инфраструктурные настройки (.env)
  ingest.py       — слежение за inbox (watchdog)
  contracts/      — модели Config / Job / ScanResult
  core/           — imaging, геометрия, морфология, компоненты
  detect/         — линейка, активная область, образцы, spots, halo
  measure/        — кадрирование, зоны
  visualize/      — оверлеи
  store/          — экспорт отчётов (CSV/XLSX)
  queue/          — Huey + журнал истории (SQLite)
  gui/            — интерфейс PySide6 (app, main_window, tabs, config_editor)
config/           — YAML-конфиги (default.yaml)
data/             — scans, results, inbox/archive/gt (создаются при работе)
scripts/          — bat-скрипты запуска (make_env, run_gui, run_worker, ...)
tests/            — pytest-тесты (синтетика, геометрия, spots, pipeline)
```

## Разработка и тесты

```bat
.venv\Scripts\activate
pip install -r requirements-dev.txt
pytest                # все тесты (синтетические изображения, реальные сканы не нужны)
ruff check sh_analyzer tests
```

## Устранение неполадок

### Быстрая самопроверка окружения

Если GUI не запускается, сначала выполните диагностику — она по очереди
проверяет импорты всех ключевых пакетов и модулей проекта и показывает, что
именно сломано:

```bat
.venv\Scripts\python scripts\_smoke.py
```

Все строки должны быть `[OK]`. При `FAIL` на pydantic — см. следующий раздел.

### `ERROR: Could not find a version ... pydantic-core==2.23.4` / `Failed building wheel for pydantic-core` / numpy «seem incompatible with python cpython-315»

Причина почти всегда одна: **`.venv` создан на Python 3.13 или новее**. Для
закреплённой пары `pydantic==2.9.2` + `pydantic-core==2.23.4` готовых бинарных
wheels под Python ≥3.13 не существует, и pip либо не находит версию, либо
пытается собрать пакет из исходников (нужен Rust). Признак — в начале трассировки
строка вида `Python 3.15 from "...\.venv\Scripts\python.exe"`. Отключать
антивирус здесь бесполезно.

Решение — пересоздать окружение на Python 3.10–3.12 (64-бит):

```bat
py -0                     :: список установленных версий Python
:: если 3.10-3.12 нет - установите Python 3.12.x amd64 с python.org

rmdir /s /q .venv
scripts\make_env.bat      :: сам подберёт подходящий интерпретатор
```

Быстрая проверка совместимости текущего интерпретатора:

```bat
.venv\Scripts\python scripts\_python_ok.py
```

### Быстрая починка pydantic (рекомендуемый способ)

Просто закройте GUI/worker и запустите готовый скрипт — он сам выполнит все шаги ниже:

```bat
scripts\fix_pydantic.bat
```

### `ImportError: cannot import name 'ArgsKwargs' ...` / `ModuleNotFoundError: No module named 'pydantic_core._pydantic_core'`

Причина — отсутствующий или повреждённый бинарный модуль `_pydantic_core.pyd`
в виртуальном окружении. Чаще всего его блокирует антивирус/SmartScreen при
распаковке wheel либо установка была прервана. Реже pip пытается собрать
`pydantic-core` из исходников и падает с `Failed building wheel for
pydantic-core` (нет Rust) — это бывает, когда установка шла без ограничения на
бинарные пакеты или для версии pydantic, под которую нет wheels на вашей
версии Python.

Обычный `pip install --upgrade pydantic pydantic-core` **не помогает**, т.к. pip
видит «правильные» версии в метаданных и ничего не переустанавливает.
Исправление — полное удаление + принудительная переустановка **только
бинарными wheels** (компиляция не выполняется, антивирус отключать не нужно):

```bat
.venv\Scripts\activate
pip uninstall -y pydantic pydantic-core pydantic-settings
pip cache purge
pip install --no-cache-dir --force-reinstall --only-binary=:all: "pydantic==2.9.2" "pydantic-core==2.23.4" "pydantic-settings>=2.6,<3"
python -c "import pydantic, pydantic_core; print(pydantic.VERSION, pydantic_core.__version__)"
```

или просто запустите `scripts\fix_pydantic.bat` (он делает то же самое и
показывает подсказки).

Важные замечания для Windows:
- Флаг `--only-binary=:all:` гарантирует, что pip скачает готовый wheel и **не
  будет ничего собирать** — Rust/Visual Studio Build Tools не нужны.
- Если установка прошла, но импорт сразу после неё падает — почти наверняка
  `_pydantic_core.pyd` был удалён антивирусом **после** распаковки. Отключать
  антивирус не требуется: откройте *Безопасность Windows → Защита от вирусов →
  Журнал защиты*, найдите запись про `_pydantic_core.pyd`, выберите
  «Разрешить на устройстве», затем добавьте папку проекта (особенно
  `.venv\Lib\site-packages`) в исключения и повторите `fix_pydantic.bat`.
- Убедитесь, что используется **64-битный Python 3.10–3.12**: для 3.13+ под
  закреплённую пару pydantic 2.9.2 колёс может не быть, и pip полезет в сборку
  из исходников. Проверка: `.venv\Scripts\python -c "import sys; print(sys.version)"`.
- Если и после этого импорт падает — удалите папку `.venv` целиком
  (`rmdir /s /q .venv`) и выполните `scripts\make_env.bat` заново.
- Не устанавливайте пакеты через системный `pip`, находясь внутри venv, без
  активации — используйте `.venv\Scripts\python.exe -m pip ...`.

Проверить согласованность версий можно так — версия `pydantic-core` должна
совпасть с указанной в зависимостях установленного `pydantic`:

```bat
pip show pydantic | findstr Requires
pip show pydantic-core | findstr Version
```

### GUI не запускается / пустое окно на Windows

Убедитесь, что установлен **Microsoft Visual C++ Redistributable 2015-2022 (x64)** —
без него PySide6 не работает. Скачайте с сайта Microsoft («Visual Studio Runtime»).

### Задачи ставятся в очередь, но не выполняются

Не запущен worker. Выполните `scripts\run_worker.bat` (или
`huey_consumer sh_analyzer.queue.task.huey -w 2`) и держите окно открытым.

## Лицензия

Внутренний проект. Все права защищены.
