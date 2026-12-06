from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Equipment, EquipmentCategory, MaintenanceRecord, MaintenanceRequest, MaintenanceType
from .permissions import Role


class CatalogApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("setup_roles", stdout=StringIO())
        cls.admin = cls.make_user("manager", Role.ADMINISTRATOR)
        cls.employee = cls.make_user("worker", Role.EMPLOYEE)
        cls.other = cls.make_user("other", Role.EMPLOYEE)
        cls.mechanic = cls.make_user("mechanic", Role.MECHANIC)
        cls.ambiguous = cls.make_user("ambiguous", Role.MECHANIC)
        cls.ambiguous.groups.add(Group.objects.get(name=Role.EMPLOYEE))
        cls.inactive = cls.make_user("inactive", Role.MECHANIC, is_active=False)
        cls.category = EquipmentCategory.objects.create(name="Тракторы")
        cls.kind = MaintenanceType.objects.create(name="Ремонт")
        cls.equipment = Equipment.objects.create(
            category=cls.category, name="Трактор", model="МТЗ", manufacturer="МТЗ",
            inventory_number="INV-A1", year=2020,
        )
        now = timezone.now()
        cls.completed = MaintenanceRequest.objects.create(
            equipment=cls.equipment, maintenance_type=cls.kind, created_by=cls.employee,
            assigned_to=cls.mechanic, title="Замена масла", description="Описание", status="completed",
            previous_equipment_status="operational", completed_at=now,
        )
        cls.record = MaintenanceRecord.objects.create(
            request=cls.completed, performed_by=cls.mechanic, performed_at=now,
            work_description="Заменено масло", result="restored",
        )
        cls.new_request = MaintenanceRequest.objects.create(
            equipment=cls.equipment, maintenance_type=cls.kind, created_by=cls.other,
            title="Проверка", description="Описание", priority="high", previous_equipment_status="operational",
        )

    @staticmethod
    def make_user(username, role, **kwargs):
        user = get_user_model().objects.create_user(username=username, **kwargs)
        user.groups.add(Group.objects.get(name=role))
        return user

    def as_user(self, user):
        client = APIClient()
        client.force_login(user)
        return client

    def equipment_payload(self, **kwargs):
        return {
            "category": self.category.pk, "name": "Комбайн", "model": "РСМ",
            "manufacturer": "РСМ", "inventory_number": "INV-B2", "year": 2021, **kwargs,
        }

    def test_reference_crud(self):
        client = self.as_user(self.admin)
        for endpoint in ("equipment-categories", "maintenance-types"):
            with self.subTest(endpoint=endpoint):
                base = f"/api/{endpoint}/"
                response = client.post(base, {"name": "Справочник"}, format="json")
                self.assertEqual(response.status_code, 201)
                detail = f"{base}{response.data['id']}/"
                self.assertEqual(client.get(detail).data["name"], "Справочник")
                self.assertEqual(client.patch(detail, {"description": "Исправлено"}, format="json").status_code, 200)
                self.assertEqual(client.delete(detail).status_code, 204)
                self.assertEqual(client.get(detail).status_code, 404)

    def test_reference_duplicates_blank_and_protected_delete(self):
        client = self.as_user(self.admin)
        for endpoint, obj in (("equipment-categories", self.category), ("maintenance-types", self.kind)):
            with self.subTest(endpoint=endpoint):
                base = f"/api/{endpoint}/"
                self.assertEqual(client.post(base, {"name": obj.name}, format="json").status_code, 409)
                self.assertEqual(client.post(base, {"name": "  "}, format="json").status_code, 400)
                response = client.delete(f"{base}{obj.pk}/")
                self.assertEqual((response.status_code, response.data["code"]), (409, "protected_relation"))

    def test_equipment_crud_and_inventory_number_conflict(self):
        client = self.as_user(self.admin)
        base = "/api/equipment/"
        response = client.post(base, self.equipment_payload(), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "operational")
        detail = f"{base}{response.data['id']}/"
        self.assertEqual(client.get(detail).data["inventory_number"], "INV-B2")
        self.assertEqual(client.patch(detail, {"name": "Комбайн 2"}, format="json").status_code, 200)
        self.assertEqual(client.post(base, self.equipment_payload(), format="json").status_code, 409)
        self.assertEqual(client.delete(f"{base}{self.equipment.pk}/").status_code, 409)
        self.assertEqual(client.delete(detail).status_code, 204)

    def test_catalogue_permissions_and_validation(self):
        employee = self.as_user(self.employee)
        admin = self.as_user(self.admin)
        self.assertEqual(employee.get("/api/equipment/").status_code, 200)
        self.assertEqual(employee.post("/api/equipment/", self.equipment_payload(), format="json").status_code, 403)
        self.assertEqual(APIClient().get("/api/equipment/").data["code"], "authentication_required")
        for payload in (
            self.equipment_payload(year=1899), self.equipment_payload(year=2099),
            self.equipment_payload(category=999999), self.equipment_payload(status="in_service"),
        ):
            self.assertEqual(admin.post("/api/equipment/", payload, format="json").status_code, 400)

    def test_equipment_search_filter_order_and_pagination(self):
        client = self.as_user(self.admin)
        client.post("/api/equipment/", self.equipment_payload(), format="json")
        result = client.get("/api/equipment/", {"ordering": "-year", "page_size": 1})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data["count"], 2)
        self.assertEqual(result.data["results"][0]["inventory_number"], "INV-B2")
        self.assertIsNotNone(result.data["next"])
        result = client.get("/api/equipment/", {"category": self.category.pk, "search": "inv-a1", "status": "operational"})
        self.assertEqual([row["id"] for row in result.data["results"]], [self.equipment.pk])
        for bad in ({"ordering": "unknown"}, {"status": "unknown"}, {"category": "wrong"}, {"page_size": 101}):
            self.assertEqual(client.get("/api/equipment/", bad).status_code, 400)
        self.assertEqual(client.get("/api/equipment/", {"page": 50}).status_code, 404)

    def test_request_visibility_and_detail(self):
        for user, visible in (
            (self.employee, {self.completed.pk}), (self.mechanic, {self.completed.pk}),
            (self.other, {self.new_request.pk}), (self.admin, {self.new_request.pk, self.completed.pk}),
        ):
            with self.subTest(user=user):
                client = self.as_user(user)
                result = client.get("/api/requests/")
                self.assertEqual({row["id"] for row in result.data["results"]}, visible)
                self.assertEqual(client.get(f"/api/requests/{self.new_request.pk}/").status_code,
                                 200 if self.new_request.pk in visible else 404)

    def test_request_search_filters_and_priority_order(self):
        client = self.as_user(self.admin)
        result = client.get("/api/requests/", {"equipment": self.equipment.pk, "search": "inv-a1", "ordering": "-priority"})
        self.assertEqual([row["id"] for row in result.data["results"]], [self.new_request.pk, self.completed.pk])
        result = client.get("/api/requests/", {"status": "completed", "priority": "normal", "maintenance_type": self.kind.pk})
        self.assertEqual(result.data["results"][0]["record"]["id"], self.record.pk)
        self.assertEqual(client.get("/api/requests/", {"priority": "invalid"}).status_code, 400)

    def test_patch_new_request_protects_fields(self):
        endpoint = f"/api/requests/{self.new_request.pk}/"
        owner = self.as_user(self.other)
        response = owner.patch(endpoint, {"title": "Уточнение", "priority": "low"}, format="json")
        self.assertEqual((response.status_code, response.data["title"]), (200, "Уточнение"))
        for field in ("equipment", "created_by", "assigned_to", "status",
                      "previous_equipment_status", "completed_at", "rejection_reason", "updated_at"):
            self.assertEqual(owner.patch(endpoint, {field: "new"}, format="json").status_code, 400)
        self.assertEqual(self.as_user(self.employee).patch(endpoint, {"title": "Чужая"}, format="json").status_code, 404)
        self.assertEqual(self.as_user(self.mechanic).patch(endpoint, {"title": "Чужая"}, format="json").status_code, 403)
        result = self.as_user(self.admin).patch(f"/api/requests/{self.completed.pk}/", {"title": "Поздно"}, format="json")
        self.assertEqual((result.status_code, result.data["code"]), (409, "invalid_transition"))

    def test_history_visibility_and_immutable_api(self):
        url = f"/api/maintenance-records/{self.record.pk}/"
        self.assertEqual(self.as_user(self.employee).get(url).status_code, 200)
        self.assertEqual(self.as_user(self.mechanic).get(url).status_code, 200)
        self.assertEqual(self.as_user(self.other).get(url).status_code, 404)
        admin = self.as_user(self.admin)
        self.assertEqual(admin.patch(url, {"result": "needs_service"}, format="json").status_code, 403)
        self.assertEqual(admin.delete(url).status_code, 403)
        result = admin.get("/api/maintenance-records/", {"equipment": self.equipment.pk, "result": "restored"})
        self.assertEqual(result.data["count"], 1)
        self.assertEqual(admin.get("/api/maintenance-records/", {"performed_from": "2026-02-02", "performed_to": "2026-01-01"}).status_code, 400)

    def test_mechanics_and_dashboard_scope(self):
        admin = self.as_user(self.admin)
        result = admin.get("/api/mechanics/")
        self.assertEqual(result.data["results"], [{"id": self.mechanic.pk, "username": "mechanic", "display_name": "mechanic"}])
        employee = self.as_user(self.employee)
        self.assertEqual(employee.get("/api/mechanics/").status_code, 403)
        result = employee.get("/api/dashboard/").data
        self.assertEqual((result["equipment_count"], result["active_requests_count"], result["completed_requests_count"]), (1, 0, 1))
        self.assertEqual([row["id"] for row in result["recent_requests"]], [self.completed.pk])
        self.assertEqual(admin.get("/api/dashboard/").data["active_requests_count"], 1)
