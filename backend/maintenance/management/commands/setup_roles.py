from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction

from maintenance.permissions import Role


class Command(BaseCommand):
    help = "Создать три предметные группы TechService."

    @transaction.atomic
    def handle(self, *args, **options):
        for role in Role:
            _, created = Group.objects.get_or_create(name=role.value)
            self.stdout.write(f"{role.value}: {'создана' if created else 'уже существует'}")
