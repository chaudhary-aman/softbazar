"""Seed disposable checkout benchmark data in the dedicated benchmark DB."""
from django.conf import settings
from django.contrib.auth import get_user_model
from products.models import category, product

if settings.DATABASES["default"]["NAME"] != "checkout_bench":
    raise RuntimeError("Refusing to seed a non-benchmark database")

User = get_user_model()
seller, _ = User.objects.get_or_create(email="bench-seller@example.test", defaults={"role": "seller"})
group, _ = category.objects.get_or_create(name="Checkout benchmark")
product.objects.update_or_create(
    slug="checkout-bench-item",
    defaults={"name": "Benchmark item", "price": "100.00", "stock": 100000,
              "category": group, "seller": seller},
)
for index in range(50):
    user, created = User.objects.get_or_create(
        email=f"bench-{index}@example.test", defaults={"role": "customer"}
    )
    if created:
        user.set_password("local-checkout-benchmark")
        user.save(update_fields=["password"])
print("Checkout benchmark fixtures ready.")
