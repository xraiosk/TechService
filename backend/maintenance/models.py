from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q


nonblank = RegexValidator(r"\S", "Введите хотя бы один непробельный символ.")


def current_year():
    return date.today().year


class EquipmentStatus(models.TextChoices):
    OPERATIONAL = "operational", "Исправна"
    NEEDS_SERVICE = "needs_service", "Требует обслуживания"
    IN_SERVICE = "in_service", "На обслуживании"


class RequestStatus(models.TextChoices):
    NEW = "new", "Новая"
    ASSIGNED = "assigned", "Назначена"
    IN_PROGRESS = "in_progress", "В работе"
    COMPLETED = "completed", "Завершена"
    REJECTED = "rejected", "Отклонена"


ACTIVE_REQUEST_STATUSES = (
    RequestStatus.NEW,
    RequestStatus.ASSIGNED,
    RequestStatus.IN_PROGRESS,
)


class RequestPriority(models.TextChoices):
    LOW = "low", "Низкий"
    NORMAL = "normal", "Обычный"
    HIGH = "high", "Высокий"


class MaintenanceResult(models.TextChoices):
    RESTORED = "restored", "Работоспособность восстановлена"
    NEEDS_SERVICE = "needs_service", "Требуется обслуживание"


class EquipmentCategory(models.Model):
    name = models.CharField("название", max_length=100, unique=True, validators=[nonblank])
    description = models.TextField("описание", blank=True)

    class Meta:
        verbose_name = "категория техники"
        verbose_name_plural = "категории техники"

    def __str__(self):
        return self.name


class Equipment(models.Model):
    category = models.ForeignKey(
        EquipmentCategory, models.PROTECT, related_name="equipment", verbose_name="категория"
    )
    name = models.CharField("название", max_length=150, validators=[nonblank])
    model = models.CharField("модель", max_length=100, validators=[nonblank])
    inventory_number = models.CharField(
        "инвентарный номер", max_length=50, unique=True, validators=[nonblank]
    )
    manufacturer = models.CharField("производитель", max_length=120, validators=[nonblank])
    year = models.PositiveSmallIntegerField(
        "год выпуска", validators=[MinValueValidator(1900), MaxValueValidator(current_year)]
    )
    status = models.CharField(
        "состояние", max_length=20, choices=EquipmentStatus, default=EquipmentStatus.OPERATIONAL
    )
    description = models.TextField("описание", blank=True)

    class Meta:
        verbose_name = "единица техники"
        verbose_name_plural = "техника"
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=EquipmentStatus.values),
                name="equipment_valid_status",
            ),
            models.CheckConstraint(condition=Q(year__gte=1900), name="equipment_year_gte_1900"),
        ]

    def __str__(self):
        return f"{self.name} ({self.inventory_number})"


class MaintenanceType(models.Model):
    name = models.CharField("название", max_length=100, unique=True, validators=[nonblank])
    description = models.TextField("описание", blank=True)

    class Meta:
        verbose_name = "вид обслуживания"
        verbose_name_plural = "виды обслуживания"

    def __str__(self):
        return self.name


class MaintenanceRequest(models.Model):
    equipment = models.ForeignKey(
        Equipment, models.PROTECT, related_name="maintenance_requests", verbose_name="техника"
    )
    maintenance_type = models.ForeignKey(
        MaintenanceType, models.PROTECT, related_name="requests", verbose_name="вид обслуживания"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        models.PROTECT,
        related_name="created_maintenance_requests",
        verbose_name="автор",
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        models.PROTECT,
        related_name="assigned_maintenance_requests",
        verbose_name="исполнитель",
        null=True,
        blank=True,
    )
    title = models.CharField("заголовок", max_length=200, validators=[nonblank])
    description = models.TextField("описание", validators=[nonblank])
    priority = models.CharField(
        "приоритет", max_length=10, choices=RequestPriority, default=RequestPriority.NORMAL
    )
    status = models.CharField(
        "статус", max_length=20, choices=RequestStatus, default=RequestStatus.NEW
    )
    previous_equipment_status = models.CharField(
        "предыдущее состояние техники", max_length=20, choices=EquipmentStatus
    )
    created_at = models.DateTimeField("создана", auto_now_add=True)
    updated_at = models.DateTimeField("обновлена", auto_now=True)
    completed_at = models.DateTimeField("завершена", null=True, blank=True)
    rejection_reason = models.TextField("причина отклонения", blank=True, validators=[nonblank])

    class Meta:
        verbose_name = "заявка на обслуживание"
        verbose_name_plural = "заявки на обслуживание"
        constraints = [
            models.UniqueConstraint(
                fields=["equipment"],
                condition=Q(status__in=ACTIVE_REQUEST_STATUSES),
                name="request_one_active_per_equipment",
            ),
            models.CheckConstraint(
                condition=Q(status__in=RequestStatus.values),
                name="request_valid_status",
            ),
            models.CheckConstraint(
                condition=Q(priority__in=RequestPriority.values),
                name="request_valid_priority",
            ),
            models.CheckConstraint(
                condition=Q(previous_equipment_status__in=EquipmentStatus.values),
                name="request_valid_previous_equipment_status",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status__in=[RequestStatus.NEW, RequestStatus.REJECTED], assigned_to__isnull=True)
                    | Q(
                        status__in=[RequestStatus.ASSIGNED, RequestStatus.IN_PROGRESS, RequestStatus.COMPLETED],
                        assigned_to__isnull=False,
                    )
                ),
                name="request_assignee_matches_status",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status=RequestStatus.COMPLETED, completed_at__isnull=False)
                    | (~Q(status=RequestStatus.COMPLETED) & Q(completed_at__isnull=True))
                ),
                name="request_completion_date_matches_status",
            ),
            models.CheckConstraint(
                condition=(
                    (Q(status=RequestStatus.REJECTED) & ~Q(rejection_reason=""))
                    | (~Q(status=RequestStatus.REJECTED) & Q(rejection_reason=""))
                ),
                name="request_rejection_reason_matches_status",
            ),
        ]

    def __str__(self):
        return f"{self.pk}: {self.title}" if self.pk else self.title


class MaintenanceRecord(models.Model):
    request = models.OneToOneField(
        MaintenanceRequest, models.PROTECT, related_name="record", verbose_name="заявка"
    )
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        models.PROTECT,
        related_name="maintenance_records",
        verbose_name="исполнитель",
    )
    work_description = models.TextField("описание работ", validators=[nonblank])
    performed_at = models.DateTimeField("время выполнения")
    result = models.CharField("результат", max_length=20, choices=MaintenanceResult)

    class Meta:
        verbose_name = "запись об обслуживании"
        verbose_name_plural = "записи об обслуживании"
        constraints = [
            models.CheckConstraint(
                condition=Q(result__in=MaintenanceResult.values),
                name="record_valid_result",
            ),
        ]

    def clean(self):
        super().clean()
        if self.request_id is None:
            return
        try:
            request = self.request
        except MaintenanceRequest.DoesNotExist:
            # ForeignKey validation reports the missing request.
            return

        errors = {}
        if request.status != RequestStatus.COMPLETED:
            errors["request"] = "Запись работ относится к завершённой заявке."
        else:
            if self.performed_by_id is not None and self.performed_by_id != request.assigned_to_id:
                errors["performed_by"] = "Исполнитель должен совпадать с исполнителем заявки."
            if self.performed_at is not None and self.performed_at != request.completed_at:
                errors["performed_at"] = "Время выполнения должно совпадать со временем завершения заявки."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"Обслуживание по заявке №{self.request_id}"
