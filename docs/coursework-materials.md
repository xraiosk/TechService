# Материалы для курсовой работы TechService

## Диаграммы

| Диаграмма | Файлы | Документ |
| --- | --- | --- |
| Ментальная карта | [Draw.io](diagrams/01_mind_map.drawio) · [SVG](diagrams/01_mind_map.svg) · [PNG](diagrams/01_mind_map.png) | [Пояснение](mind-map.md) |
| IDEF0 A−0 | [Draw.io](diagrams/02_idef0_a-0.drawio) · [SVG](diagrams/02_idef0_a-0.svg) · [PNG](diagrams/02_idef0_a-0.png) | [Пояснение](idef0.md) |
| IDEF0 A0 | [Draw.io](diagrams/03_idef0_a0.drawio) · [SVG](diagrams/03_idef0_a0.svg) · [PNG](diagrams/03_idef0_a0.png) | [Пояснение](idef0.md) |
| IDEF0 A3 | [Draw.io](diagrams/04_idef0_a3.drawio) · [SVG](diagrams/04_idef0_a3.svg) · [PNG](diagrams/04_idef0_a3.png) | [Пояснение](idef0.md) |
| Контекстная DFD | [Draw.io](diagrams/05_dfd_context.drawio) · [SVG](diagrams/05_dfd_context.svg) · [PNG](diagrams/05_dfd_context.png) | [Пояснение](dfd.md) |
| DFD уровня 1 | [Draw.io](diagrams/06_dfd_level_1.drawio) · [SVG](diagrams/06_dfd_level_1.svg) · [PNG](diagrams/06_dfd_level_1.png) | [Пояснение](dfd.md) |
| DFD уровня 2 | [Draw.io](diagrams/07_dfd_level_2.drawio) · [SVG](diagrams/07_dfd_level_2.svg) · [PNG](diagrams/07_dfd_level_2.png) | [Пояснение](dfd.md) |
| BPMN процесса обслуживания | [Draw.io](diagrams/08_bpmn.drawio) · [SVG](diagrams/08_bpmn.svg) · [PNG](diagrams/08_bpmn.png) | [Пояснение](bpmn.md) |
| ER-модель | [Draw.io](diagrams/09_er_diagram.drawio) · [SVG](diagrams/09_er_diagram.svg) · [PNG](diagrams/09_er_diagram.png) | [Пояснение](data-model.md) |

PNG предназначены для печати. Редактируемые исходники сохранены отдельно.

## Итоговые скриншоты

| Файл | Содержание | Размер |
| --- | --- | --- |
| [01-login.png](screenshots/final/01-login.png) | Форма входа без введённых учётных данных | 1440 × 900 |
| [02-dashboard.png](screenshots/final/02-dashboard.png) | Сводка, состояния техники и последние заявки сотрудника | 1440 × 900 |
| [03-equipment-list.png](screenshots/final/03-equipment-list.png) | Каталог с поиском, фильтрами и управлением техникой | 1440 × 900 |
| [04-equipment-detail.png](screenshots/final/04-equipment-detail.png) | Карточка трактора с доступными заявками и историей | 1440 × 900 |
| [05-equipment-form.png](screenshots/final/05-equipment-form.png) | Форма добавления техники администратором | 1440 × 900 |
| [06-request-list.png](screenshots/final/06-request-list.png) | Список доступных сотруднику заявок | 1440 × 900 |
| [07-request-create.png](screenshots/final/07-request-create.png) | Создание заявки из карточки трактора с заранее выбранной машиной | 1440 × 900 |
| [08-request-new.png](screenshots/final/08-request-new.png) | Новая заявка о снижении давления в гидравлической системе | 1440 × 900 |
| [09-request-assign.png](screenshots/final/09-request-assign.png) | Выбор исполнителя в диалоге назначения | 1440 × 900 |
| [10-request-assigned.png](screenshots/final/10-request-assigned.png) | Карточка заявки после назначения механика | 1440 × 900 |
| [11-request-in-progress.png](screenshots/final/11-request-in-progress.png) | Карточка после принятия заявки в работу | 1440 × 900 |
| [12-request-complete-form.png](screenshots/final/12-request-complete-form.png) | Описание выполненных работ и выбор результата | 1440 × 900 |
| [13-request-completed.png](screenshots/final/13-request-completed.png) | Завершённая заявка с результатом, который видит сотрудник | 1440 × 900 |
| [14-maintenance-history.png](screenshots/final/14-maintenance-history.png) | История с фильтром по результату обслуживания | 1440 × 900 |
| [15-references.png](screenshots/final/15-references.png) | Справочник категорий техники | 1440 × 900 |
| [16-django-admin.png](screenshots/final/16-django-admin.png) | Django Admin демонстрационного администратора | 1440 × 900 |
| [17-validation-error.png](screenshots/final/17-validation-error.png) | Сообщение при попытке создать вторую активную заявку | 1440 × 900 |
| [18-tablet.png](screenshots/final/18-tablet.png) | Каталог в эмулированном планшетном окне | 834 × 1112 |

