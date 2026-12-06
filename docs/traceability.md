# Матрица трассируемости

Модели, связи и ограничения таблиц созданы на этапе 3. Реализованы A1 и потоки F1–F2. Этап 5 добавил API A2 и A4, а также чтение и правку новой заявки в A31. Этап 6 реализовал операции A31–A33 и соответствующие действия BPMN. На этапе 7 команда seed_demo воспроизводит все пять статусов через реализованные предметные операции. На этапе 8 страницы React подключены к предметным операциям. Сопоставления ниже описывают действующие backend и интерфейс. Маршрут health действует с первого этапа и проверяет техническую связность.

## Функции IDEF0, требования и программная реализация

| IDEF0 | Требования | Backend и API | React |
| --- | --- | --- | --- |
| A0 — учёт и обслуживание | FR-01…FR-08 | Все модули приложения maintenance и Django Auth | Оболочка и навигация App |
| A1 — управление доступом | FR-01, NFR-01 | auth_views, permissions, /api/auth/csrf/, login/, me/, logout/ | Вход, восстановление сессии и выход в App |
| A2 — ведение каталога | FR-02, BR-02 | EquipmentViewSet, CategoryViewSet, MaintenanceTypeViewSet, /api/equipment/, /api/equipment-categories/, /api/maintenance-types/ | Equipment, Registry |
| A3 — обработка заявок | FR-03…FR-06, BR-01…BR-04 | RequestViewSet, services, /api/requests/ и маршруты действий | Requests |
| A31 — регистрация и уточнение | FR-03, FR-04, NFR-02 | RequestCreateSerializer, RequestEditSerializer, create_request, delete_request, /api/requests/ и /api/requests/{id}/ | Список, формы, карточка и диалог удаления |
| A32 — рассмотрение и назначение | FR-05, BR-03, BR-05 | transition_request, /api/mechanics/, assign/, reassign/, reject/, пользовательская форма Django Admin | Карточка заявки и диалоги назначения, переназначения и отказа |
| A33 — фиксация выполнения | FR-06, BR-04 | transition_request, complete_request, accept/, complete/ | Диалоги принятия и завершения |
| A4 — история и сводка | FR-07, FR-08 | RecordViewSet, DashboardView, /api/maintenance-records/, /api/dashboard/ | Registry.History, Overview.Dashboard |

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

## Функциональные требования и контрольные примеры

| Требование | Реализованная возможность | Проверка |
| --- | --- | --- |
| FR-01 | Вход, выход, CSRF и предметная роль | CP-01, CP-09, CP-14 |
| FR-02 | Каталог, справочники, фильтрация и проверка зависимостей при удалении | CP-02, CP-10, CP-11 |
| FR-03 | Регистрация, снимок состояния машины и разграничение видимости | CP-03, CP-08, CP-09 |
| FR-04 | Изменение и удаление новой заявки с защитой связи с техникой | CP-06, CP-09, CP-10; тесты защиты полей |
| FR-05 | Назначение, переназначение и отклонение | CP-04, CP-05, CP-06 |
| FR-06 | Принятие, завершение и фиксация результата | CP-04, CP-07, CP-09, CP-14 |
| FR-07 | История и ограниченное управление пользователями | CP-04, CP-09, CP-10, CP-11 |
| FR-08 | Сводка и пагинированные списки | CP-02, CP-09, CP-12 |
| NFR-01 | Проверки роли, объекта и CSRF | CP-01, CP-09, CP-14 |
| NFR-02 | Целостность при конкурентном создании и ошибках записи | CP-08, CP-14 |
| NFR-03 | Повторяемый запуск | Запуск чистой SQLite и сборка на Windows; реальный запуск Codespaces остаётся открытым |
| NFR-04 | Стабильные списки с пагинацией и сортировкой | CP-02 |
| NFR-05 | Сообщения об ошибках и повторный запрос | CP-08, CP-10, CP-12 |
| NFR-06 | Соответствие документации исходному коду | Сверка этапа 10, девять проверенных диаграмм |

Фактические результаты приведены в [таблице контрольных примеров](testing.md#контрольные-примеры).
