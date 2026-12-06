# REST API TechService

Спецификация реализованных маршрутов TechService. Доступны GET /api/health/ и четыре маршрута аутентификации в разделе ниже. Работают CRUD справочников и техники, заявки и все описанные переходы, история, список механиков и сводка. Изменения заявки и техники сохраняются в одной транзакции. Адреса относительные, запросы и ответы предметных маршрутов используют JSON. Сокращения E, M и A обозначают Employee, Mechanic и Administrator.

## Доступ и формат

Маршруты аутентификации используют DRF SessionAuthentication и стандартные функции Django authenticate, login и logout. Предметное API использует этот же механизм. GET /api/auth/csrf/ устанавливает cookie csrftoken и возвращает маскированный токен. Для POST, PATCH и DELETE клиент передаёт X-CSRFToken. PUT для предметных ресурсов не поддерживается. Вход защищён отдельно штатной CSRF-проверкой Django, поскольку проверка DRF для сессионной аутентификации сама по себе не защищает анонимный вход. После входа Django обновляет CSRF-токен, поэтому клиент снова получает его через GET /api/auth/csrf/ перед следующей изменяющей операцией. Вход возможен для активной учётной записи с ровно одной предметной ролью. Выход доступен любой действующей сессии, в том числе если группа изменилась после входа. Cookie сессии HttpOnly. В Codespaces предусмотрены HTTPS и защищённые cookie. При DEBUG Django доверяет точным локальным адресам Vite на порту 5173. В браузере доступ через Vite proxy идёт с одного origin. Регистрации и JWT в контракте нет.

**Успех.** Списки возвращают 200 с count, next, previous и results. Создание возвращает 201 и карточку. Изменение и предметные действия возвращают 200 и карточку. Удаление и выход возвращают 204 без тела. Модель даты — ISO 8601 с часовым поясом. Идентификаторы — целые числа. Для вложенных полей пользователей возвращаются только id, username и отображаемое имя.

**Ошибки.** Маршруты аутентификации возвращают JSON с code, detail и при необходимости fields, в том числе при отказе CSRF. Предметный API возвращает ошибки в том же формате. 400 означает ошибку поля, формата, параметра или обязательных данных. 403 означает отсутствие сессии в DRF SessionAuthentication, CSRF или недостаточную роль. 404 используется для отсутствующего или невидимого объекта, а также страницы вне диапазона. 405 означает неподдерживаемый метод. 409 означает конфликт бизнес-состояния: активная заявка, устаревший переход, защищённая связь, занятая уникальность или попытка изменить состояние техники при активной заявке. 503 с retry_later применяется при кратковременной недоступности SQLite после исчерпания допустимого ожидания. Проверка роли выполняется до обращения к объекту, область видимости ограничивается до поиска по id. Для анонимного запроса к защищённому маршруту JSON-код authentication_required отличает ответ от role_forbidden.

## Здоровье и аутентификация

| Метод и URL | Доступ и назначение | Вход | Выход | Ошибки |
| --- | --- | --- | --- | --- |
| GET /api/health/ | Любой, техническая проверка | — | 200 status=ok | Техническая ошибка при недоступности сервера |
| GET /api/auth/csrf/ | Любой, получение токена | — | 200 csrf_token и cookie | — |
| POST /api/auth/login/ | Анонимный, вход с CSRF | JSON с username и password | 200 id, username, display_name, role и cookie сессии | 400 invalid_fields или invalid_json, 403 invalid_credentials, role_forbidden или csrf_failed, 409 already_authenticated, 415 unsupported_media_type |
| POST /api/auth/logout/ | Действующая сессия, выход с CSRF | Пустое тело | 204 и удаление cookie сессии | 403 authentication_required или csrf_failed |
| GET /api/auth/me/ | E, M, A, только текущий пользователь | — | 200 id, username, display_name, role | 403 authentication_required или role_forbidden |

Успешные ответы входа и проверки сессии имеют одинаковую форму:

```json
{"id": 7, "username": "operator", "display_name": "Оператор", "role": "Employee"}
```

Пароль передаётся только в теле запроса входа. Пример ошибки поля:

```json
{"code": "invalid_fields", "detail": "Проверьте поля входа.", "fields": {"password": "Введите непустую строку."}}
```

