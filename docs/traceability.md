# Матрица трассируемости

Модели, связи и ограничения таблиц созданы на этапе 3. Реализованы A4 и потоки F1–F2. Этап 5 добавил API A1 и A3, а также чтение и правку новой заявки в A21. Этап 6 реализовал операции A21–A23 и соответствующие действия BPMN. На этапе 7 команда seed_demo воспроизводит все пять статусов через реализованные предметные операции. На этапе 8 страницы React подключены к предметным операциям. Сопоставления ниже описывают действующие backend и интерфейс. Маршрут health действует с первого этапа и проверяет техническую связность.

## Функции IDEF0 и требования

| IDEF0 | Требования | Реализация |
| --- | --- | --- |
| A0 | FR-01…FR-08 | React, Django Auth, maintenance, SQLite |
| A1 | FR-02, BR-02 | Каталог и справочники maintenance, формы React |
| A2 | FR-03…FR-06, BR-01…BR-04 | Представления заявок, проверки доступа и переходы maintenance |
| A21 | FR-03, FR-04, NFR-02 | CRUD в пределах роли и статуса, уникальность активной заявки |
| A22 | FR-05, BR-03, BR-05 | assign, reassign, reject, защита активного назначения в Django Admin |
| A23 | FR-06, BR-04 | accept, complete, транзакционная запись результата |
| A3 | FR-07, FR-08 | История и сводные показатели maintenance, страницы React |
| A4 | FR-01, NFR-01 | Реализовано: Django Auth, DRF SessionAuthentication, CSRF, проверки групп |

## Страницы React

| Страница | Функция | Маршруты |
| --- | --- | --- |
| Вход | A4, FR-01 | /api/auth/csrf/, /api/auth/login/, /api/auth/me/, /api/auth/logout/ |
| Главная | A3, FR-08 | /api/dashboard/ |
| Техника и карточка машины | A1, FR-02 | /api/equipment/, /api/equipment-categories/, видимые /api/requests/ и /api/maintenance-records/ |
| Заявки и формы | A21, FR-03, FR-04 | /api/requests/, /api/requests/{id}/ |
| Карточка заявки | A22, A23, FR-05, FR-06 | /api/requests/{id}/ и маршруты действий, /api/mechanics/ |
| История обслуживания | A3, FR-07 | /api/maintenance-records/ |
| Справочники | A1, FR-02 | /api/equipment-categories/, /api/maintenance-types/ |
| Управление пользователями | A4, FR-07 | Отдельный адрес Django Admin на порту 8000 |

## Сущности ER и хранилища DFD

| ER | Модель | Таблица | Хранилище |
| --- | --- | --- | --- |
| EquipmentCategory | maintenance.EquipmentCategory | maintenance_equipmentcategory | D2 |
| Equipment | maintenance.Equipment | maintenance_equipment | D2 |
| MaintenanceType | maintenance.MaintenanceType | maintenance_maintenancetype | D2 |
| MaintenanceRequest | maintenance.MaintenanceRequest | maintenance_maintenancerequest | D3 |
| MaintenanceRecord | maintenance.MaintenanceRecord | maintenance_maintenancerecord | D4 |
| User | auth.User | auth_user | D1 |

Таблицы всех пяти предметных моделей созданы миграцией maintenance.0001_initial. В D1 используются штатные таблицы auth_user, auth_group, auth_user_groups и django_session. Предметные группы создаёт команда setup_roles. Сервер проверяет, что у пользователя ровно одна из них.

## Потоки DFD

| Поток | API или хранилище |
| --- | --- |
| F1, F2 — команды входа и данные сессии | /api/auth/csrf/, login/, logout/, me/; D1 |
| F3, F4 — команды и карточки заявок | /api/requests/, маршруты действий и /api/mechanics/ для выбора исполнителя; D1–D4 |
| F5, F6 — запросы, правки и данные каталога | /api/equipment/, /api/equipment-categories/, /api/maintenance-types/; D2 |
| F7, F8 — запросы, история и показатели | /api/maintenance-records/, /api/dashboard/; D2, D3, D4 |
| D1 ↔ 2.2 | Пользователь, активность и предметная группа |
| D2 ↔ 2.1 | Карточка, вид обслуживания, состояние техники |
| D3 ↔ 2.1 | Состояние и правки заявки |
| 2.3 → D4, D4 → 2.1 | Запись выполненных работ и чтение результата |

## Задачи BPMN

| Задача | Действие человека или функция |
| --- | --- |
| Подать заявку | Сотрудник заполняет форму; POST /api/requests/ создаёт new |
| Рассмотреть заявку | Администратор читает карточку и выбирает ветку; GET /api/requests/{id}/ |
| Отклонить с причиной | Администратор указывает причину; POST /api/requests/{id}/reject/ |
| Назначить механика | Администратор выбирает пользователя; POST /api/requests/{id}/assign/ |
| Принять в работу | Назначенный механик подтверждает начало; POST /api/requests/{id}/accept/ |
| Выполнить обслуживание | Механик выполняет работы на предприятии |
| Описать работы и указать результат | Механик фиксирует итог; POST /api/requests/{id}/complete/ |

После завершения сотрудник может отдельно открыть карточку своей заявки с результатом.
