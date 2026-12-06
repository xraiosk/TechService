from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.db import IntegrityError, OperationalError, close_old_connections, connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from . import services
from .api_errors import Conflict
from .models import Equipment, EquipmentCategory, MaintenanceRecord, MaintenanceRequest, MaintenanceType
from .permissions import Role


def make_user(username, role, **kwargs):
    user = get_user_model().objects.create_user(username=username, **kwargs)
    user.groups.add(Group.objects.get(name=role))
    return user


def make_equipment():
    category = EquipmentCategory.objects.create(name="Сеялки")
    return Equipment.objects.create(
        category=category, name="Сеялка", model="СЗ-3,6", manufacturer="Радиозавод",
        inventory_number="FLOW-01", year=2020,
    )


class WorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("setup_roles", stdout=StringIO())
        cls.employee = make_user("operator", Role.EMPLOYEE)
        cls.admin = make_user("manager", Role.ADMINISTRATOR)
        cls.mechanic = make_user("mechanic", Role.MECHANIC)
        cls.second = make_user("second", Role.MECHANIC)
        cls.inactive = make_user("inactive", Role.MECHANIC, is_active=False)
        cls.ambiguous = make_user("ambiguous", Role.MECHANIC)
        cls.ambiguous.groups.add(Group.objects.get(name=Role.EMPLOYEE))
        cls.machine = make_equipment()
        cls.kind = MaintenanceType.objects.create(name="Ремонт")

    def as_user(self, user):
        client = APIClient()
        client.force_login(user)
        return client

    def setUp(self):
        self.employee_api = self.as_user(self.employee)
        self.admin_api = self.as_user(self.admin)
        self.mechanic_api = self.as_user(self.mechanic)
        self.second_api = self.as_user(self.second)

    def create(self, **overrides):
        return self.employee_api.post("/api/requests/", {
            "equipment": self.machine.pk, "maintenance_type": self.kind.pk,
            "title": "Устранить неисправность", "description": "Нужна проверка.", **overrides,
        }, format="json")

    def action(self, client, pk, name, **data):
        return client.post(f"/api/requests/{pk}/{name}/", data, format="json")

    def assigned(self):
        pk = self.create().data["id"]
        self.assertEqual(self.action(self.admin_api, pk, "assign", mechanic_id=self.mechanic.pk).status_code, 200)
        return pk

    def working(self):
        pk = self.assigned()
        self.assertEqual(self.action(self.mechanic_api, pk, "accept").status_code, 200)
        return pk

    def assert_machine(self, status):
        self.machine.refresh_from_db()
        self.assertEqual(self.machine.status, status)

    def test_complete_workflow_and_history_visibility(self):
        created = self.create()
        self.assertEqual(created.status_code, 201)
        pk = created.data["id"]
        self.assertEqual(created.data["created_by"]["id"], self.employee.pk)
        self.assertEqual(created.data["status"], "new")
        self.assertNotIn("previous_equipment_status", created.data)
        self.assert_machine("needs_service")
        self.assertEqual(
            self.action(self.admin_api, pk, "assign", mechanic_id=self.mechanic.pk).data["status"], "assigned"
        )
        self.assert_machine("needs_service")
        self.assertEqual(self.action(self.mechanic_api, pk, "accept").data["status"], "in_progress")
        self.assert_machine("in_service")
        result = self.action(
            self.mechanic_api, pk, "complete", work_description="Заменены фильтры", result="restored"
        )
        self.assertEqual((result.status_code, result.data["status"]), (200, "completed"))
        self.assertEqual(result.data["completed_at"], result.data["record"]["performed_at"])
        self.assertEqual(result.data["record"]["performed_by"]["id"], self.mechanic.pk)
        self.assert_machine("operational")
        for client, count in ((self.employee_api, 1), (self.mechanic_api, 1), (self.admin_api, 1), (self.second_api, 0)):
            self.assertEqual(client.get("/api/maintenance-records/").data["count"], count)
        self.assertEqual(self.create().status_code, 201)

    def test_second_active_request_and_protected_create_fields(self):
        self.assertEqual(self.create(status="completed").status_code, 400)
        self.assertEqual(self.create(created_by=self.admin.pk).status_code, 400)
        self.assertEqual(self.create().status_code, 201)
        result = self.create()
        self.assertEqual((result.status_code, result.data["code"]), (409, "active_request_exists"))

    def test_reject_restores_status_and_preserves_history(self):
        pk = self.create().data["id"]
        self.assertEqual(self.action(self.admin_api, pk, "reject", rejection_reason=" ").status_code, 400)
        denied = self.action(self.employee_api, pk, "reject", rejection_reason="Нет")
        self.assertEqual(denied.status_code, 403)
        response = self.action(self.admin_api, pk, "reject", rejection_reason="Повторное сообщение")
        self.assertEqual(response.data["status"], "rejected")
        self.assertEqual(response.data["rejection_reason"], "Повторное сообщение")
        self.assert_machine("operational")
        self.assertEqual(self.admin_api.delete(f"/api/requests/{pk}/").status_code, 409)

    def test_delete_restores_previous_needs_service_for_employee_or_admin(self):
        url = f"/api/equipment/{self.machine.pk}/"
        self.assertEqual(self.admin_api.patch(url, {"status": "needs_service"}, format="json").status_code, 200)
        for client in (self.employee_api, self.admin_api):
            pk = self.create().data["id"]
            self.assertEqual(client.delete(f"/api/requests/{pk}/").status_code, 204)
            self.assert_machine("needs_service")
            self.assertFalse(MaintenanceRequest.objects.filter(pk=pk).exists())

    def test_invalid_assignment_and_reassignment_rules(self):
        pk = self.create().data["id"]
        for user in (self.employee, self.inactive, self.ambiguous):
            self.assertEqual(self.action(self.admin_api, pk, "assign", mechanic_id=user.pk).status_code, 400)
        self.assertEqual(self.action(self.admin_api, pk, "reassign", mechanic_id=self.second.pk).status_code, 409)
        self.assertEqual(self.action(self.admin_api, pk, "assign", mechanic_id=self.mechanic.pk).status_code, 200)
        self.assertEqual(self.action(self.admin_api, pk, "reassign", mechanic_id=self.mechanic.pk).status_code, 400)
        changed = self.action(self.admin_api, pk, "reassign", mechanic_id=self.second.pk)
        self.assertEqual(changed.data["assigned_to"]["id"], self.second.pk)
        self.assertEqual(self.action(self.mechanic_api, pk, "accept").status_code, 404)
        self.assertEqual(self.action(self.second_api, pk, "accept").status_code, 200)
        self.assertEqual(self.action(self.admin_api, pk, "reassign", mechanic_id=self.mechanic.pk).status_code, 409)

    def test_illegal_completion_and_delete_leave_state_unchanged(self):
        pk = self.assigned()
        valid = {"work_description": "Проверка", "result": "needs_service"}
        self.assertEqual(self.action(self.second_api, pk, "accept").status_code, 404)
        self.assertEqual(self.action(self.mechanic_api, pk, "complete", **valid).status_code, 409)
        self.assertEqual(self.employee_api.delete(f"/api/requests/{pk}/").status_code, 409)
        self.assertEqual(self.action(self.mechanic_api, pk, "accept").status_code, 200)
        self.assertEqual(self.action(self.second_api, pk, "complete", **valid).status_code, 404)
        self.assertEqual(self.action(self.admin_api, pk, "complete", **valid).status_code, 403)
        for invalid in ({"result": "restored"}, {"work_description": " ", "result": "restored"},
                        {"work_description": "Текст", "result": "invalid"}):
            self.assertEqual(self.action(self.mechanic_api, pk, "complete", **invalid).status_code, 400)
        self.assertEqual(self.admin_api.delete(f"/api/requests/{pk}/").status_code, 409)
        self.assert_machine("in_service")
        self.assertFalse(MaintenanceRecord.objects.exists())
        self.assertEqual(self.action(self.mechanic_api, pk, "complete", **valid).status_code, 200)
        self.assert_machine("needs_service")
        self.assertEqual(self.action(self.mechanic_api, pk, "complete", **valid).status_code, 409)
        self.assertEqual(self.admin_api.delete(f"/api/requests/{pk}/").status_code, 409)
        self.assertEqual(MaintenanceRecord.objects.count(), 1)

    def test_manual_status_in_api_and_admin(self):
        url = f"/api/equipment/{self.machine.pk}/"
        self.assertEqual(self.admin_api.patch(url, {"status": "needs_service"}, format="json").status_code, 200)
        self.assertEqual(self.admin_api.patch(url, {"status": "in_service"}, format="json").status_code, 400)
        self.working()
        changed = self.admin_api.patch(url, {"status": "operational"}, format="json")
        self.assertEqual((changed.status_code, changed.data["code"]), (409, "active_request_exists"))
        technical = get_user_model().objects.create_superuser(username="tech")
        admin = self.as_user(technical)
        detail = reverse("admin:maintenance_equipment_change", args=[self.machine.pk])
        form = {
            "category": self.machine.category_id, "name": self.machine.name,
            "model": self.machine.model, "manufacturer": self.machine.manufacturer,
            "inventory_number": self.machine.inventory_number, "year": self.machine.year,
            "manual_status": "operational",
        }
        response = admin.post(detail, form)
        self.assertIn("manual_status", response.context["adminform"].form.errors)
        self.assert_machine("in_service")
        free = Equipment.objects.create(
            category=self.machine.category, name="Свободная сеялка", model="Модель",
            manufacturer="Завод", inventory_number="FREE", year=2020,
        )
        detail = reverse("admin:maintenance_equipment_change", args=[free.pk])
        response = admin.post(detail, {**form, "inventory_number": "FREE", "manual_status": "needs_service"})
        self.assertEqual(response.status_code, 302)
        free.refresh_from_db()
        self.assertEqual(free.status, "needs_service")

    def test_write_failure_rolls_back_creation(self):
        with patch("maintenance.services.set_equipment_status", side_effect=IntegrityError("test")):
            with self.assertRaises(IntegrityError):
                services.create_request(
                    self.employee, equipment=self.machine, maintenance_type=self.kind,
                    title="Проверка отката", description="Описание",
                )
        self.assert_machine("operational")
        self.assertFalse(MaintenanceRequest.objects.exists())

    def test_write_failure_rolls_back_completion_and_record(self):
        pk = self.working()
        with patch("maintenance.services.set_equipment_status", side_effect=IntegrityError("test")):
            with self.assertRaises(IntegrityError):
                services.transition_request(
                    self.mechanic, pk, "complete", work_description="Описание", result="restored"
                )
        self.assert_machine("in_service")
        request = MaintenanceRequest.objects.get(pk=pk)
        self.assertEqual(request.status, "in_progress")
        self.assertIsNone(request.completed_at)
        self.assertFalse(MaintenanceRecord.objects.filter(request=request).exists())