Порядок запросов из браузера под origin приложения:

1. Вызвать `GET /api/auth/csrf/` и взять `csrf_token` из JSON.
2. Отправить `POST /api/auth/login/` с `Content-Type: application/json`, телом `{"username":"<логин>","password":"<пароль>"}` и заголовком `X-CSRFToken`. Cookie CSRF передаёт браузер.
3. Вызвать `GET /api/auth/me/` с cookie сессии. Имя пользователя и роль определяет сервер. Неверный пароль и неактивная учётная запись дают одинаковый ответ `invalid_credentials`.
4. Снова получить токен и передать его в `X-CSRFToken` при `POST /api/auth/logout/`. Выйти можно даже после утраты предметной роли.

Сервер уже содержит классы разрешений для каталога, заявок и истории. Фильтры видимости ограничивают выборки до поиска объекта. Проверки действий учитывают роль, автора или назначенного исполнителя и исходное состояние. Сервер проверяет исходный статус внутри транзакции. При конфликте возвращает 409, если заявка всё ещё видима пользователю.

## Каталог и справочники

| Метод и URL | Доступ и назначение | Вход | Выход | Ошибки |
| --- | --- | --- | --- | --- |
| GET /api/equipment-categories/ | E, M, A, список всех категорий | search, ordering, page, page_size | 200 список Category | 400, 403, 404 страницы |
| POST /api/equipment-categories/ | A, создание категории | name, description? | 201 Category | 400, 403, 409 имя |
| GET /api/equipment-categories/{id}/ | E, M, A, категория | id | 200 Category | 403, 404 |
| PATCH /api/equipment-categories/{id}/ | A, правка категории | id, name?, description? | 200 Category | 400, 403, 404, 409 имя |
| DELETE /api/equipment-categories/{id}/ | A, удаление неиспользуемой категории | id | 204 | 403, 404, 409 связанная техника |
| GET /api/equipment/ | E, M, A, каталог | search, category, status, ordering, page, page_size | 200 список Equipment | 400, 403, 404 страницы |
| POST /api/equipment/ | A, создание машины | category, name, model, inventory_number, manufacturer, year, description? | 201 Equipment со статусом operational | 400, 403, 409 номер |
| GET /api/equipment/{id}/ | E, M, A, карточка техники | id | 200 Equipment | 403, 404 |
| PATCH /api/equipment/{id}/ | A, правка карточки | id, изменяемые поля создания и status? | 200 Equipment | 400, 403, 404, 409 номер или активная заявка при смене статуса |
| DELETE /api/equipment/{id}/ | A, удаление техники без заявок | id | 204 | 403, 404, 409 связанные заявки |
| GET /api/maintenance-types/ | E, M, A, список видов | search, ordering, page, page_size | 200 список Type | 400, 403, 404 страницы |
| POST /api/maintenance-types/ | A, создание вида | name, description? | 201 Type | 400, 403, 409 имя |
| GET /api/maintenance-types/{id}/ | E, M, A, вид обслуживания | id | 200 Type | 403, 404 |
| PATCH /api/maintenance-types/{id}/ | A, правка вида | id, name?, description? | 200 Type | 400, 403, 404, 409 имя |
| DELETE /api/maintenance-types/{id}/ | A, удаление неиспользуемого вида | id | 204 | 403, 404, 409 связанные заявки |
| GET /api/mechanics/ | A, выбор исполнителя, только активные Mechanic с однозначной ролью | search, ordering, page, page_size | 200 список UserSummary | 400, 403, 404 страницы |

Category и Type содержат id, name, description. Equipment возвращает id, category и остальные поля карточки, включая status. Поле category во входных данных — id категории. Ручная смена состояния допускает operational и needs_service при отсутствии активной заявки. Значение in_service устанавливает только операция accept.

## Заявки и предметные действия

Видимость заявок: E — созданные им, M — назначенные ему, A — все. Заявка возвращает id, идентификаторы equipment и maintenance_type, UserSummary автора и исполнителя, title, description, priority, status, created_at, updated_at, completed_at, rejection_reason. Поле record содержит MaintenanceRecord для завершённой работы или null до её завершения. previous_equipment_status используется внутри сервера. status, created_by, assigned_to, даты и снимок нельзя передавать через создание или обычное редактирование. equipment доступно на запись только при создании.

