from io import StringIO
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Group, Permission
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    Equipment, EquipmentCategory, EquipmentStatus, MaintenanceRecord,
    MaintenanceRequest, MaintenanceResult, MaintenanceType, RequestStatus,
)
from .permissions import (
    CatalogPermission, HasSubjectRole, RecordPermission, RequestPermission, Role,
    get_role, scope_records, scope_requests,
)


class RoleSetupTests(TestCase):
    def test_setup_roles_creates_exactly_three_groups(self):
        call_command("setup_roles", stdout=StringIO())
        self.assertSetEqual(set(Group.objects.values_list("name", flat=True)), set(Role))
        self.assertFalse(Permission.objects.filter(group__name__in=Role).exists())

    def test_setup_roles_preserves_ids_and_other_groups_when_repeated(self):
        Group.objects.create(name="External")
        call_command("setup_roles", stdout=StringIO())
        before = dict(Group.objects.values_list("name", "pk"))
        call_command("setup_roles", stdout=StringIO())
        self.assertEqual(dict(Group.objects.values_list("name", "pk")), before)


class SessionAuthTests(TestCase):
    password = "test-password-for-session"

    @classmethod
    def setUpTestData(cls):
        call_command("setup_roles", stdout=StringIO())
        cls.users = {}
        for role in Role:
            user = get_user_model().objects.create_user(
                username=role.value.lower(), password=cls.password, first_name="Тест"
            )
            user.groups.add(Group.objects.get(name=role))
            cls.users[role] = user

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)

    def token(self):
        response = self.client.get(reverse("session_auth:csrf"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("csrftoken", response.cookies)
        self.assertIn("no-store", response.headers["Cache-Control"])
        return response.json()["csrf_token"]

    def login(self, user=None, password=None, token=None):
        user = user or self.users[Role.EMPLOYEE]
        return self.client.post(reverse("session_auth:login"), {
            "username": user.username,
            "password": self.password if password is None else password,
        }, content_type="application/json", headers={"X-CSRFToken": token or self.token()})

    def test_login_rotates_csrf_and_sets_httponly_session_cookie(self):
        self.token()
        previous = self.client.cookies["csrftoken"].value
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json()), {"id", "username", "display_name", "role"})
        self.assertEqual(response.json()["role"], Role.EMPLOYEE)
        self.assertTrue(response.cookies["sessionid"]["httponly"])
        self.assertNotEqual(self.client.cookies["csrftoken"].value, previous)

    def test_wrong_password_and_inactive_user_return_generic_error(self):
        user = self.users[Role.EMPLOYEE]
        wrong = self.login(user, password="invalid")
        user.is_active = False
        user.save(update_fields=["is_active"])
        inactive = self.login(user)
        self.assertEqual((wrong.status_code, inactive.status_code), (403, 403))
        self.assertEqual(wrong.json(), inactive.json())
        self.assertEqual(inactive.json()["code"], "invalid_credentials")
        self.assertNotIn("sessionid", self.client.cookies)

    def test_login_rejects_missing_fields_and_invalid_json(self):
        headers = {"X-CSRFToken": self.token()}
        url = reverse("session_auth:login")
        result = self.client.post(url, {"password": 123}, content_type="application/json", headers=headers)
        self.assertEqual(result.status_code, 400)
        self.assertSetEqual(set(result.json()["fields"]), {"username", "password"})
        for body, code in (("{", "invalid_json"), ("[]", "invalid_fields")):
            with self.subTest(body=body):
                result = self.client.post(url, body, content_type="application/json", headers=headers)
                self.assertEqual(result.status_code, 400)
                self.assertEqual(result.json()["code"], code)

    def test_login_rejects_anonymous_post_without_valid_csrf(self):
        self.token()
        for headers in ({}, {"X-CSRFToken": "invalid"}, {
            "X-CSRFToken": self.token(), "Origin": "https://foreign.example",
        }):
            with self.subTest(headers=tuple(headers)):
                result = self.client.post(reverse("session_auth:login"), {
                    "username": self.users[Role.EMPLOYEE].username, "password": self.password,
                }, content_type="application/json", headers=headers)
                self.assertEqual(result.status_code, 403)
                self.assertEqual(result.json()["code"], "csrf_failed")

    def test_me_reports_each_subject_role(self):
        for role, user in self.users.items():
            with self.subTest(role=role):
                self.client = Client(enforce_csrf_checks=True)
                self.assertEqual(self.login(user).status_code, 200)
                response = self.client.get(reverse("session_auth:me"))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {
                    "id": user.pk, "username": user.username, "display_name": "Тест", "role": role,
                })

    def test_anonymous_me_and_logout_require_authentication(self):
        for response in (
            self.client.get(reverse("session_auth:me")),
            self.client.post(reverse("session_auth:logout")),
        ):
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.json()["code"], "authentication_required")

    def test_login_and_me_require_exactly_one_role(self):
        user = self.users[Role.EMPLOYEE]
        user.groups.clear()
        for groups in ((), tuple(Group.objects.filter(name__in=[Role.EMPLOYEE, Role.MECHANIC]))):
            user.groups.set(groups)
            with self.subTest(groups=len(groups)):
                outcome = self.login(user)
                self.assertEqual(outcome.status_code, 403)
                self.assertEqual(outcome.json()["code"], "role_forbidden")
                self.client.force_login(user)
                outcome = self.client.get(reverse("session_auth:me"))
                self.assertEqual(outcome.status_code, 403)
                self.assertEqual(outcome.json()["code"], "role_forbidden")
                self.client = Client(enforce_csrf_checks=True)

    def test_logout_requires_new_csrf_token_and_invalidates_session(self):
        old_token = self.token()
        self.assertEqual(self.login(token=old_token).status_code, 200)
        url = reverse("session_auth:logout")
        for headers in ({}, {"X-CSRFToken": old_token}):
            response = self.client.post(url, headers=headers)
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.json()["code"], "csrf_failed")
        response = self.client.post(url, headers={"X-CSRFToken": self.token()})
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        self.assertEqual(self.client.get(reverse("session_auth:me")).status_code, 403)

    def test_existing_session_can_logout_after_losing_role(self):
        user = self.users[Role.EMPLOYEE]
        self.assertEqual(self.login(user).status_code, 200)
        user.groups.clear()
        result = self.client.post(reverse("session_auth:logout"), headers={"X-CSRFToken": self.token()})
        self.assertEqual(result.status_code, 204)

    def test_second_login_returns_conflict(self):
        self.assertEqual(self.login().status_code, 200)
        result = self.login()
        self.assertEqual((result.status_code, result.json()["code"]), (409, "already_authenticated"))


class PermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("setup_roles", stdout=StringIO())
        users = get_user_model().objects
        cls.employee = users.create_user(username="employee")
        cls.other = users.create_user(username="other")
        cls.mechanic = users.create_user(username="mechanic")
        cls.admin = users.create_user(username="administrator")
        cls.root = users.create_superuser(username="technical")
        cls.no_role = users.create_user(username="unassigned")
        for user, role in (
            (cls.employee, Role.EMPLOYEE), (cls.other, Role.EMPLOYEE),
            (cls.mechanic, Role.MECHANIC), (cls.admin, Role.ADMINISTRATOR),
        ):
            user.groups.add(Group.objects.get(name=role))
        category = EquipmentCategory.objects.create(name="Тракторы")
        equipment = Equipment.objects.create(
            category=category, name="Трактор", model="МТЗ", manufacturer="МТЗ",
            inventory_number="ACL-001", year=2020,
        )
        maintenance_type = MaintenanceType.objects.create(name="Ремонт")
        now = timezone.now()
        cls.completed = MaintenanceRequest.objects.create(
            equipment=equipment, maintenance_type=maintenance_type,
            created_by=cls.employee, assigned_to=cls.mechanic, status=RequestStatus.COMPLETED,
            title="История", description="Работы", completed_at=now,
            previous_equipment_status=EquipmentStatus.OPERATIONAL,
        )
        cls.record = MaintenanceRecord.objects.create(
            request=cls.completed, performed_by=cls.mechanic, performed_at=now,
            work_description="Ремонт", result=MaintenanceResult.RESTORED,
        )

    def allowed(self, user, action, obj=None):
        permission = RequestPermission()
        request = SimpleNamespace(user=user)
        view = SimpleNamespace(action=action)
        return permission.has_permission(request, view) and (
            obj is None or permission.has_object_permission(request, view, obj)
        )

    def request_object(self, status, owner=None, assignee=None):
        return SimpleNamespace(
            status=status, created_by_id=(owner or self.employee).pk,
            assigned_to_id=assignee.pk if assignee else None,
        )

    def test_catalogue_permissions_and_role_resolution(self):
        permission = CatalogPermission()
        for user, role in (
            (self.employee, Role.EMPLOYEE), (self.mechanic, Role.MECHANIC), (self.admin, Role.ADMINISTRATOR)
        ):
            with self.subTest(role=role):
                self.assertEqual(get_role(user), role)
                self.assertTrue(permission.has_permission(SimpleNamespace(user=user, method="GET"), None))
                self.assertEqual(
                    permission.has_permission(SimpleNamespace(user=user, method="POST"), None),
                    role == Role.ADMINISTRATOR,
                )
        self.assertFalse(HasSubjectRole().has_permission(SimpleNamespace(user=AnonymousUser()), None))

    def test_employee_request_ownership_and_new_status(self):
        new = self.request_object(RequestStatus.NEW)
        assigned = self.request_object(RequestStatus.ASSIGNED, assignee=self.mechanic)
        self.assertTrue(self.allowed(self.employee, "create"))
        self.assertTrue(self.allowed(self.employee, "retrieve", assigned))
        for action in ("update", "partial_update", "destroy"):
            with self.subTest(action=action):
                self.assertTrue(self.allowed(self.employee, action, new))
                self.assertFalse(self.allowed(self.employee, action, assigned))
                self.assertFalse(self.allowed(self.other, action, new))
        self.assertFalse(self.allowed(self.other, "retrieve", new))

    def test_mechanic_assignment_and_status(self):
        assigned = self.request_object(RequestStatus.ASSIGNED, assignee=self.mechanic)
        working = self.request_object(RequestStatus.IN_PROGRESS, assignee=self.mechanic)
        other = self.request_object(RequestStatus.ASSIGNED, assignee=self.other)
        self.assertTrue(self.allowed(self.mechanic, "retrieve", assigned))
        self.assertTrue(self.allowed(self.mechanic, "accept", assigned))
        self.assertTrue(self.allowed(self.mechanic, "complete", working))
        self.assertFalse(self.allowed(self.mechanic, "accept", other))
        self.assertFalse(self.allowed(self.mechanic, "retrieve", other))
        self.assertFalse(self.allowed(self.mechanic, "complete", assigned))
        self.assertFalse(self.allowed(self.mechanic, "create"))

    def test_administrator_can_manage_new_and_assigned_but_cannot_complete(self):
        new = self.request_object(RequestStatus.NEW, owner=self.other)
        assigned = self.request_object(RequestStatus.ASSIGNED, assignee=self.mechanic)
        working = self.request_object(RequestStatus.IN_PROGRESS, assignee=self.mechanic)
        for action in ("assign", "reject", "partial_update", "destroy"):
            with self.subTest(action=action):
                self.assertTrue(self.allowed(self.admin, action, new))
                self.assertFalse(self.allowed(self.admin, action, assigned))
        self.assertTrue(self.allowed(self.admin, "create"))
        self.assertTrue(self.allowed(self.admin, "reassign", assigned))
        self.assertFalse(self.allowed(self.admin, "reassign", working))
        self.assertFalse(self.allowed(self.admin, "complete", working))
        self.assertFalse(self.allowed(self.admin, "not_a_route", working))

    def test_roleless_inactive_and_ambiguous_users_have_no_access(self):
        for user in (self.no_role, self.root):
            self.assertIsNone(get_role(user))
            self.assertFalse(self.allowed(user, "list"))
        self.employee.is_active = False
        self.assertIsNone(get_role(self.employee))
        self.admin.groups.add(Group.objects.get(name=Role.MECHANIC))
        self.assertIsNone(get_role(self.admin))
        self.assertFalse(self.allowed(self.admin, "list"))

    def test_superuser_with_a_role_obeys_object_and_action_permissions(self):
        self.root.groups.add(Group.objects.get(name=Role.ADMINISTRATOR))
        working = self.request_object(RequestStatus.IN_PROGRESS, assignee=self.root)
        self.assertTrue(self.allowed(self.root, "retrieve", working))
        self.assertFalse(self.allowed(self.root, "complete", working))
        self.root.groups.set([Group.objects.get(name=Role.EMPLOYEE)])
        self.assertFalse(self.allowed(self.root, "retrieve", working))

    def test_request_and_history_scopes_and_record_ownership(self):
        for user, visible in (
            (self.employee, True), (self.mechanic, True), (self.admin, True),
            (self.other, False), (self.root, False),
        ):
            with self.subTest(user=user):
                self.assertEqual(scope_requests(MaintenanceRequest.objects.all(), user).exists(), visible)
                self.assertEqual(scope_records(MaintenanceRecord.objects.all(), user).exists(), visible)
                self.assertEqual(
                    RecordPermission().has_object_permission(
                        SimpleNamespace(user=user, method="GET"), None, self.record
                    ),
                    visible,
                )
        self.assertFalse(RecordPermission().has_permission(SimpleNamespace(user=self.admin, method="POST"), None))


class DelegatedAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("setup_roles", stdout=StringIO())
        users = get_user_model().objects
        cls.root = users.create_superuser(username="technical")
        cls.admin = users.create_user(username="delegated", is_staff=True)
        cls.standalone = users.create_user(username="staff-with-permissions", is_staff=True)
        cls.staff = users.create_user(username="protected-staff", is_staff=True)
        cls.target = users.create_user(username="ordinary")
        cls.privileged = users.create_user(username="privileged")
        cls.assigned = users.create_user(username="assigned-mechanic")
        cls.admin.groups.add(Group.objects.get(name=Role.ADMINISTRATOR))
        cls.assigned.groups.add(Group.objects.get(name=Role.MECHANIC))
        for user in (cls.admin, cls.standalone):
            user.user_permissions.add(*Permission.objects.filter(
                content_type__app_label="auth", codename__in=[
                    "change_user", "add_user", "delete_user", "change_group", "view_group",
                ],
            ))
        cls.privileged.user_permissions.add(Permission.objects.get(codename="view_user"))
        category = EquipmentCategory.objects.create(name="Комбайны")
        equipment = Equipment.objects.create(
            name="Комбайн", model="К-1", category=category, manufacturer="РСМ",
            inventory_number="ADM-001", year=2021,
        )
        MaintenanceRequest.objects.create(
            equipment=equipment, maintenance_type=MaintenanceType.objects.create(name="Диагностика"),
            created_by=cls.target, assigned_to=cls.assigned, status=RequestStatus.ASSIGNED,
            title="Проверка", description="Проверить агрегаты.",
            previous_equipment_status=EquipmentStatus.OPERATIONAL,
        )

    def setUp(self):
        self.client.force_login(self.admin)

    def user_url(self, user):
        return reverse("admin:auth_user_change", args=[user.pk])

    def test_delegated_edit_ignores_forged_technical_privileges(self):
        response = self.client.post(self.user_url(self.target), {
            "username": "altered", "first_name": "Оператор", "is_active": "on",
            "role": Group.objects.get(name=Role.EMPLOYEE).pk,
            "is_superuser": "on", "is_staff": "on",
            "groups": [Group.objects.get(name=Role.ADMINISTRATOR).pk],
            "user_permissions": [Permission.objects.get(codename="change_user").pk],
        })
        self.assertEqual(response.status_code, 302)
        self.target.refresh_from_db()
        self.assertEqual(self.target.username, "ordinary")
        self.assertEqual(self.target.first_name, "Оператор")
        self.assertEqual(get_role(self.target), Role.EMPLOYEE)
        self.assertFalse(self.target.is_superuser)
        self.assertFalse(self.target.is_staff)
        self.assertFalse(self.target.user_permissions.exists())

    def test_delegated_admin_cannot_select_administrator_role(self):
        response = self.client.post(self.user_url(self.target), {
            "is_active": "on", "role": Group.objects.get(name=Role.ADMINISTRATOR).pk,
        })
        self.assertIn("role", response.context["adminform"].form.errors)
        self.assertIsNone(get_role(self.target))

    def test_protected_accounts_are_hidden_and_not_editable(self):
        response = self.client.get(reverse("admin:auth_user_changelist"))
        visible_ids = {obj.pk for obj in response.context["cl"].queryset}
        self.assertIn(self.target.pk, visible_ids)
        for user in (self.root, self.admin, self.staff, self.privileged):
            with self.subTest(user=user):
                self.assertNotIn(user.pk, visible_ids)
                self.assertEqual(self.client.post(self.user_url(user), {"is_active": ""}).status_code, 302)
        self.root.refresh_from_db()
        self.assertTrue(self.root.is_active)

    def test_delegated_admin_cannot_manage_groups_passwords_or_delete_users(self):
        role = Group.objects.get(name=Role.EMPLOYEE)
        for route, args in (
            ("auth_group_changelist", []), ("auth_group_change", [role.pk]),
            ("auth_user_password_change", [self.target.pk]), ("auth_user_delete", [self.target.pk]),
            ("auth_user_add", []),
        ):
            with self.subTest(route=route):
                self.assertEqual(self.client.get(reverse(f"admin:{route}", args=args)).status_code, 403)

    def test_staff_without_role_cannot_manage_users_despite_django_permission(self):
        self.client.force_login(self.standalone)
        self.assertEqual(self.client.get(reverse("admin:auth_user_changelist")).status_code, 403)

    def test_active_mechanic_cannot_be_deactivated_or_reassigned_a_role(self):
        response = self.client.post(self.user_url(self.assigned), {
            "role": Group.objects.get(name=Role.EMPLOYEE).pk,
        })
        form = response.context["adminform"].form
        self.assertIn("is_active", form.errors)
        self.assertIn("role", form.errors)
        self.assigned.refresh_from_db()
        self.assertTrue(self.assigned.is_active)
        self.assertEqual(get_role(self.assigned), Role.MECHANIC)

    def test_technical_admin_cannot_remove_role_of_active_mechanic(self):
        self.client.force_login(self.root)
        response = self.client.post(self.user_url(self.assigned), {
            "username": self.assigned.username, "is_active": "on",
            "date_joined_0": "2026-01-01", "date_joined_1": "12:00:00",
            "groups": [Group.objects.get(name=Role.EMPLOYEE).pk],
        })
        self.assertIn("groups", response.context["adminform"].form.errors)
        self.assertEqual(get_role(self.assigned), Role.MECHANIC)

    def test_reserved_groups_cannot_be_changed_or_deleted_in_admin(self):
        self.client.force_login(self.root)
        group = Group.objects.get(name=Role.MECHANIC)
        for action in ("change", "delete"):
            with self.subTest(action=action):
                url = reverse(f"admin:auth_group_{action}", args=[group.pk])
                self.assertEqual(self.client.post(url, {"name": "Altered", "post": "yes"}).status_code, 403)
        group.refresh_from_db()
        self.assertEqual(group.name, Role.MECHANIC)