class ConcurrentRequestTests(TransactionTestCase):
    def test_simultaneous_creations_cannot_leave_two_active_requests(self):
        call_command("setup_roles", stdout=StringIO())
        user = make_user("operator", Role.EMPLOYEE)
        machine = make_equipment()
        kind = MaintenanceType.objects.create(name="Плановое ТО")
        ready = Barrier(2)

        def create_after_barrier():
            close_old_connections()
            try:
                ready.wait(timeout=5)
                services.create_request(
                    user, equipment=machine, maintenance_type=kind, title="Проверка", description="Осмотр",
                )
                return "created"
            except Conflict:
                return "conflict"
            except OperationalError as error:
                name = getattr(error.__cause__, "sqlite_errorname", "")
                if not name.startswith(("SQLITE_BUSY", "SQLITE_LOCKED")):
                    raise
                return "busy"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = sorted([future.result(timeout=10) for future in (
                pool.submit(create_after_barrier), pool.submit(create_after_barrier)
            )])
        self.assertIn(outcomes, (["conflict", "created"], ["busy", "created"]))
        self.assertEqual(MaintenanceRequest.objects.filter(equipment=machine).count(), 1)
        machine.refresh_from_db()
        self.assertEqual(machine.status, "needs_service")
        self.assertEqual(MaintenanceRequest.objects.get(equipment=machine).previous_equipment_status, "operational")
