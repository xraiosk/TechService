from django import forms
from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.forms import UserChangeForm
from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied, ValidationError

from .models import (
    ACTIVE_REQUEST_STATUSES,
    Equipment,
    EquipmentCategory,
    EquipmentStatus,
    MaintenanceRecord,
    MaintenanceRequest,
    MaintenanceType,
)


from .permissions import Role, get_role
from .services import manual_status_blocked


class EquipmentAdminForm(forms.ModelForm):
    manual_status = forms.ChoiceField(
        label="Установить состояние",
        choices=(("", "Сохранить текущее"), (EquipmentStatus.OPERATIONAL, "Исправна"),
                 (EquipmentStatus.NEEDS_SERVICE, "Требует обслуживания")),
        required=False,
    )

    class Meta:
        model = Equipment
        exclude = ("status",)

    def clean_manual_status(self):
        value = self.cleaned_data["manual_status"]
        if value and (not self.instance.pk or manual_status_blocked(self.instance, value)):
            raise ValidationError("Ручная смена состояния возможна только у техники без активной заявки.")
        return value

    def save(self, commit=True):
        if self.cleaned_data.get("manual_status"):
            self.instance.status = self.cleaned_data["manual_status"]
        return super().save(commit=commit)


class CatalogAdmin(admin.ModelAdmin):
    def has_module_permission(self, request):
        return self._can_manage_catalog(request) and super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        return self._can_manage_catalog(request) and super().has_view_permission(request, obj)

    def has_add_permission(self, request):
        return self._can_manage_catalog(request) and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return self._can_manage_catalog(request) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return self._can_manage_catalog(request) and super().has_delete_permission(request, obj)

    def _can_manage_catalog(self, request):
        return request.user.is_superuser or get_role(request.user) == Role.ADMINISTRATOR


@admin.register(EquipmentCategory)
class EquipmentCategoryAdmin(CatalogAdmin):
    list_display = ("name", "description")
    search_fields = ("name",)
    ordering = ("name",)


@admin.register(Equipment)
class EquipmentAdmin(CatalogAdmin):
    form = EquipmentAdminForm
    list_display = ("inventory_number", "name", "category", "model", "year", "status")
    list_filter = ("category", "status")
    search_fields = ("inventory_number", "name", "model", "manufacturer")
    ordering = ("inventory_number",)
    readonly_fields = ("status",)


@admin.register(MaintenanceType)
class MaintenanceTypeAdmin(CatalogAdmin):
    list_display = ("name", "description")
    search_fields = ("name",)
    ordering = ("name",)


class ViewOnlyAdmin(CatalogAdmin):
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MaintenanceRequest)
class MaintenanceRequestAdmin(ViewOnlyAdmin):
    list_display = ("id", "title", "equipment", "priority", "status", "assigned_to", "created_at")
    list_filter = ("status", "priority", "maintenance_type")
    list_select_related = ("equipment", "assigned_to")
    search_fields = ("title", "equipment__inventory_number", "created_by__username", "assigned_to__username")
    ordering = ("-created_at", "-pk")


@admin.register(MaintenanceRecord)
class MaintenanceRecordAdmin(ViewOnlyAdmin):
    list_display = ("request", "performed_by", "performed_at", "result")
    list_filter = ("result", "performed_at")
    list_select_related = ("request", "performed_by")
    search_fields = ("request__title", "request__equipment__inventory_number", "performed_by__username")
    ordering = ("-performed_at", "-pk")


def has_active_assignment(user):
    return user.assigned_maintenance_requests.filter(status__in=ACTIVE_REQUEST_STATUSES).exists()


class ActiveAssignmentFormMixin:
    def clean_is_active(self):
        is_active = self.cleaned_data["is_active"]
        if not is_active and has_active_assignment(self.instance):
            raise ValidationError("Нельзя деактивировать исполнителя активной заявки.")
        return is_active


