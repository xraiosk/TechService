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

### Роли и технический суперпользователь

После миграций выполните из корня проекта:

```powershell
.\.venv\Scripts\python.exe backend/manage.py setup_roles
.\.venv\Scripts\python.exe backend/manage.py createsuperuser
```

Команда `setup_roles` создаёт группы Employee, Mechanic и Administrator. Её можно запускать повторно. В Codespaces используйте тот же набор команд с `.venv/bin/python`. Введите свои учётные данные при запуске `createsuperuser`.

Откройте Django Admin по адресу `http://127.0.0.1:8000/admin/` или через проброшенный порт 8000 в Codespaces. Технический суперпользователь создаёт обычные учётные записи и выбирает для каждой одну предметную группу. Для входа через API техническому суперпользователю тоже нужна одна предметная роль. Для доступа к Django Admin роль не требуется техническому суперпользователю.

Для делегирования управления обычными учётными записями назначьте сотруднику группу Administrator, включите `is_staff` и предоставьте индивидуальное право Django `auth.change_user` в панели. Это даёт просмотр и изменение обычных учётных записей в пределах разрешённых полей. Пользователю с ролью Administrator для работы с каталогом в Django Admin также нужны соответствующие права на модели maintenance. Команда `setup_roles` никаких технических разрешений автоматически не выдаёт.

В пользовательском интерфейсе войдите логином и паролем. Для ручной проверки входа через API используйте `GET /api/auth/csrf/`, затем `POST /api/auth/login/` с JSON и заголовком `X-CSRFToken`. Cookie сохраняет браузер. Для выхода сначала получите новый токен, поскольку Django заменяет его при входе. Примеры запросов и ответы приведены в [спецификации API](docs/api.md).

### Демонстрационные данные

После миграций выполните из корня проекта:

```powershell
.\.venv\Scripts\python.exe backend/manage.py seed_demo
```

В Codespaces используйте `.venv/bin/python backend/manage.py seed_demo`. Команда добавляет четыре категории, 12 машин, четыре вида обслуживания, 12 заявок и четыре записи работ. Повторный запуск в той же базе сохраняет текущее состояние и пароли. При конфликте демонстрационных логинов или номеров команда останавливается без изменения существующих данных.

| Логин | Роль |
| --- | --- |
| `demo_employee` | Employee |
| `demo_mechanic1` | Mechanic |
| `demo_mechanic2` | Mechanic |
| `demo_admin` | Administrator с ограниченным доступом в Django Admin |

При первом наполнении случайные пароли записываются в локальный `tools/demo-credentials.txt`. Команда выводит только путь к файлу. Для отдельной базы можно указать новое имя через `--credentials-file tools/другое-имя.txt`. Если пароль потерян, установите новый командой `manage.py changepassword <логин>` с тем же интерпретатором и путём к `manage.py`. Технический суперпользователь создаётся отдельно через `createsuperuser`.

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

Запустите тесты моделей и Django Admin в отдельной временной базе:

```powershell
Push-Location backend
..\.venv\Scripts\python.exe manage.py test
Pop-Location
```

Остальные проверки выполняются из корня проекта:

```powershell
.\.venv\Scripts\python.exe backend/manage.py check
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run lint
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

Этап 8 — пользовательский интерфейс React подключён к REST API. После входа доступны главная панель, каталог и карточки техники, заявки, история обслуживания. Сотрудник и администратор создают заявки. Администратор управляет техникой, справочниками и назначениями. Назначенный механик принимает и завершает работы. Управление пользователями открывается в Django Admin на порту 8000.

Меню скрывает недоступные действия, а сервер проверяет права для каждого запроса. Интерфейс загружает текущего пользователя при обновлении страницы. Запросы с cookie идут по относительным адресам через Vite proxy, для записи используется CSRF-токен. Широкие таблицы прокручиваются внутри страницы.

### Вход через интерфейс

Откройте страницу на порту 5173. Используйте демонстрационный логин из таблицы выше и соответствующий пароль из локального файла tools/demo-credentials.txt. В Codespaces откройте приватный адрес порта 5173. В меню Administrator ссылка «Управление пользователями» ведёт на отдельный адрес приватного порта 8000. При необходимости войдите на нём отдельно.

### Документы

- [Предметная область, требования и сценарии](docs/project-description.md)
- [Ментальная карта](docs/mind-map.md)
- [Функциональная модель IDEF0](docs/idef0.md)
- [Потоки данных DFD](docs/dfd.md)
- [Процесс обслуживания BPMN](docs/bpmn.md)
- [ER-диаграмма и словарь данных](docs/data-model.md)
- [Спецификация REST API](docs/api.md)
- [Матрица трассируемости](docs/traceability.md)
- [Отчёт по этапам 5–7](docs/backend-review.md)
- [Отчёт и скриншоты этапа 8](docs/frontend-review.md)

Диаграммы находятся в `docs/diagrams/`. Каталог `coursework/` предназначен для пояснительной записки и материалов курсовой работы.

## Использование ИИ

Codex использовался при подготовке технической основы, проектной документации, диаграмм, моделей, аутентификации, проверок доступа, пользовательского интерфейса, тестов и локальных проверок.
