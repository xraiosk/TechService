import logging

from django.core.exceptions import ValidationError as ModelValidationError
from django.db import IntegrityError, OperationalError
from django.db.models.deletion import ProtectedError
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler


logger = logging.getLogger(__name__)


class Conflict(APIException):
    status_code = 409
    default_code = "conflict"
    default_detail = "Операция конфликтует с текущим состоянием данных."


class CsrfSessionAuthentication(SessionAuthentication):
    def enforce_csrf(self, request):
        try:
            super().enforce_csrf(request)
        except PermissionDenied as error:
            raise PermissionDenied("Запрос не прошёл проверку CSRF.", code="csrf_failed") from error


def api_exception_handler(exc, context):
    if isinstance(exc, ModelValidationError):
        exc = ValidationError(getattr(exc, "message_dict", exc.messages))
    if isinstance(exc, ProtectedError):
        exc = Conflict("Объект используется и защищён от удаления.", code="protected_relation")
    elif isinstance(exc, IntegrityError):
        cause = exc.__cause__
        if getattr(cause, "sqlite_errorname", "") in {"SQLITE_CONSTRAINT_UNIQUE", "SQLITE_CONSTRAINT_PRIMARYKEY"}:
            exc = Conflict("Запись с таким уникальным значением уже существует.", code="unique_conflict")
        elif getattr(cause, "sqlite_errorname", "") == "SQLITE_CONSTRAINT_FOREIGNKEY":
            exc = Conflict("Связанные данные были изменены.", code="relation_conflict")
    elif isinstance(exc, OperationalError):
        error_name = getattr(exc.__cause__, "sqlite_errorname", "")
        if error_name.startswith(("SQLITE_BUSY", "SQLITE_LOCKED")):
            return Response(
                {"code": "retry_later", "detail": "База данных занята. Повторите запрос."},
                status=503, headers={"Retry-After": "1"},
            )
    response = exception_handler(exc, context)
    if response is None:
        logger.error("Unhandled subject API error", exc_info=exc)
        return Response({"code": "internal_error", "detail": "Внутренняя ошибка сервера."}, status=500)
    if isinstance(exc, ValidationError):
        response.data = {"code": "invalid_fields", "detail": "Проверьте входные данные.", "fields": response.data}
    else:
        detail = response.data["detail"]
        code = getattr(detail, "code", "error")
        code = {"not_authenticated": "authentication_required", "permission_denied": "role_forbidden",
                "parse_error": "invalid_json"}.get(code, code)
        response.data = {"code": code, "detail": detail}
    return response


class SubjectAPI:
    authentication_classes = (CsrfSessionAuthentication,)

    def get_exception_handler(self):
        return api_exception_handler
