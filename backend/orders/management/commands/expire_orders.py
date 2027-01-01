
from django.core.management.base import BaseCommand
from orders.views import expire_pending_orders


class Command(BaseCommand):
    help = "Expire unpaid orders and release reserved stock."

    def handle(self, *args, **options):
        expire_pending_orders()
        self.stdout.write(
            self.style.SUCCESS("Expired orders processed successfully.")
        )
