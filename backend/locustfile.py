
import random

from locust import HttpUser, task, between


class SoftBazarUser(HttpUser):
    wait_time = between(1, 3)
    def on_start(self):
        self.client.verify = False
    

    product_ids = []
    category_ids = []

    def extract_items(self, data):
        """
        Supports both normal list responses and
        DRF paginated responses.
        """
        if isinstance(data, list):
            return data

        if isinstance(data, dict):
            return data.get("results", [])

        return []

    @task(5)
    def browse_products(self):
        with self.client.get(
            "/api/products/",
            name="Browse products",
            catch_response=True
        ) as response:
            if response.status_code != 200:
                response.failure(
                    f"Product listing returned {response.status_code}"
                )
                return

            try:
                data = response.json()
                products = self.extract_items(data)

                self.product_ids = [
                    item["id"]
                    for item in products
                    if isinstance(item, dict) and "id" in item
                ]

                response.success()

            except (ValueError, TypeError, KeyError):
                response.failure("Invalid product listing response")

    @task(3)
    def view_product_detail(self):
        if not self.product_ids:
            return

        product_id = random.choice(self.product_ids)

        self.client.get(
            f"/api/products/products/{product_id}/",
            name="Product detail"
        )

    @task(2)
    def browse_categories(self):
        with self.client.get(
            "/api/products/categories/",
            name="Browse categories",
            catch_response=True
        ) as response:
            if response.status_code != 200:
                response.failure(
                    f"Category listing returned {response.status_code}"
                )
                return

            try:
                data = response.json()
                categories = self.extract_items(data)

                self.category_ids = [
                    item["id"]
                    for item in categories
                    if isinstance(item, dict) and "id" in item
                ]

                response.success()

            except (ValueError, TypeError, KeyError):
                response.failure("Invalid category response")

    @task(2)
    def search_products(self):
        search_terms = [
            "laptop",
            "phone",
            "shirt",
            "book",
            "headphones"
        ]

        self.client.get(
            "/api/products/",
            params={"search": random.choice(search_terms)},
            name="Search products"
        )

    @task(1)
    def sort_products(self):
        sort_options = [
            "price_low",
            "price_high",
            "newest",
            "oldest"
        ]

        self.client.get(
            "/api/products/",
            params={"sort": random.choice(sort_options)},
            name="Sort products"
        )

    @task(2)
    def filter_products_by_category(self):
        if not self.category_ids:
            return

        category_id = random.choice(self.category_ids)

        self.client.get(
            "/api/products/",
            params={"category": category_id},
            name="Filter products by category"
        )
