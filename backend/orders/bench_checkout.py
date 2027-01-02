"""Opt-in checkout benchmark. Run explicitly with Django's test runner."""
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from threading import Barrier
from time import monotonic

from django.contrib.auth import get_user_model
from django.db import close_old_connections, connections
from django.test import TransactionTestCase, override_settings, skipUnlessDBFeature
from django.urls import reverse
from rest_framework.test import APIClient

from cart.models import CartItem, CartUser
from orders.test_business_flows import TEST_CACHES, make_catalog


@override_settings(CACHES=TEST_CACHES, SECURE_SSL_REDIRECT=False)
class CheckoutBenchmark(TransactionTestCase):
    @skipUnlessDBFeature("has_select_for_update")
    def test_checkout_throughput(self):
        buyer, _, item = make_catalog()
        workers = 8
        duration = 15
        buyers = [buyer]
        for index in range(1, workers):
            buyers.append(get_user_model().objects.create_user(
                email=f"bench-{index}@example.com", role="customer"
            ))
        carts = [CartUser.objects.create(user=user).pk for user in buyers]
        item.stock = 100000
        item.save(update_fields=["stock"])
        barrier = Barrier(workers, timeout=30)

        def run(index):
            close_old_connections()
            try:
                client = APIClient()
                client.force_authenticate(user=get_user_model().objects.get(pk=buyers[index].pk))
                barrier.wait()
                deadline = monotonic() + duration
                latencies = []
                failures = 0
                while monotonic() < deadline:
                    CartItem.objects.create(cart_id=carts[index], product_id=item.pk, quantity=1)
                    started = monotonic()
                    response = client.post(reverse("checkout"), {}, format="json")
                    latencies.append((monotonic() - started) * 1000)
                    failures += response.status_code != 201
                return latencies, failures
            finally:
                connections.close_all()

        started = monotonic()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(run, range(workers)))
        elapsed = monotonic() - started
        latencies = sorted(value for values, _ in results for value in values)
        failures = sum(count for _, count in results)
        self.assertTrue(latencies)
        self.assertEqual(failures, 0)
        p95 = latencies[ceil(len(latencies) * .95) - 1]
        print(f"Checkout benchmark: {len(latencies)} requests, {failures} failures, "
              f"{len(latencies)/elapsed:.1f} requests/s, p95 {p95:.1f} ms")
