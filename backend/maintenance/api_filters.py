from django.db.models import Case, IntegerField, Value, When
from rest_framework import filters, serializers
from rest_framework.pagination import PageNumberPagination

from .models import EquipmentStatus, MaintenanceResult, RequestPriority, RequestStatus


class EquipmentFilters(serializers.Serializer):
    category = serializers.IntegerField(min_value=1, required=False)
    status = serializers.ChoiceField(choices=EquipmentStatus, required=False)


class RequestFilters(serializers.Serializer):
    equipment = serializers.IntegerField(min_value=1, required=False)
    maintenance_type = serializers.IntegerField(min_value=1, required=False)
    status = serializers.ChoiceField(choices=RequestStatus, required=False)
    priority = serializers.ChoiceField(choices=RequestPriority, required=False)


class RecordFilters(serializers.Serializer):
    equipment = serializers.IntegerField(source="request__equipment", min_value=1, required=False)
    result = serializers.ChoiceField(choices=MaintenanceResult, required=False)
    performed_from = serializers.DateTimeField(source="performed_at__gte", required=False)
    performed_to = serializers.DateTimeField(source="performed_at__lte", required=False)

    def validate(self, attrs):
        start, end = attrs.get("performed_at__gte"), attrs.get("performed_at__lte")
        if start is not None and end is not None and start > end:
            raise serializers.ValidationError({"performed_to": "Конец периода предшествует началу."})
        return attrs


class QueryFilters(filters.BaseFilterBackend):
    def filter_queryset(self, request, queryset, view):
        filter_class = getattr(view, "query_filters", None)
        if filter_class is None:
            return queryset
        serializer = filter_class(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        return queryset.filter(**serializer.validated_data)


class StableOrdering(filters.OrderingFilter):
    def get_ordering(self, request, queryset, view):
        ordering = request.query_params.get(self.ordering_param)
        if ordering is None:
            return view.ordering
        terms = [term.strip() for term in ordering.split(",")]
        if not terms or any(term.removeprefix("-") not in view.ordering_fields for term in terms):
            raise serializers.ValidationError({"ordering": "Недопустимое поле сортировки."})
        return (*terms, "pk")

    def filter_queryset(self, request, queryset, view):
        ordering = self.get_ordering(request, queryset, view)
        if any(term.removeprefix("-") == "priority" for term in ordering):
            queryset = queryset.annotate(priority_rank=Case(
                *[When(priority=priority, then=Value(index)) for index, priority in enumerate(RequestPriority.values)],
                output_field=IntegerField(),
            ))
            ordering = tuple(term.replace("priority", "priority_rank") for term in ordering)
        return queryset.order_by(*ordering)


class SubjectPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_page_size(self, request):
        raw = request.query_params.get(self.page_size_query_param)
        if raw is None:
            return self.page_size
        field = serializers.IntegerField(min_value=1, max_value=self.max_page_size)
        try:
            return field.run_validation(raw)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"page_size": exc.detail}) from exc
