from io import StringIO
import os
from pathlib import Path
import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from maintenance import services
from maintenance.models import Equipment, EquipmentCategory, MaintenanceType
from maintenance.permissions import Role


ACCOUNTS = (
    ("demo_employee", "Анна", "Орлова", Role.EMPLOYEE),
    ("demo_mechanic1", "Илья", "Кузнецов", Role.MECHANIC),
    ("demo_mechanic2", "Михаил", "Волков", Role.MECHANIC),
    ("demo_admin", "Мария", "Соколова", Role.ADMINISTRATOR),
)
MACHINES = (
    ("Тракторы", "Универсальный трактор", "Беларус-82.1", "МТЗ", 2021, "Работы на небольших полях"),
    ("Тракторы", "Колёсный трактор", "Беларус-1221", "МТЗ", 2020, "Работа с почвообрабатывающими агрегатами"),
    ("Тракторы", "Тяговый трактор", "К-744Р", "Петербургский тракторный завод", 2018, "Тяжёлые полевые работы"),
    ("Комбайны", "Зерноуборочный комбайн", "ACROS 585", "Ростсельмаш", 2022, "Уборка зерновых культур"),
    ("Комбайны", "Зерноуборочный комбайн", "VECTOR 410", "Ростсельмаш", 2019, "Уборка средних участков"),
    ("Комбайны", "Зерноуборочный комбайн", "GS12", "Гомсельмаш", 2020, "Комбайн с зерновой жаткой"),
    ("Сеялки", "Зерновая сеялка", "СЗ-3,6", "Радиозавод", 2021, "Сев зерновых культур"),
    ("Сеялки", "Зерновая сеялка", "СЗ-5,4", "Радиозавод", 2023, "Сев на широких полях"),
    ("Сеялки", "Пропашная сеялка", "УПС-8", "Эльворти", 2018, "Точный высев пропашных культур"),
    ("Опрыскиватели", "Прицепной опрыскиватель", "ОП-2000", "АГРОМAШ", 2020, "Обработка полей растворами"),
    ("Опрыскиватели", "Навесной опрыскиватель", "ОН-600", "Заря", 2022, "Работа на малых участках"),
    ("Опрыскиватели", "Прицепной опрыскиватель", "Navigator 3000", "Hardi", 2021, "Обработка посевов на крупных участках"),
)
TYPES = ("Диагностика", "Плановое ТО", "Ремонт", "Замена расходных материалов")
# Состояния достигаются последовательными вызовами тех же операций, что и через API.
JOBS = (
    ("completed", 1, "normal", "Замена масла", "Заменены моторное масло и масляный фильтр.", "restored"),
    ("completed", 2, "high", "Проверка гидравлики", "Найдена утечка в распределителе. Требуется замена уплотнений.", "needs_service"),
    ("completed", 0, "normal", "Диагностика двигателя", "Измерены давление и компрессия, двигатель исправен.", "restored"),
    ("completed", 3, "low", "Замена фильтров", "Заменены топливные и воздушные фильтры.", "restored"),
    ("rejected", 0, "low", "Повторная диагностика", "Диагностика уже проведена по плану.", ""),
    ("rejected", 1, "normal", "Проверка перед выездом", "Запрос относится к другой машине.", ""),
    ("assigned", 1, "normal", "Настройка сошников", "Проверить глубину размещения семян.", ""),
    ("assigned", 2, "high", "Проверка привода", "Проверить привод высевающего аппарата.", ""),
    ("in_progress", 0, "high", "Диагностика дозатора", "Проверить неравномерный высев.", ""),
    ("in_progress", 3, "normal", "Замена форсунок", "Проверить и заменить форсунки на штанге.", ""),
    ("new", 1, "low", "Осмотр перед сезоном", "Выполнить плановый осмотр насоса и шлангов.", ""),
    ("new", 2, "high", "Ремонт регулятора давления", "Давление меняется при работе штанги.", ""),
)