## Код для приложений

| Часть | Фрагмент и назначение |
| --- | --- |
| Backend | [models.py](../backend/maintenance/models.py) — пять моделей, связи PROTECT и условный уникальный индекс активной заявки |
| Backend | [services.py](../backend/maintenance/services.py) — создание, переходы, завершение и восстановление состояния |
| Backend | [permissions.py](../backend/maintenance/permissions.py) — определение роли и проверки области доступа |
| Backend | [views.py](../backend/maintenance/views.py) и [serializers.py](../backend/maintenance/serializers.py) — REST-маршруты и валидация полей |
| Backend | [auth_views.py](../backend/maintenance/auth_views.py) — сессионный вход и CSRF |
| Backend | [seed_demo.py](../backend/maintenance/management/commands/seed_demo.py) — воспроизводимое наполнение |
| Frontend | [App.jsx](../frontend/src/App.jsx) — вход, сессия и маршрутизация по ролям |
| Frontend | [client.js](../frontend/src/api/client.js) — относительные запросы, cookie, CSRF и ошибки |
| Frontend | [Requests.jsx](../frontend/src/pages/Requests.jsx) — форма заявки и действия над ней |
| Frontend | [Equipment.jsx](../frontend/src/pages/Equipment.jsx) и [ui.jsx](../frontend/src/components/ui.jsx) — каталог, формы, таблицы и пагинация |

В приложение с кодом достаточно включить отдельные функции и классы, на которые ссылается пояснительная записка.

## Контрольные примеры и результаты

**Основной.** Сотрудник подаёт заявку на диагностику гидравлической системы. Техника получает needs_service. Администратор назначает механика. Механик принимает работу, техника переходит в in_service. После устранения утечки он завершает заявку с результатом restored. Сервер создаёт запись работ, заявка становится completed, техника получает operational. Сотрудник открывает результат в своей карточке.

**Альтернативный.** Администратор отклоняет новую заявку с указанием причины. Сервер сохраняет rejected и восстанавливает предыдущее состояние машины. Для удаления другой новой заявки подтверждено такое же восстановление. При результате needs_service завершённая заявка сохраняется, но техника требует дальнейшего обслуживания.

Пройдены 74 автоматических теста Django и 14 контрольных примеров. В основной базе сохранено 12 машин, 12 заявок и четыре записи работ. Подробности и результаты прямых запросов приведены в [отчёте о тестировании](testing.md).

## База данных и технологии

SQLite хранит пять предметных таблиц maintenance_equipmentcategory, maintenance_equipment, maintenance_maintenancetype, maintenance_maintenancerequest и maintenance_maintenancerecord. Учётные записи, группы и сессии хранятся в штатных таблицах Django. Связанные записи защищены внешними ключами и PROTECT, завершённая заявка связана с одной записью работ. Схема и словарь приведены в [модели данных](data-model.md).

Стек — Python 3.12.10, Django 5.2.20, Django REST Framework 3.18.3, Django ORM, SQLite 3.49.1, JavaScript, React 19.3.1, Vite 8.4.1, Bootstrap 5.3.9, Git и Draw.io. [Инструкция запуска](../README.md).
