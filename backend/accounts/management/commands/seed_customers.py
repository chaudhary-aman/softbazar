
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password

User = get_user_model()


class Command(BaseCommand):
    help = "Quickly create 10,000 test customers"

    def handle(self, *args, **options):
        emails = [
            f"customer{number}@softbazar.test"
            for number in range(1, 10001)
        ]

        existing = set(
            User.objects.filter(email__in=emails)
            .values_list("email", flat=True)
        )

        missing = [
            email for email in emails
            if email not in existing
        ]

        if not missing:
            self.stdout.write("All 10,000 customers already exist.")
            return

        # Hash the shared development password only once.
        password_hash = make_password("Customer@12345")

        customers = [
            User(
                email=email,
                password=password_hash,
                role="customer",
                is_active=True
            )
            for email in missing
        ]

        User.objects.bulk_create(customers, batch_size=1000)

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {len(customers)} customers."
            )
        )