| Метод и URL | Доступ и назначение | Вход | Выход | Ошибки |
| --- | --- | --- | --- | --- |
| GET /api/requests/ | E, M, A, список в области роли | search, status, priority, equipment, maintenance_type, ordering, page, page_size | 200 список Request | 400, 403, 404 страницы |
| POST /api/requests/ | E, A, создание от себя | equipment, maintenance_type, title, description, priority? | 201 Request со статусом new | 400, 403, 409 активная заявка |
| GET /api/requests/{id}/ | E, M, A, карточка видимой заявки | id | 200 Request, результат при наличии | 403, 404 |
| PATCH /api/requests/{id}/ | E для своей new, A для любой new | id, title?, description?, priority?, maintenance_type? | 200 Request | 400, 403, 404, 409 статус |
| DELETE /api/requests/{id}/ | E для своей new, A для любой new | id | 204, состояние техники восстановлено | 403, 404, 409 статус |
| POST /api/requests/{id}/assign/ | A, назначить new | id, mechanic_id | 200 Request assigned | 400 недопустимый механик, 403, 404, 409 статус |
| POST /api/requests/{id}/reassign/ | A, изменить исполнителя assigned | id, mechanic_id | 200 Request assigned | 400 недопустимый или тот же механик, 403, 404, 409 статус |
| POST /api/requests/{id}/reject/ | A, отклонить new | id, rejection_reason | 200 Request rejected | 400 причина, 403, 404, 409 статус |
| POST /api/requests/{id}/accept/ | M, принять свою assigned | id, пустое тело | 200 Request in_progress | 403, 404 не назначена ему, 409 статус |
| POST /api/requests/{id}/complete/ | M, завершить свою in_progress | id, work_description, result | 200 Request completed с записью работ | 400 поля, 403, 404 не назначена ему, 409 статус или запись уже существует |

При назначении и смене исполнителя проверяются активность и роль на момент записи. Внешние идентификаторы для создания проверяются как поля ввода. Неподдерживаемые поля записи отклоняются с 400. Время завершения и performer определяются сервером. Конкурентный запрос, который проиграл смену состояния, возвращает 409 или 404 при утрате видимости объекта.

## История и сводка

| Метод и URL | Доступ и назначение | Вход | Выход | Ошибки |
| --- | --- | --- | --- | --- |
| GET /api/maintenance-records/ | E по своим заявкам, M по выполненным им работам, A по всем | equipment, result, performed_from, performed_to, ordering, page, page_size | 200 список Record | 400, 403, 404 страницы |
| GET /api/maintenance-records/{id}/ | E по своим заявкам, M по выполненным им работам, A по всем | id | 200 Record | 403, 404 |
| GET /api/dashboard/ | E, M, A, сводка в области роли | — | 200 equipment_count, active_requests_count, completed_requests_count, equipment_by_status, requests_by_status, visible_records_count, recent_requests | 403 |

Record содержит id, request, performed_by, work_description, performed_at, result. В сводке equipment_by_status использует видимый каталог, requests_by_status применяет область видимости заявок, visible_records_count применяет область истории. Все статусы представлены в ответе, в том числе с нулевым числом. recent_requests содержит до пяти последних видимых заявок. Счётчики активных и завершённых заявок используют ту же область видимости.

## Списки

Размер страницы по умолчанию 20, максимум 100. search ищет у категорий и видов по name, у техники по name, model и inventory_number, у сотрудников по username, first_name и last_name, у заявок по title и inventory_number связанной техники. Категория, техника и вид фильтруются по id, статусы и результат — по перечислениям, границы performed_from и performed_to — по ISO 8601 включительно. ordering разрешает name для справочников; name, inventory_number, year, status для техники; username для механиков; created_at, updated_at, priority, status для заявок; performed_at, result для истории. Префикс минуса задаёт обратный порядок. Для priority действует порядок low, normal, high. Порядок по умолчанию — имя в справочниках и каталоге, username у механиков, от новых к старым в заявках и истории. В сортировке id служит дополнительным ключом. Списки используют параметры page и page_size независимо от прикладных фильтров. Размер страницы вне диапазона 1–100 отклоняется с 400. Поиск использует встроенное сопоставление SQLite, регистр кириллицы может влиять на совпадения.
