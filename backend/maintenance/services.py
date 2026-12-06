from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .api_errors import Conflict
from .models import (
    ACTIVE_REQUEST_STATUSES, Equipment, EquipmentStatus, MaintenanceRecord, MaintenanceRequest,
    MaintenanceResult, RequestStatus,
)
from .permissions import REQUEST_ACTION_ROLES, REQUEST_ACTION_STATUSES, Role, get_role, scope_requests


def has_active_request(equipment_id):
    return MaintenanceRequest.objects.filter(
        equipment_id=equipment_id, status__in=ACTIVE_REQUEST_STATUSES
    ).exists()


def manual_status_blocked(equipment, status):
    if status == equipment.status:
        return False
    return status not in (EquipmentStatus.OPERATIONAL, EquipmentStatus.NEEDS_SERVICE) or has_active_request(equipment.pk)


def authorized_actor(actor, action):
    user = get_user_model().objects.filter(pk=actor.pk, is_active=True).first()
    if user is None or get_role(user) not in REQUEST_ACTION_ROLES[action]:
        raise PermissionDenied("Роль пользователя не допускает эту операцию.")
    return user


def mechanic_for_assignment(mechanic_id):
    user = get_user_model().objects.filter(pk=mechanic_id, is_active=True).first()
    if user is None or get_role(user) != Role.MECHANIC:
        raise ValidationError({"mechanic_id": "Выберите активного пользователя с единственной ролью Mechanic."})
    return user


def request_for_action(actor, request_id, action):
    user = authorized_actor(actor, action)
    request = get_object_or_404(scope_requests(MaintenanceRequest.objects.all(), user), pk=request_id)
    if request.status != REQUEST_ACTION_STATUSES[action]:
        raise Conflict("Текущий статус заявки не допускает эту операцию.", code="invalid_transition")
    return request


@transaction.atomic
def create_request(actor, *, equipment, maintenance_type, title, description, priority=None):
    user = authorized_actor(actor, "create")
    machine = get_object_or_404(Equipment, pk=equipment.pk)
    if has_active_request(machine.pk):
        raise Conflict("У этой техники уже есть активная заявка.", code="active_request_exists")
    request = MaintenanceRequest(
        equipment=machine, maintenance_type=maintenance_type, created_by=user,
        title=title, description=description, previous_equipment_status=machine.status,
    )
    if priority is not None:
        request.priority = priority
    request.full_clean()
    request.save()
    set_equipment_status(machine.pk, EquipmentStatus.NEEDS_SERVICE)
    return request


def set_equipment_status(equipment_id, status):
    Equipment.objects.filter(pk=equipment_id).update(status=status)


@transaction.atomic
def delete_request(actor, request_id):
    request = request_for_action(actor, request_id, "destroy")
    equipment_id, previous = request.equipment_id, request.previous_equipment_status
    request.delete()
    set_equipment_status(equipment_id, previous)


@transaction.atomic
def transition_request(actor, request_id, action, **data):
    request = request_for_action(actor, request_id, action)
    if action in ("assign", "reassign"):
        mechanic = mechanic_for_assignment(data["mechanic_id"])
        if request.assigned_to_id == mechanic.pk:
            raise ValidationError({"mechanic_id": "Выберите другого механика."})
        request.assigned_to = mechanic
        request.status = RequestStatus.ASSIGNED
        request.save(update_fields=("assigned_to", "status", "updated_at"))
    elif action == "reject":
        request.rejection_reason = data["rejection_reason"]
        request.status = RequestStatus.REJECTED
        request.full_clean()
        request.save(update_fields=("rejection_reason", "status", "updated_at"))
        set_equipment_status(request.equipment_id, request.previous_equipment_status)
    elif action == "accept":
        request.status = RequestStatus.IN_PROGRESS
        request.save(update_fields=("status", "updated_at"))
        set_equipment_status(request.equipment_id, EquipmentStatus.IN_SERVICE)
    elif action == "complete":
        complete_request(request, data["work_description"], data["result"])
    else:
        raise ValueError(f"Unknown transition: {action}")
    return request


def complete_request(request, description, result):
    if MaintenanceRecord.objects.filter(request=request).exists():
        raise Conflict("Запись обслуживания уже существует.", code="record_exists")
    request.completed_at = timezone.now()
    request.status = RequestStatus.COMPLETED
    request.save(update_fields=("completed_at", "status", "updated_at"))
    record = MaintenanceRecord(
        request=request, performed_by_id=request.assigned_to_id, performed_at=request.completed_at,
        work_description=description, result=result,
    )
    record.full_clean()
    record.save()
    machine_status = EquipmentStatus.OPERATIONAL if result == MaintenanceResult.RESTORED else EquipmentStatus.NEEDS_SERVICE
    set_equipment_status(request.equipment_id, machine_status)
