from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    ACTIVE_REQUEST_STATUSES,
    Equipment,
    EquipmentCategory,
    EquipmentStatus,
    MaintenanceRecord,
    MaintenanceRequest,
    MaintenanceResult,
    MaintenanceType,
    RequestPriority,
    RequestStatus,
    current_year,
)


class MaintenanceModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.employee = user_model.objects.create_user(username="employee")
        cls.mechanic = user_model.objects.create_user(username="mechanic")
        cls.category = EquipmentCategory.objects.create(name="Тракторы")
        cls.maintenance_type = MaintenanceType.objects.create(name="Плановое ТО")
        cls.equipment = Equipment.objects.create(
            category=cls.category,
            name="Трактор",
            model="МТЗ-82",
            inventory_number="INV-001",
            manufacturer="МТЗ",
            year=2020,
        )

    def make_request(self, status=RequestStatus.NEW, **fields):
        data = {
            "equipment": self.equipment,
            "maintenance_type": self.maintenance_type,
            "created_by": self.employee,
            "title": "Плановое обслуживание",
            "description": "Проверить техническое состояние.",
            "status": status,
            "previous_equipment_status": self.equipment.status,
        }
        if status in (RequestStatus.ASSIGNED, RequestStatus.IN_PROGRESS, RequestStatus.COMPLETED):
            data["assigned_to"] = self.mechanic
        if status == RequestStatus.COMPLETED:
            data["completed_at"] = timezone.now()
        if status == RequestStatus.REJECTED:
            data["rejection_reason"] = "Ошибочно выбрана машина."
        data.update(fields)
        return MaintenanceRequest(**data)

    def make_record(self, request, **fields):
        data = {
            "request": request,
            "performed_by": self.mechanic,
            "work_description": "Проверены узлы и заменены расходные материалы.",
            "performed_at": request.completed_at or timezone.now(),
            "result": MaintenanceResult.RESTORED,
        }
        data.update(fields)
        return MaintenanceRecord(**data)

    def test_create_category(self):
        category = EquipmentCategory.objects.get(pk=self.category.pk)
        self.assertEqual(category.name, "Тракторы")
        self.assertEqual(category.description, "")

    def test_create_equipment(self):
        equipment = Equipment.objects.get(pk=self.equipment.pk)
        equipment.full_clean()
        self.assertEqual(equipment.category, self.category)
        self.assertEqual(equipment.status, EquipmentStatus.OPERATIONAL)

    def test_create_maintenance_type(self):
        maintenance_type = MaintenanceType.objects.get(pk=self.maintenance_type.pk)
        self.assertEqual(maintenance_type.name, "Плановое ТО")
        self.assertEqual(maintenance_type.description, "")

    def test_create_request(self):
        request = self.make_request()
        request.full_clean()
        request.save()
        request.refresh_from_db()
        self.assertEqual(request.equipment, self.equipment)
        self.assertEqual(request.maintenance_type, self.maintenance_type)
        self.assertEqual(request.created_by, self.employee)
        self.assertIsNone(request.assigned_to)
        self.assertEqual(request.status, RequestStatus.NEW)
        self.assertEqual(request.priority, RequestPriority.NORMAL)
        self.assertEqual(request.previous_equipment_status, EquipmentStatus.OPERATIONAL)
        self.assertIsNotNone(request.created_at)
        self.assertGreaterEqual(request.updated_at, request.created_at)

    def test_create_record(self):
        request = self.make_request(RequestStatus.COMPLETED)
        request.full_clean()
        request.save()
        record = self.make_record(request)
        record.full_clean()
        record.save()
        self.assertEqual(request.record, record)
        self.assertEqual(record.performed_by, self.mechanic)
        self.assertEqual(record.performed_at, request.completed_at)
        self.assertEqual(record.result, MaintenanceResult.RESTORED)

    def test_inventory_number_unique(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Equipment.objects.create(
                category=self.category,
                name="Другой трактор",
                model="МТЗ-80",
                inventory_number=self.equipment.inventory_number,
                manufacturer="МТЗ",
                year=2019,
            )

    def test_reference_names_unique(self):
        for model, name in (
            (EquipmentCategory, self.category.name),
            (MaintenanceType, self.maintenance_type.name),
        ):
            with self.subTest(model=model.__name__):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    model.objects.create(name=name)

    def test_second_active_request_rejected_for_all_active_status_pairs(self):
        for first in ACTIVE_REQUEST_STATUSES:
            existing = self.make_request(first)
            existing.save()
            for second in ACTIVE_REQUEST_STATUSES:
                with self.subTest(first=first, second=second):
                    with self.assertRaises(IntegrityError), transaction.atomic():
                        self.make_request(second).save()
            existing.delete()

    def test_active_request_allowed_for_another_equipment(self):
        other = Equipment.objects.create(
            category=self.category, name="Трактор", model="МТЗ-82",
            inventory_number="INV-002", manufacturer="МТЗ", year=2020,
        )
        self.make_request().save()
        self.make_request(equipment=other).save()
        self.assertEqual(MaintenanceRequest.objects.count(), 2)

    def test_terminal_requests_do_not_prevent_new_request(self):
        complete = self.make_request(RequestStatus.COMPLETED)
        complete.save()
        self.make_record(complete).save()
        self.make_request(RequestStatus.REJECTED).save()
        new = self.make_request()
        new.full_clean()
        new.save()
        self.assertEqual(MaintenanceRequest.objects.filter(equipment=self.equipment).count(), 3)

    def test_record_unique_per_request(self):
        request = self.make_request(RequestStatus.COMPLETED)
        request.save()
        self.make_record(request).save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_record(request).save()

    def test_protect_applies_to_all_history_relationships(self):
        performer = get_user_model().objects.create_user(username="historical_performer")
        request = self.make_request(RequestStatus.COMPLETED, assigned_to=performer)
        request.save()
        record = self.make_record(request, performed_by=performer)
        record.save()
        assigned = self.make_request(RequestStatus.ASSIGNED)
        assigned.save()
        for parent, child in (
            (self.category, self.equipment),
            (self.equipment, request),
            (self.maintenance_type, request),
            (self.employee, request),
            (self.mechanic, assigned),
            (performer, record),
            (request, record),
        ):
            with self.subTest(parent=parent, child=child):
                with self.assertRaises(ProtectedError) as error:
                    parent.delete()
                self.assertIn(child, error.exception.protected_objects)

    def test_database_rejects_invalid_equipment_status_and_year(self):
        for fields in ({"status": "other"}, {"year": 1899}):
            with self.subTest(fields=fields):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Equipment.objects.filter(pk=self.equipment.pk).update(**fields)

    def test_database_rejects_invalid_request_fields(self):
        invalid_requests = (
            (RequestStatus.NEW, {"status": "other"}),
            (RequestStatus.NEW, {"priority": "other"}),
            (RequestStatus.NEW, {"previous_equipment_status": ""}),
            (RequestStatus.NEW, {"assigned_to": self.mechanic}),
            (RequestStatus.ASSIGNED, {"assigned_to": None}),
            (RequestStatus.IN_PROGRESS, {"assigned_to": None}),
            (RequestStatus.COMPLETED, {"assigned_to": None}),
            (RequestStatus.COMPLETED, {"completed_at": None}),
            (RequestStatus.NEW, {"completed_at": timezone.now()}),
            (RequestStatus.REJECTED, {"rejection_reason": ""}),
            (RequestStatus.REJECTED, {"assigned_to": self.mechanic}),
            (RequestStatus.NEW, {"rejection_reason": "Лишняя причина"}),
        )
        for status, fields in invalid_requests:
            data = self.make_request(status)
            for name, value in fields.items():
                setattr(data, name, value)
            with self.subTest(status=status, fields=fields):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    data.save()

    def test_database_rejects_invalid_result(self):
        request = self.make_request(RequestStatus.COMPLETED)
        request.save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_record(request, result="other").save()

    def test_model_validation_rejects_future_year_and_whitespace(self):
        invalid = (
            (EquipmentCategory(name=" \t"), "name"),
            (MaintenanceType(name=" \t"), "name"),
            (self.make_request(description=" \t"), "description"),
            (self.make_request(RequestStatus.REJECTED, rejection_reason=" \t"), "rejection_reason"),
        )
        self.equipment.year = current_year() + 1
        for model, field in (*invalid, (self.equipment, "year")):
            with self.subTest(model=type(model).__name__, field=field):
                with self.assertRaises(ValidationError) as error:
                    model.full_clean()
                self.assertIn(field, error.exception.message_dict)

    def test_record_validation_requires_completed_request(self):
        request = self.make_request()
        request.save()
        with self.assertRaises(ValidationError) as error:
            self.make_record(request).full_clean()
        self.assertIn("request", error.exception.message_dict)

    def test_record_validation_matches_performer_and_completion_time(self):
        request = self.make_request(RequestStatus.COMPLETED)
        request.save()
        record = self.make_record(
            request, performed_by=self.employee,
            performed_at=request.completed_at + timedelta(minutes=1),
            work_description=" \t",
        )
        with self.assertRaises(ValidationError) as error:
            record.full_clean()
        self.assertEqual(
            set(error.exception.message_dict), {"performed_by", "performed_at", "work_description"}
        )


class MaintenanceAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.admin = user_model.objects.create_superuser(username="admin")
        cls.mechanic = user_model.objects.create_user(username="mechanic")
        category = EquipmentCategory.objects.create(name="Комбайны")
        cls.equipment = Equipment.objects.create(
            category=category, name="Комбайн", model="РСМ", inventory_number="INV-003",
            manufacturer="РСМ", year=2020, status=EquipmentStatus.NEEDS_SERVICE,
        )
        maintenance_type = MaintenanceType.objects.create(name="Диагностика")
        cls.request = MaintenanceRequest.objects.create(
            equipment=cls.equipment, maintenance_type=maintenance_type,
            created_by=cls.admin, assigned_to=cls.mechanic, title="Диагностика",
            description="Проверить подачу топлива.", status=RequestStatus.ASSIGNED,
            previous_equipment_status=EquipmentStatus.OPERATIONAL,
        )
        completed_at = timezone.now()
        completed = MaintenanceRequest.objects.create(
            equipment=cls.equipment, maintenance_type=maintenance_type,
            created_by=cls.admin, assigned_to=cls.mechanic, title="Диагностика ранее",
            description="Проверка.", status=RequestStatus.COMPLETED,
            previous_equipment_status=EquipmentStatus.OPERATIONAL, completed_at=completed_at,
        )
        cls.record = MaintenanceRecord.objects.create(
            request=completed, performed_by=cls.mechanic, performed_at=completed_at,
            work_description="Работы выполнены.", result=MaintenanceResult.RESTORED,
        )

    def setUp(self):
        self.client.force_login(self.admin)

    def test_all_five_models_are_listed(self):
        for model in (EquipmentCategory, Equipment, MaintenanceType, MaintenanceRequest, MaintenanceRecord):
            with self.subTest(model=model.__name__):
                response = self.client.get(reverse(f"admin:maintenance_{model._meta.model_name}_changelist"))
                self.assertEqual(response.status_code, 200)

    def test_request_and_record_are_read_only_even_for_superuser(self):
        for obj in (self.request, self.record):
            name = f"admin:maintenance_{obj._meta.model_name}"
            detail = reverse(f"{name}_change", args=[obj.pk])
            with self.subTest(model=name):
                self.assertEqual(self.client.get(detail).status_code, 200)
                self.assertEqual(self.client.post(detail, {"status": RequestStatus.NEW}).status_code, 403)
                self.assertEqual(self.client.get(reverse(f"{name}_add")).status_code, 403)
                self.assertEqual(self.client.post(reverse(f"{name}_delete", args=[obj.pk])).status_code, 403)

    def test_equipment_status_ignores_forged_admin_form_field(self):
        url = reverse("admin:maintenance_equipment_change", args=[self.equipment.pk])
        response = self.client.post(url, {
            "category": self.equipment.category_id,
            "name": "Уточнённая модель",
            "inventory_number": self.equipment.inventory_number,
            "model": self.equipment.model,
            "manufacturer": self.equipment.manufacturer,
            "year": self.equipment.year,
            "status": EquipmentStatus.OPERATIONAL,
        })
        self.assertEqual(response.status_code, 302)
        self.equipment.refresh_from_db()
        self.assertEqual(self.equipment.status, EquipmentStatus.NEEDS_SERVICE)
        self.assertEqual(self.equipment.name, "Уточнённая модель")

    def test_admin_cannot_deactivate_assignee_of_active_request(self):
        url = reverse("admin:auth_user_change", args=[self.mechanic.pk])
        response = self.client.post(url, {
            "username": self.mechanic.username,
            "date_joined_0": "2026-01-01",
            "date_joined_1": "12:00:00",
        })
        self.assertFormError(
            response.context["adminform"].form, "is_active",
            "Нельзя деактивировать исполнителя активной заявки.",
        )
        self.mechanic.refresh_from_db()
        self.assertTrue(self.mechanic.is_active)
