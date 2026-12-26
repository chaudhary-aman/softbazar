
import itertools
import random

from locust import HttpUser, task, between


class SoftBazarUser(HttpUser):

    wait_time = between(1, 3)

    # Each virtual user gets a different customer account.
    customer_counter = itertools.count(1)

    def on_start(self):
        self.access_token = None
        self.headers = {}
        self.products = []
        self.cart_test_done = False

        customer_number = next(self.customer_counter)

        if customer_number > 10000:
            return

        email = f"customer{customer_number}@softbazar.test"

        with self.client.post(
            "/api/accounts/logins/",
            json={
                "email": email,
                "password": "Customer@12345"
            },
            name="Login",
            catch_response=True
        ) as response:

            if response.status_code != 200:
                response.failure(
                    f"Login failed: HTTP {response.status_code}"
                )
                return

            try:
                self.access_token = response.json()["access"]
                self.headers = {
                    "Authorization": f"Bearer {self.access_token}"
                }
                response.success()

            except (ValueError, KeyError):
                response.failure("Access token missing")

        self.load_products()

    def load_products(self):
        with self.client.get(
            "/api/products/",
            name="Load products",
            catch_response=True
        ) as response:

            if response.status_code != 200:
                response.failure("Could not load products")
                return

            try:
                data = response.json()

                if isinstance(data, dict):
                    items = data.get("results", [])
                elif isinstance(data, list):
                    items = data
                else:
                    items = []

                self.products = [
                    item for item in items
                    if isinstance(item, dict)
                    and item.get("id") is not None
                    and item.get("stock", 0) > 0
                ]

                response.success()

            except (ValueError, TypeError):
                response.failure("Invalid product response")

    def get_product(self):
        if not self.products:
            return None

        return random.choice(self.products)

    @task(5)
    def browse_products(self):
        self.client.get(
            "/api/products/",
            name="Browse products"
        )

    @task(3)
    def search_products(self):
        self.client.get(
            "/api/products/",
            params={
                "search": random.choice([
                    "laptop", "phone", "shirt",
                    "book", "headphones"
                ])
            },
            name="Search products"
        )

    @task(3)
    def view_product_detail(self):
        product = self.get_product()

        if product:
            self.client.get(
                f"/api/products/products/{product['id']}/",
                name="Product detail"
            )

    @task(2)
    def browse_categories(self):
        self.client.get(
            "/api/products/categories/",
            name="Browse categories"
        )

    @task(2)
    def view_profile(self):
        if self.access_token:
            self.client.get(
                "/api/accounts/profiles/",
                headers=self.headers,
                name="Authenticated profile"
            )

    @task(2)
    def view_cart(self):
        if self.access_token:
            self.client.get(
                "/api/carts/views/",
                headers=self.headers,
                name="View cart"
            )

    @task(2)
    def manage_cart(self):
        if not self.access_token or self.cart_test_done:
            return

        product = self.get_product()

        if not product:
            return

        self.cart_test_done = True

        # Add one product.
        response = self.client.post(
            "/api/carts/adds/",
            json={
                "product_id": product["id"],
                "quantity": 1
            },
            headers=self.headers,
            name="Add to cart"
        )

        if response.status_code != 200:
            return

        # Retrieve the cart item ID.
        response = self.client.get(
            "/api/carts/views/",
            headers=self.headers,
            name="Read cart item"
        )

        if response.status_code != 200:
            return

        try:
            items = response.json().get("cart_items", [])

            if not items:
                return

            item_id = items[0]["id"]

        except (ValueError, KeyError, TypeError):
            return

        # Update quantity.
        self.client.patch(
            f"/api/carts/items/{item_id}/",
            json={"quantity": 1},
            headers=self.headers,
            name="Update cart item"
        )

        # Remove test item.
        self.client.delete(
            f"/api/carts/delete/{item_id}/",
            headers=self.headers,
            name="Delete cart item"
        )

    @task(2)
    def view_order_history(self):
        if self.access_token:
            self.client.get(
                "/api/orders/my-orders/",
                headers=self.headers,
                name="Order history"
            )
