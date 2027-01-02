"""Local, isolated checkout benchmark. Use only with compose.checkout-bench.yml."""
from itertools import count

from locust import HttpUser, between, task


class CheckoutUser(HttpUser):
    wait_time = between(1, 3)
    account_index = count()

    def on_start(self):
        index = next(self.account_index)
        if index >= 50:
            raise RuntimeError("Benchmark supports at most 50 users")
        response = self.client.post(
            "/api/accounts/logins/",
            json={"email": f"bench-{index}@example.test", "password": "local-checkout-benchmark"},
            name="Benchmark login",
        )
        if response.status_code != 200:
            raise RuntimeError("Benchmark login failed")
        self.client.headers.update({"Authorization": f"Bearer {response.json()['access']}"})
        self.product_id = None

    @task
    def checkout(self):
        if self.product_id is None:
            with self.client.get("/api/products/?search=Benchmark", name="Find benchmark product",
                                 catch_response=True) as response:
                try:
                    self.product_id = response.json()["results"][0]["id"]
                except (ValueError, KeyError, IndexError, TypeError):
                    response.failure("Benchmark product unavailable")
                    return
        with self.client.post("/api/carts/adds/", json={"product_id": self.product_id, "quantity": 1},
                              name="Add to cart", catch_response=True) as response:
            if response.status_code != 200:
                response.failure("Add to cart failed")
                return
        with self.client.post("/api/orders/checkout/", json={}, name="Checkout",
                              catch_response=True) as response:
            if response.status_code != 201:
                response.failure("Checkout failed")
                return
            order_id = response.json()["order_id"]
        with self.client.post("/api/orders/payment/initiate/", json={"order_id": order_id},
                              name="Initiate payment", catch_response=True) as response:
            if response.status_code != 201:
                response.failure("Payment initiation failed")