class MaintenanceUserChangeForm(ActiveAssignmentFormMixin, UserChangeForm):
    def clean_groups(self):
        groups = self.cleaned_data["groups"]
        roles = {group.name for group in groups if group.name in set(Role)}
        if len(roles) > 1:
            raise ValidationError("Допустима только одна предметная роль.")
        if "groups" in self.changed_data and roles != {Role.MECHANIC} and has_active_assignment(self.instance):
            raise ValidationError("Нельзя изменить роль исполнителя активной заявки.")
        return groups


class DelegatedUserForm(ActiveAssignmentFormMixin, forms.ModelForm):
    role = forms.ModelChoiceField(
        label="Предметная роль",
        queryset=Group.objects.filter(
            name__in=(Role.EMPLOYEE, Role.MECHANIC), permissions__isnull=True
        ),
    )

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "is_active", "role")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial["role"] = self.instance.groups.filter(
            name__in=(Role.EMPLOYEE, Role.MECHANIC)
        ).values_list("pk", flat=True).first()

    def clean_role(self):
        group = self.cleaned_data["role"]
        if group.name != Role.MECHANIC and has_active_assignment(self.instance):
            raise ValidationError("Нельзя изменить роль исполнителя активной заявки.")
        return group

    def _save_m2m(self):
        super()._save_m2m()
        self.instance.groups.set([self.cleaned_data["role"]])


admin.site.unregister(User)
admin.site.unregister(Group)


@admin.register(User)
class MaintenanceUserAdmin(UserAdmin):
    form = MaintenanceUserChangeForm
    actions = None

    def _can_delegate(self, request):
        return request.user.is_staff and get_role(request.user) == Role.ADMINISTRATOR

    def get_queryset(self, request):
        users = super().get_queryset(request)
        if request.user.is_superuser:
            return users
        if not self._can_delegate(request):
            return users.none()
        return (
            users.filter(is_superuser=False, is_staff=False)
            .exclude(pk=request.user.pk)
            .exclude(user_permissions__isnull=False)
            .exclude(groups__permissions__isnull=False)
            .exclude(groups__in=Group.objects.exclude(name__in=(Role.EMPLOYEE, Role.MECHANIC)))
        )

    def _can_access(self, request, obj):
        return self._can_delegate(request) and (
            obj is None or self.get_queryset(request).filter(pk=obj.pk).exists()
        )

    def has_module_permission(self, request):
        return self.has_view_permission(request)

    def has_view_permission(self, request, obj=None):
        has_permission = super().has_view_permission(request, obj)
        return has_permission and (request.user.is_superuser or self._can_access(request, obj))

    def has_change_permission(self, request, obj=None):
        has_permission = super().has_change_permission(request, obj)
        return has_permission and (request.user.is_superuser or self._can_access(request, obj))

    def has_add_permission(self, request):
        return request.user.is_superuser and super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_delete_permission(request, obj)

    def get_fieldsets(self, request, obj=None):
        if request.user.is_superuser:
            return super().get_fieldsets(request, obj)
        return ((None, {"fields": ("username", "first_name", "last_name", "email", "is_active", "role")}),)

    def get_readonly_fields(self, request, obj=None):
        return () if request.user.is_superuser else ("username",)

    def get_form(self, request, obj=None, **kwargs):
        if not request.user.is_superuser:
            kwargs["form"] = DelegatedUserForm
        return super().get_form(request, obj, **kwargs)

    def user_change_password(self, request, id, form_url=""):
        if not request.user.is_superuser:
            raise PermissionDenied
        return super().user_change_password(request, id, form_url)


@admin.register(Group)
class MaintenanceGroupAdmin(GroupAdmin):
    actions = None

    def has_module_permission(self, request):
        return self.has_view_permission(request)

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_view_permission(request, obj)

    def has_add_permission(self, request):
        return request.user.is_superuser and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return (
            request.user.is_superuser
            and (obj is None or obj.name not in set(Role))
            and super().has_change_permission(request, obj)
        )

    def has_delete_permission(self, request, obj=None):
        return (
            request.user.is_superuser
            and (obj is None or obj.name not in set(Role))
            and super().has_delete_permission(request, obj)
        )
