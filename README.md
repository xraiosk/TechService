# TechService

Учебный проект по дисциплине «Методы и средства проектирования информационных систем и технологий». Тема — «Проектирование и разработка информационной системы учёта и технического обслуживания техники».

Цель проекта — автоматизировать учёт сельскохозяйственной техники, регистрацию заявок на обслуживание, назначение механиков и ведение истории работ. На первом этапе подготовлено окружение разработки с Django REST Framework, SQLite, React, Vite и Bootstrap. Технический маршрут `/api/health/` проверяет связь через Vite. [Предварительная концепция](docs/project-description.md).

## Локальный запуск на Windows

Требуется Python 3.12 и Node.js 24 LTS. Выполняйте команды PowerShell из корня проекта.

### Установка зависимостей

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix frontend ci
```

Если доступен Node.js, а `npm.cmd` отсутствует, загрузите npm в каталог проекта:

```powershell
New-Item -ItemType Directory -Force tools/npm | Out-Null
Invoke-WebRequest https://registry.npmjs.org/npm/-/npm-11.6.4.tgz -OutFile tools/npm/npm.tgz
tar -xzf tools/npm/npm.tgz -C tools/npm
Remove-Item -LiteralPath tools/npm/npm.tgz
node tools/npm/package/bin/npm-cli.js --prefix frontend ci
```

В остальных командах Windows можно заменить `npm.cmd` на `node tools/npm/package/bin/npm-cli.js`. Задачи Vite в VS Code выбирают доступный вариант автоматически.

### Переменные окружения и миграции

```powershell
.\.venv\Scripts\python.exe backend/setup_env.py
.\.venv\Scripts\python.exe backend/manage.py migrate
```

Скрипт один раз создаёт `backend/.env` по шаблону `backend/.env.example`. Он генерирует случайный `SECRET_KEY` и сохраняет существующий файл при повторном запуске. `DEBUG` включает режим разработки. `ALLOWED_HOSTS` и `CSRF_TRUSTED_ORIGINS` принимают списки через запятую. В Codespaces адреса проброшенных портов добавляются по переменным окружения Codespaces.

### Запуск backend и frontend

В двух терминалах из корня проекта:

```powershell
.\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8000
```

```powershell
npm.cmd --prefix frontend run dev
```

Django слушает порт 8000, Vite — 5173. Откройте [страницу TechService](http://localhost:5173/). Запросы к `/api/` на порту 5173 передаются Django. В VS Code оба процесса запускает задача **TechService: запуск**.

### Проверка

```powershell
.\.venv\Scripts\python.exe backend/manage.py check
npm.cmd --prefix frontend run build
Invoke-RestMethod http://localhost:5173/api/health/
```

При запущенных серверах последний запрос возвращает `status: ok`.

## Запуск через GitHub Codespaces

После публикации репозитория откройте его в Codespaces, в том числе через браузер на iPad. Конфигурация контейнера задаёт Python 3.12 и Node.js 24. При создании Codespace скрипт `.devcontainer/setup.sh` устанавливает зависимости, создаёт `.env` и применяет миграции.

Запустите задачу **TechService: запуск** или выполните в двух терминалах:

```bash
.venv/bin/python backend/manage.py runserver 0.0.0.0:8000
```

```bash
npm --prefix frontend run dev
```

Во вкладке **Ports** откройте адрес порта 5173 и проверьте `/api/health/` на том же адресе. Для обоих портов используется стандартная приватная видимость Codespaces. Реальный облачный запуск предстоит проверить после публикации.

## Проектная документация

Проектные решения хранятся в `docs/`. Редактируемые диаграммы и их изображения будут в `docs/diagrams/`. Каталог `coursework/` предназначен для пояснительной записки и материалов курсовой работы.

## Использование ИИ

Codex использовался для подготовки структуры проекта, конфигурации запуска, черновика концепции и локальных проверок.
