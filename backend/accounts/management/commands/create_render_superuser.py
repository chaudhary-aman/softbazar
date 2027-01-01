
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create a Render superuser from environment variables"

    def handle(self, *args, **options):
        email = os.getenv("RENDER_ADMIN_EMAIL")
        password = os.getenv("RENDER_ADMIN_PASSWORD")
        phone = os.getenv("RENDER_ADMIN_PHONE")
        first_name = os.getenv("RENDER_ADMIN_FIRST_NAME")
        company = os.getenv("RENDER_ADMIN_COMPANY")

        if not any([email, password, phone, first_name, company]):
            self.stdout.write("Render admin variables not set. Skipping.")
            return

        if not all([email, password, phone, first_name, company]):
            raise CommandError("Missing Render admin environment variables.")

        User = get_user_model()

        if User.objects.filter(email=email).exists():
            self.stdout.write("Render admin already exists. Skipping.")
            return

        User.objects.create_superuser(
            email=email,
            password=password,
            phone_number=phone,
            First_name=first_name,
            Company_name=company,
        )

        self.stdout.write(self.style.SUCCESS("Render superuser created."))
