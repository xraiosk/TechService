from enum import StrEnum

from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import RequestStatus


class Role(StrEnum):
    EMPLOYEE = "Employee"
    MECHANIC = "Mechanic"
    ADMINISTRATOR = "Administrator"


def get_role(user):
    if not user.is_authenticated or not user.is_active:
        return None
    names = list(user.groups.filter(name__in=Role).values_list("name", flat=True))
    return Role(names[0]) if len(names) == 1 else None


REQUEST_ACTION_ROLES = {
    "list": frozenset(Role),
    "retrieve": frozenset(Role),
    "create": {Role.EMPLOYEE, Role.ADMINISTRATOR},
    "update": {Role.EMPLOYEE, Role.ADMINISTRATOR},
    "partial_update": {Role.EMPLOYEE, Role.ADMINISTRATOR},
    "destroy": {Role.EMPLOYEE, Role.ADMINISTRATOR},
    "assign": {Role.ADMINISTRATOR},
    "reassign": {Role.ADMINISTRATOR},
    "reject": {Role.ADMINISTRATOR},
    "accept": {Role.MECHANIC},
    "complete": {Role.MECHANIC},
}

REQUEST_ACTION_STATUSES = {
    "update": RequestStatus.NEW,
    "partial_update": RequestStatus.NEW,
    "destroy": RequestStatus.NEW,
    "assign": RequestStatus.NEW,
    "reassign": RequestStatus.ASSIGNED,
    "reject": RequestStatus.NEW,
    "accept": RequestStatus.ASSIGNED,
    "complete": RequestStatus.IN_PROGRESS,
}


def scope_requests(queryset, user):
    role = get_role(user)
    if role == Role.EMPLOYEE:
        return queryset.filter(created_by=user)
    if role == Role.MECHANIC:
        return queryset.filter(assigned_to=user)
    return queryset if role == Role.ADMINISTRATOR else queryset.none()


def scope_records(queryset, user):
    role = get_role(user)
    if role == Role.EMPLOYEE:
        return queryset.filter(request__created_by=user)
    if role == Role.MECHANIC:
        return queryset.filter(performed_by=user)
    return queryset if role == Role.ADMINISTRATOR else queryset.none()


class HasSubjectRole(BasePermission):
    def has_permission(self, request, view):
        return get_role(request.user) is not None


class CatalogPermission(BasePermission):
    def has_permission(self, request, view):
        role = get_role(request.user)
        return role is not None and (request.method in SAFE_METHODS or role == Role.ADMINISTRATOR)


class RequestPermission(BasePermission):
    def has_permission(self, request, view):
        return get_role(request.user) in REQUEST_ACTION_ROLES.get(view.action, ())

    def has_object_permission(self, request, view, obj):
        role = get_role(request.user)
        if role not in REQUEST_ACTION_ROLES.get(view.action, ()):
            return False
        if role == Role.EMPLOYEE and obj.created_by_id != request.user.pk:
            return False
        if role == Role.MECHANIC and obj.assigned_to_id != request.user.pk:
            return False
        expected_status = REQUEST_ACTION_STATUSES.get(view.action)
        return expected_status is None or obj.status == expected_status


class RecordPermission(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS and get_role(request.user) is not None

    def has_object_permission(self, request, view, obj):
        if request.method not in SAFE_METHODS:
            return False
        role = get_role(request.user)
        if role == Role.EMPLOYEE:
            return obj.request.created_by_id == request.user.pk
        if role == Role.MECHANIC:
            return obj.performed_by_id == request.user.pk
        return role == Role.ADMINISTRATOR


class AdministratorPermission(BasePermission):
    def has_permission(self, request, view):
        return get_role(request.user) == Role.ADMINISTRATOR