class Command(BaseCommand):
    help = "Однократно добавить демонстрационный набор, не изменяя существующие записи."

    def add_arguments(self, parser):
        parser.add_argument("--credentials-file", default="tools/demo-credentials.txt",
                            help="Путь к новому файлу паролей внутри tools/.")

    def handle(self, *args, **options):
        root = settings.BASE_DIR.parent
        tools = (root / "tools").resolve()
        target = (root / options["credentials_file"]).resolve()
        if not target.is_relative_to(tools) or target == tools:
            raise CommandError("Файл паролей должен находиться внутри каталога tools/.")
        users = get_user_model().objects
        expected_emails = {name: f"{name}@techservice.example.invalid" for name, *_ in ACCOUNTS}
        inventory = [f"TS-DEMO-{i:02}" for i in range(1, len(MACHINES) + 1)]
        newly_written = False
        try:
            with transaction.atomic():
                existing = dict(users.filter(username__in=expected_emails).values_list("username", "email"))
                existing_numbers = set(Equipment.objects.filter(inventory_number__in=inventory)
                                       .values_list("inventory_number", flat=True))
                if existing == expected_emails and existing_numbers == set(inventory):
                    self.stdout.write("Демонстрационный набор уже создан. Данные и пароли сохранены.")
                    return
                if existing or existing_numbers:
                    raise CommandError("Демонстрационные логины или номера заняты. Существующие данные сохранены.")
                if target.exists():
                    raise CommandError("Файл паролей уже существует. Выберите новый путь внутри tools/.")
                call_command("setup_roles", stdout=StringIO())
                groups = {group.name: group for group in Group.objects.filter(name__in=Role)}
                if any(group.permissions.exists() for group in groups.values()):
                    raise CommandError("Предметные группы содержат дополнительные права. Проверьте конфигурацию.")
                demo_users, passwords = {}, {}
                for username, first, last, role in ACCOUNTS:
                    passwords[username] = secrets.token_urlsafe(24)
                    user = users.create_user(
                        username=username, password=passwords[username], first_name=first, last_name=last,
                        email=expected_emails[username], is_staff=role == Role.ADMINISTRATOR,
                    )
                    user.groups.add(groups[role])
                    demo_users[username] = user

                admin = demo_users["demo_admin"]
                grant_demo_admin_permissions(admin)
                machines = create_equipment(inventory)
                types = [MaintenanceType.objects.get_or_create(name=name)[0] for name in TYPES]
                create_jobs(demo_users, machines, types)
                target.parent.mkdir(parents=True, exist_ok=True)
                descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                newly_written = True
                with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                    for username, password in passwords.items():
                        file.write(f"{username}: {password}\n")
        except Exception:
            if newly_written:
                target.unlink(missing_ok=True)
            raise
        self.stdout.write(self.style.SUCCESS("Демонстрационный набор создан."))
        self.stdout.write(f"Пароли сохранены локально: {target.relative_to(root)}")


def grant_demo_admin_permissions(user):
    catalog = ("equipment", "equipmentcategory", "maintenancetype")
    codes = [f"{action}_{model}" for model in catalog for action in ("view", "add", "change", "delete")]
    subject = Permission.objects.filter(
        content_type__app_label="maintenance", codename__in=[*codes, "view_maintenancerequest", "view_maintenancerecord"]
    )
    users = Permission.objects.filter(content_type__app_label="auth", codename__in=("view_user", "change_user"))
    user.user_permissions.add(*subject, *users)


def create_equipment(inventory):
    categories = {
        label: EquipmentCategory.objects.get_or_create(name=label)[0]
        for label in sorted({row[0] for row in MACHINES})
    }
    return [
        Equipment.objects.create(
            category=categories[category], name=name, model=model, manufacturer=manufacturer,
            year=year, description=description, inventory_number=number,
        )
        for (category, name, model, manufacturer, year, description), number in zip(MACHINES, inventory, strict=True)
    ]


def create_jobs(users, machines, types):
    employee, admin = users["demo_employee"], users["demo_admin"]
    for index, (job, machine) in enumerate(zip(JOBS, machines, strict=True)):
        status, type_index, priority, title, note, result = job
        mechanic = users[f"demo_mechanic{index % 2 + 1}"]
        request = services.create_request(
            admin if index == 5 else employee, equipment=machine, maintenance_type=types[type_index],
            priority=priority, title=title, description=f"Требуется обслуживание машины {machine.inventory_number}.",
        )
        if status == "new":
            continue
        if status == "rejected":
            services.transition_request(admin, request.pk, "reject", rejection_reason=note)
            continue
        services.transition_request(admin, request.pk, "assign", mechanic_id=mechanic.pk)
        if status == "assigned":
            continue
        services.transition_request(mechanic, request.pk, "accept")
        if status == "completed":
            services.transition_request(
                mechanic, request.pk, "complete", work_description=note, result=result
            )
