from collections.abc import Mapping

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.csrf import csrf_failure
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import APIException
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .permissions import get_role


def error_response(status, code, detail, **extra):
    return Response({"code": code, "detail": detail, **extra}, status=status)


def auth_csrf_failure(request, reason=""):
    if request.path_info.startswith("/api/auth/"):
        return JsonResponse(
            {"code": "csrf_failed", "detail": "Запрос не прошёл проверку CSRF."},
            status=403,
        )
    return csrf_failure(request, reason=reason)


def user_summary(user, role):
    return {
        "id": user.pk,
        "username": user.get_username(),
        "display_name": user.get_full_name() or user.get_username(),
        "role": role,
    }


@method_decorator(never_cache, name="dispatch")
class AuthView(APIView):
    authentication_classes = (SessionAuthentication,)

    def handle_exception(self, exc):
        response = super().handle_exception(exc)
        if isinstance(exc, APIException):
            code = exc.get_codes()
            messages = {
                "not_authenticated": ("authentication_required", "Требуется вход."),
                "permission_denied": ("csrf_failed", "Запрос не прошёл проверку CSRF."),
                "parse_error": ("invalid_json", "Некорректный JSON."),
            }
            if isinstance(code, str):
                normalized, detail = messages.get(code, (code, response.data.get("detail")))
                response.data = {"code": normalized, "detail": detail}
        return response


class CsrfView(AuthView):
    def get(self, request):
        return Response({"csrf_token": get_token(request._request)})


@method_decorator(csrf_protect, name="dispatch")
class LoginView(AuthView):
    parser_classes = (JSONParser,)

    def post(self, request):
        if request.user.is_authenticated:
            return error_response(409, "already_authenticated", "Сессия уже открыта.")

        data = request.data
        if not isinstance(data, Mapping):
            return error_response(400, "invalid_fields", "Ожидается объект JSON.")
        fields = {}
        for name in ("username", "password"):
            value = data.get(name)
            if not isinstance(value, str) or not value.strip():
                fields[name] = "Введите непустую строку."
        if fields:
            return error_response(400, "invalid_fields", "Проверьте поля входа.", fields=fields)

        user = authenticate(
            request=request._request, username=data["username"].strip(), password=data["password"]
        )
        if user is None or not user.is_active:
            return error_response(403, "invalid_credentials", "Неверные учётные данные.")
        role = get_role(user)
        if role is None:
            return error_response(403, "role_forbidden", "Требуется ровно одна предметная роль.")

        login(request._request, user)
        return Response(user_summary(user, role))


class LogoutView(AuthView):
    permission_classes = (IsAuthenticated,)

    def post(self, request):
        logout(request._request)
        return Response(status=204)


class CurrentUserView(AuthView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        role = get_role(request.user)
        if role is None:
            return error_response(403, "role_forbidden", "Требуется ровно одна предметная роль.")
        return Response(user_summary(request.user, role))
