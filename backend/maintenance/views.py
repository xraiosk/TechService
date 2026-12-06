from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q
from rest_framework import filters, mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .api_errors import Conflict, SubjectAPI
from .api_filters import EquipmentFilters, QueryFilters, RecordFilters, RequestFilters, StableOrdering, SubjectPagination
from .models import (
    ACTIVE_REQUEST_STATUSES, Equipment, EquipmentCategory, EquipmentStatus, MaintenanceRecord,
    MaintenanceRequest, MaintenanceType, RequestStatus,
)
from .permissions import (
    AdministratorPermission, CatalogPermission, HasSubjectRole, RecordPermission, RequestPermission, Role, scope_records, scope_requests,
)
from .serializers import (
    AcceptSerializer, AssignSerializer, CategorySerializer, CompleteSerializer, EquipmentEditSerializer,
    EquipmentSerializer, MaintenanceTypeSerializer, RecordSerializer, RejectSerializer,
    RequestCreateSerializer, RequestEditSerializer, RequestSerializer, UserSummarySerializer,
)


class ListOptions:
    pagination_class = SubjectPagination
    filter_backends = (QueryFilters, filters.SearchFilter, StableOrdering)
    ordering = ("name", "pk")
    ordering_fields = ("name",)
    search_fields = ("name",)
    lookup_value_regex = "[1-9][0-9]{0,18}"

    def filter_queryset(self, queryset):
        return super().filter_queryset(queryset) if self.action == "list" else queryset


class CatalogViewSet(SubjectAPI, ListOptions, viewsets.ModelViewSet):
    permission_classes = (CatalogPermission,)
    http_method_names = ("get", "post", "patch", "delete", "head", "options")

    @transaction.atomic
    def perform_create(self, serializer):
        super().perform_create(serializer)

    @transaction.atomic
    def perform_update(self, serializer):
        super().perform_update(serializer)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)


class CategoryViewSet(CatalogViewSet):
    queryset = EquipmentCategory.objects.all()
    serializer_class = CategorySerializer


class MaintenanceTypeViewSet(CatalogViewSet):
    queryset = MaintenanceType.objects.all()
    serializer_class = MaintenanceTypeSerializer


class EquipmentViewSet(CatalogViewSet):
    queryset = Equipment.objects.all()
    serializer_class = EquipmentSerializer
    query_filters = EquipmentFilters
    search_fields = ("name", "model", "inventory_number")
    ordering_fields = ("name", "inventory_number", "year", "status")

    def get_serializer_class(self):
        return EquipmentEditSerializer if self.action == "partial_update" else EquipmentSerializer

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)


class MechanicViewSet(SubjectAPI, ListOptions, mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = UserSummarySerializer
    search_fields = ("username", "first_name", "last_name")
    ordering_fields = ("username",)
    ordering = ("username", "pk")

    permission_classes = (AdministratorPermission,)

    def get_queryset(self):
        return get_user_model().objects.filter(is_active=True).annotate(
            subject_role_count=Count("groups", filter=Q(groups__name__in=Role)),
            mechanic_role_count=Count("groups", filter=Q(groups__name=Role.MECHANIC)),
        ).filter(subject_role_count=1, mechanic_role_count=1)


class RequestViewSet(SubjectAPI, ListOptions, viewsets.ModelViewSet):
    serializer_class = RequestSerializer
    permission_classes = (RequestPermission,)
    http_method_names = ("get", "post", "patch", "delete", "head", "options")
    query_filters = RequestFilters
    search_fields = ("title", "equipment__inventory_number")
    ordering_fields = ("created_at", "updated_at", "priority", "status")
    ordering = ("-created_at", "-pk")

    def get_queryset(self):
        return scope_requests(MaintenanceRequest.objects.select_related(
            "created_by", "assigned_to", "record__performed_by"
        ), self.request.user)

    def check_object_permissions(self, request, obj):
        if self.action == "partial_update" and obj.status != RequestStatus.NEW:
            raise Conflict("Редактировать можно только новую заявку.", code="invalid_transition")
        super().check_object_permissions(request, obj)

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        services.authorized_actor(request.user, "partial_update")
        instance = self.get_object()
        serializer = RequestEditSerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(self.get_serializer(instance).data)

    def create(self, request, *args, **kwargs):
        serializer = RequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = services.create_request(request.user, **serializer.validated_data)
        return Response(self.get_serializer(instance).data, status=201)

    def destroy(self, request, *args, **kwargs):
        services.delete_request(request.user, self.kwargs["pk"])
        return Response(status=204)

    def run_transition(self, serializer_class):
        serializer = serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        instance = services.transition_request(
            self.request.user, self.kwargs["pk"], self.action, **serializer.validated_data
        )
        return Response(self.get_serializer(instance).data)

    @action(detail=True, methods=("post",))
    def assign(self, request, pk=None):
        return self.run_transition(AssignSerializer)

    @action(detail=True, methods=("post",))
    def reassign(self, request, pk=None):
        return self.run_transition(AssignSerializer)

    @action(detail=True, methods=("post",))
    def reject(self, request, pk=None):
        return self.run_transition(RejectSerializer)

    @action(detail=True, methods=("post",))
    def accept(self, request, pk=None):
        return self.run_transition(AcceptSerializer)

    @action(detail=True, methods=("post",))
    def complete(self, request, pk=None):
        return self.run_transition(CompleteSerializer)


class RecordViewSet(SubjectAPI, ListOptions, viewsets.ReadOnlyModelViewSet):
    serializer_class = RecordSerializer
    permission_classes = (RecordPermission,)
    query_filters = RecordFilters
    search_fields = ()
    ordering_fields = ("performed_at", "result")
    ordering = ("-performed_at", "-pk")

    def get_queryset(self):
        return scope_records(MaintenanceRecord.objects.select_related("performed_by", "request"), self.request.user)


class DashboardView(SubjectAPI, APIView):
    permission_classes = (HasSubjectRole,)

    def get(self, request):
        visible = scope_requests(MaintenanceRequest.objects.select_related("created_by", "assigned_to"), request.user)
        equipment = self.status_counts(Equipment.objects.all(), EquipmentStatus)
        requests = self.status_counts(visible, RequestStatus)
        return Response({
            "equipment_count": sum(equipment.values()),
            "active_requests_count": sum(requests[status] for status in ACTIVE_REQUEST_STATUSES),
            "completed_requests_count": requests[RequestStatus.COMPLETED],
            "equipment_by_status": equipment,
            "requests_by_status": requests,
            "visible_records_count": scope_records(MaintenanceRecord.objects.all(), request.user).count(),
            "recent_requests": RequestSerializer(
                visible.select_related("record__performed_by").order_by("-created_at", "-pk")[:5], many=True
            ).data,
        })

    @staticmethod
    def status_counts(queryset, choices):
        counts = dict(queryset.order_by().values_list("status").annotate(total=Count("pk")))
        return {key: counts.get(key, 0) for key in choices.values}
