from collections.abc import Mapping

from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import (
    Equipment, EquipmentCategory, EquipmentStatus, MaintenanceRecord, MaintenanceRequest,
    MaintenanceResult, MaintenanceType,
)
from .services import manual_status_blocked
from .api_errors import Conflict


class StrictInput:
    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            unknown = set(data) - {name for name, field in self.fields.items() if not field.read_only}
            if unknown:
                raise serializers.ValidationError(
                    {name: ["Поле недоступно для записи."] for name in sorted(unknown)}
                )
        return super().to_internal_value(data)


class ReferenceSerializer(StrictInput, serializers.ModelSerializer):
    class Meta:
        fields = ("id", "name", "description")
        extra_kwargs = {"name": {"validators": []}}


class CategorySerializer(ReferenceSerializer):
    class Meta(ReferenceSerializer.Meta):
        model = EquipmentCategory


class MaintenanceTypeSerializer(ReferenceSerializer):
    class Meta(ReferenceSerializer.Meta):
        model = MaintenanceType


class EquipmentSerializer(StrictInput, serializers.ModelSerializer):
    class Meta:
        model = Equipment
        fields = ("id", "category", "name", "model", "inventory_number", "manufacturer", "year", "status", "description")
        read_only_fields = ("status",)
        extra_kwargs = {"inventory_number": {"validators": []}}


class UserSummarySerializer(serializers.ModelSerializer):
    display_name = serializers.SerializerMethodField()

    class Meta:
        model = get_user_model()
        fields = ("id", "username", "display_name")

    def get_display_name(self, user):
        return user.get_full_name() or user.get_username()


class RecordSerializer(serializers.ModelSerializer):
    performed_by = UserSummarySerializer(read_only=True)

    class Meta:
        model = MaintenanceRecord
        fields = ("id", "request", "performed_by", "work_description", "performed_at", "result")


class RequestSerializer(serializers.ModelSerializer):
    created_by = UserSummarySerializer(read_only=True)
    assigned_to = UserSummarySerializer(read_only=True)
    record = RecordSerializer(read_only=True, allow_null=True)

    class Meta:
        model = MaintenanceRequest
        fields = (
            "id", "equipment", "maintenance_type", "created_by", "assigned_to", "title", "description",
            "priority", "status", "created_at", "updated_at", "completed_at", "rejection_reason", "record",
        )


class RequestEditSerializer(StrictInput, serializers.ModelSerializer):
    class Meta:
        model = MaintenanceRequest
        fields = ("maintenance_type", "title", "description", "priority")


class RequestCreateSerializer(RequestEditSerializer):
    class Meta(RequestEditSerializer.Meta):
        fields = ("equipment", *RequestEditSerializer.Meta.fields)


class EquipmentEditSerializer(EquipmentSerializer):
    status = serializers.ChoiceField(
        choices=(EquipmentStatus.OPERATIONAL, EquipmentStatus.NEEDS_SERVICE), required=False
    )

    def validate_status(self, status):
        if manual_status_blocked(self.instance, status):
            raise Conflict("Нельзя менять состояние техники при активной заявке.", code="active_request_exists")
        return status


class AssignSerializer(StrictInput, serializers.Serializer):
    mechanic_id = serializers.IntegerField(min_value=1, max_value=9223372036854775807)


class RejectSerializer(StrictInput, serializers.Serializer):
    rejection_reason = serializers.CharField()


class CompleteSerializer(StrictInput, serializers.Serializer):
    work_description = serializers.CharField()
    result = serializers.ChoiceField(choices=MaintenanceResult)


class AcceptSerializer(StrictInput, serializers.Serializer):
    pass
