from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    CategoryViewSet, DashboardView, EquipmentViewSet, MaintenanceTypeViewSet,
    MechanicViewSet, RecordViewSet, RequestViewSet,
)


router = DefaultRouter()
router.include_root_view = False
router.include_format_suffixes = False
router.register("equipment-categories", CategoryViewSet, basename="equipment-category")
router.register("equipment", EquipmentViewSet, basename="equipment")
router.register("maintenance-types", MaintenanceTypeViewSet, basename="maintenance-type")
router.register("mechanics", MechanicViewSet, basename="mechanic")
router.register("requests", RequestViewSet, basename="maintenance-request")
router.register("maintenance-records", RecordViewSet, basename="maintenance-record")

urlpatterns = [
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("", include(router.urls)),
]
