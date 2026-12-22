
import json
import random
from pathlib import Path

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils.text import slugify

from products.models import category, product, ProductImage


User = get_user_model()


class Command(BaseCommand):

    help = "Seed SoftBazar with sample users, products and images"

    def handle(self, *args, **options):

        BASE_DIR = Path(__file__).resolve().parents[3]

        DATA_FILE = (
            BASE_DIR / "data" / "abo_source" / "selected_products.json"
        )

        if not DATA_FILE.exists():
            self.stdout.write(self.style.ERROR("Dataset file not found."))
            return

        with open(DATA_FILE, "r", encoding="utf-8") as file:
            products_data = json.load(file)

        if len(products_data) < 1000:
            self.stdout.write(
                self.style.ERROR(
                    f"Expected 1000 products, found {len(products_data)}."
                )
            )
            return

        self.stdout.write("Starting SoftBazar seeding...")

        with transaction.atomic():

            # 1. Create categories
            categories = {}

            for item in products_data[:1000]:

                category_name = item["category"]

                category_obj, created = category.objects.get_or_create(
                    name=category_name,
                    defaults={
                        "slug": slugify(category_name)
                    }
                )

                categories[category_name] = category_obj

            self.stdout.write(
                self.style.SUCCESS(
                    f"Categories ready: {len(categories)}"
                )
            )

            # 2. Create sellers
            sellers = []

            for number in range(1, 101):

                email = f"seller{number}@softbazar.test"

                seller, created = User.objects.get_or_create(
                    email=email,
                    defaults={
                        "role": "seller",
                        "is_active": True
                    }
                )

                if created:
                    seller.set_password("Seller@12345")
                    seller.save(update_fields=["password"])

                sellers.append(seller)

            self.stdout.write("100 sellers ready.")

            # 3. Create customers
            created_customers = 0

            for number in range(1, 10001):

                email = f"customer{number}@softbazar.test"

                customer, created = User.objects.get_or_create(
                    email=email,
                    defaults={
                        "role": "customer",
                        "is_active": True
                    }
                )

                if created:
                    customer.set_password("Customer@12345")
                    customer.save(update_fields=["password"])
                    created_customers += 1

            self.stdout.write(
                f"Customers ready: 10000 "
                f"(newly created: {created_customers})"
            )

            # 4. Create products and images
            created_products = 0
            created_images = 0

            for index, item in enumerate(products_data[:1000]):

                item_id = item["item_id"]

                product_slug = slugify(
                    f"{item['name'][:60]}-{item_id}"
                )[:100]

                seller = sellers[index % len(sellers)]

                product_obj, created = product.objects.get_or_create(
                    slug=product_slug,
                    defaults={
                        "name": item["name"][:100],
                        "description": (
                            f"Product imported from the ABO dataset. "
                            f"Original item ID: {item_id}"
                        ),
                        "price": round(random.uniform(100, 50000), 2),
                        "stock": random.randint(5, 100),
                        "category": categories[item["category"]],
                        "seller": seller
                    }
                )

                if created:
                    created_products += 1

                # 5. Attach product images
                for image_path in item["images"][:3]:

                    image_exists = ProductImage.objects.filter(
                        product=product_obj,
                        image=image_path
                    ).exists()

                    if not image_exists:
                        ProductImage.objects.create(
                            product=product_obj,
                            image=image_path
                        )
                        created_images += 1

        self.stdout.write(
            self.style.SUCCESS(
                "\nSoftBazar seeding completed!"
            )
        )

        self.stdout.write(f"Products created: {created_products}")
        self.stdout.write(f"Images connected: {created_images}")
        self.stdout.write(f"Sellers available: {len(sellers)}")
        self.stdout.write("Customers available: 10000")
