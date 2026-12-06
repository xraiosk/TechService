from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from .models import (
    ACTIVE_REQUEST_STATUSES, Equipment, EquipmentCategory, MaintenanceRecord, MaintenanceRequest, MaintenanceType,
)
from .permissions import get_role


class SeedDemoTests(TestCase):
    def setUp(self):
        tools = settings.BASE_DIR.parent / "tools"
        tools.mkdir(exist_ok=True)
        folder = TemporaryDirectory(dir=tools)
        self.addCleanup(folder.cleanup)
        self.credentials_path = Path(folder.name) / "credentials.txt"
        self.output = StringIO()

    def seed(self):
        call_command("seed_demo", credentials_file=str(self.credentials_path), stdout=self.output)

    def test_seed_creates_complete_consistent_set(self):
        self.seed()
        self.assertEqual(EquipmentCategory.objects.count(), 4)
        self.assertEqual(MaintenanceType.objects.count(), 4)
        self.assertEqual(Equipment.objects.count(), 12)
        self.assertEqual(MaintenanceRequest.objects.count(), 12)
        self.assertEqual(MaintenanceRecord.objects.count(), 4)
        self.assertEqual(set(MaintenanceRecord.objects.values_list("result", flat=True)), {"restored", "needs_service"})
        self.assertEqual(set(MaintenanceRequest.objects.values_list("status", flat=True)),
                         {"new", "assigned", "in_progress", "completed", "rejected"})
        for machine in Equipment.objects.all():
            active = list(machine.maintenance_requests.filter(status__in=ACTIVE_REQUEST_STATUSES))
            self.assertLessEqual(len(active), 1)
            request = machine.maintenance_requests.get()
            expected = {
                "new": "needs_service", "assigned": "needs_service", "in_progress": "in_service",
                "rejected": request.previous_equipment_status,
            }.get(request.status)
            if request.status == "completed":
                self.assertEqual(request.record.performed_by_id, request.assigned_to_id)
                expected = "operational" if request.record.result == "restored" else "needs_service"
            if request.status == "rejected":
                self.assertTrue(request.rejection_reason)
            self.assertEqual(machine.status, expected)
        self.assertTrue(Equipment.objects.exclude(maintenance_requests__status__in=ACTIVE_REQUEST_STATUSES).exists())

    def test_repeat_preserves_user_modifications_passwords_and_unrelated_data(self):
        category = EquipmentCategory.objects.create(name="Тракторы", description="Описание предприятия")
        user_model = get_user_model()
        external = user_model.objects.create_user(username="external")
        self.seed()
        account = user_model.objects.get(username="demo_employee")
        passwords = self.credentials_path.read_bytes()
        equipment = Equipment.objects.get(inventory_number="TS-DEMO-01")
        equipment.description = "Обновлённое описание"
        equipment.save(update_fields=["description"])
        self.seed()
        self.assertEqual(self.credentials_path.read_bytes(), passwords)
        self.assertEqual(user_model.objects.get(pk=account.pk).password, account.password)
        self.assertTrue(user_model.objects.filter(pk=external.pk).exists())
        self.assertEqual(EquipmentCategory.objects.get(pk=category.pk).description, "Описание предприятия")
        self.assertEqual(Equipment.objects.get(pk=equipment.pk).description, "Обновлённое описание")
        self.assertEqual(MaintenanceRequest.objects.count(), 12)

    def test_collision_preserves_existing_account_and_leaves_no_partial_set(self):
        existing = get_user_model().objects.create_user(username="demo_mechanic1")
        with self.assertRaises(CommandError):
            self.seed()
        self.assertTrue(get_user_model().objects.filter(pk=existing.pk).exists())
        self.assertEqual(Equipment.objects.count(), 0)
        self.assertFalse(self.credentials_path.exists())

    def test_preexisting_credentials_file_is_not_overwritten(self):
        self.credentials_path.write_text("existing", encoding="utf-8")
        with self.assertRaises(CommandError):
            self.seed()
        self.assertEqual(self.credentials_path.read_text(encoding="utf-8"), "existing")
        self.assertEqual(get_user_model().objects.count(), 0)

    def test_accounts_login_and_role_scope_and_admin_delegation(self):
        self.seed()
        passwords = dict(line.split(": ", 1) for line in self.credentials_path.read_text(encoding="utf-8").splitlines())
        for username, expected_role, count in (
            ("demo_employee", "Employee", 11), ("demo_mechanic1", "Mechanic", 4),
            ("demo_mechanic2", "Mechanic", 4), ("demo_admin", "Administrator", 12),
        ):
            with self.subTest(username=username):
                client = APIClient(enforce_csrf_checks=True)
                token = client.get("/api/auth/csrf/").data["csrf_token"]
                response = client.post("/api/auth/login/", {
                    "username": username, "password": passwords[username],
                }, format="json", HTTP_X_CSRFTOKEN=token)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["role"], expected_role)
                self.assertEqual(client.get("/api/requests/").data["count"], count)
                user = get_user_model().objects.get(username=username)
                self.assertFalse(user.is_superuser)
                self.assertEqual(get_role(user), expected_role)
                if username == "demo_admin":
                    self.assertEqual(client.get(reverse("admin:auth_user_changelist")).status_code, 200)
                    self.assertEqual(client.get(reverse("admin:auth_group_changelist")).status_code, 403)
