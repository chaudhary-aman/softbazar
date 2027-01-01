
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create Render superuser from environment variables"

    def handle(self, *args, **options):
        email = os.getenv("RENDER_ADMIN_EMAIL")
        password = os.getenv("RENDER_ADMIN_PASSWORD")

        if not email and not password:
            self.stdout.write("Render admin variables not set. Skipping.")
            return

        if not email or not password:
            raise CommandError("Missing Render admin email or password.")

        User = get_user_model()

        if User.objects.filter(email=email).exists():
            self.stdout.write("Render admin already exists. Skipping.")
            return

        User.objects.create_superuser(
            email=email,
            password=password,
        )

        self.stdout.write(
            self.style.SUCCESS("Render superuser created.")
        )
